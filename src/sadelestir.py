"""
ADIM 4: Her bölümü sade Türkçeye çevir ve okunabilirliği ölç

Çalıştırma:  python -m src.sadelestir            (tüm ilaçlar)
             python -m src.sadelestir --en-fazla 5 (hızlı deneme)

NEDEN ÖNCEDEN HESAPLIYORUZ (kullanıcı sorunca değil):
Küçük bir yerel model bir bölümü 20-60 saniyede sadeleştirir. Arayüzde
kullanıcıyı bekletmek yerine hepsini bir kez üretip `sade.json`'a
kaydediyoruz. Arayüz sadece dosyadan okur, yani anında açılır.

NEDEN FEW-SHOT (örnekli talimat):
Modele bir "önce / sonra" örneği göstermek, sadece "sadeleştir" demekten
çok daha tutarlı sonuç verir. Fine-tune yapmadan kaliteyi artırmanın
en ucuz yolu budur.
"""
from __future__ import annotations

import argparse
import json
from typing import List, Tuple

import config
from src import ollama_istemci
from src.okunabilirlik import atesman
from src.pdf_isle import BOLUM_ADI, parcala
from src.rag import _kokler, dayanak_orani, olumsuzluk_celiskisi  # soru-cevaptaki süzgecin aynısı

SISTEM = """Sen tıbbi metinleri sadeleştiren bir editörsün. Okuyucun ilkokul mezunu, 70 yaşında biri.

KURALLAR:
- Anlamı ASLA değiştirme. Hiçbir uyarıyı, dozu veya yasağı atlama.
- Bilgi ekleme. Metinde olmayan hiçbir şey yazma.
- Cümleler kısa olsun (en fazla 12-15 kelime).
- Tıbbi terimleri günlük dille söyle; gerekirse parantez içinde eski terimi bırak.
- Madde işaretleri (-) kullan.
- Sadece sade metni yaz; açıklama veya giriş cümlesi ekleme.

ÖRNEK
Orijinal: "Karaciğer yetmezliği olan hastalarda doz ayarlaması gerekebileceğinden, tedaviye başlamadan önce hekiminize danışınız."
Sade: "- Karaciğerinizde hastalık varsa ilacın miktarı değişebilir.\n- Bu yüzden ilaca başlamadan önce doktorunuzla konuşun."
"""

# Çok uzun bölümleri modele tek parça vermek küçük modelde kalite düşürür,
# o yüzden bölümü bu uzunlukta dilimlere ayırıp sırayla sadeleştiriyoruz.
DILIM = 2500


# Sadeleştirmede eşik soru-cevaptakinden (0.6) biraz düşük. NEDEN: Sadeleştirme
# işi gereği kelimeleri değiştirir ("hipertansiyon" -> "yüksek tansiyon"), bu
# yüzden doğru bir sade cümlenin de bazı kökleri orijinalde geçmez.
SADE_ESIK = 0.5


def sadelestir_metin(metin: str) -> Tuple[str, List[str]]:
    """Metni sadeleştirir ve dayanaksız satırları süzer.

    Dönüş: (sade_metin, silinen_satirlar)

    NEDEN SÜZGEÇ: Arayüzde ilk denemede model "Genel bilgi" bölümüne
    orijinalde olmayan "İlacı doktorunuzun söylediği şekilde kullanın"
    cümlesini ekledi. Soru-cevaptaki kuralın aynısını burada da uyguluyoruz:
    her satır, kendi orijinal diliminin kökleriyle karşılaştırılır.
    Silinen satırları da saklıyoruz; raporda "model ne sıklıkla uydurdu?"
    sorusunu bu listeyle cevaplayabilirsiniz.
    """
    # Cümle sınırında böl (pdf_isle.parcala); ortadan bölünen cümle anlam kaybettirir.
    # Not: parcala 1 cümle örtüşme bırakır; sadeleştirmede bu küçük bir tekrar demektir.
    tutulan: List[str] = []
    silinen: List[str] = []
    for dilim in parcala(metin, boyut=DILIM):
        kaynak_kokleri = _kokler(dilim)
        cikti = ollama_istemci.sohbet(SISTEM, f"Orijinal:\n{dilim}\n\nSade:", en_fazla_token=1000)
        for satir in cikti.split("\n"):
            oran = dayanak_orani(satir, kaynak_kokleri)
            if oran is not None and olumsuzluk_celiskisi(satir, dilim):
                oran = 0.0                 # olumlu/olumsuz tersine çevrilmiş: sil
            if oran is None:            # boş satır vb.
                continue
            (tutulan if oran >= SADE_ESIK else silinen).append(satir.strip())
    return "\n".join(tutulan), silinen


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--en-fazla", type=int, default=None, help="Kaç ilaç işlensin (deneme için)")
    args = ap.parse_args()

    ilaclar = json.loads(config.BOLUMLER_DOSYASI.read_text(encoding="utf-8"))[: args.en_fazla]
    # Daha önce üretilenleri tekrar üretme: yarıda kesilirse kaldığı yerden devam eder.
    sonuc = json.loads(config.SADE_DOSYASI.read_text(encoding="utf-8")) if config.SADE_DOSYASI.exists() else {}

    for ilac in ilaclar:
        ad = ilac["ilac"]
        sonuc.setdefault(ad, {})
        for kisa, metin in ilac["bolumler"].items():
            if kisa in sonuc[ad]:
                continue
            sade, silinen = sadelestir_metin(metin)
            sonuc[ad][kisa] = {
                "bolum_adi": BOLUM_ADI[kisa],
                "orijinal": metin,
                "sade": sade,
                "silinen": silinen,
                "atesman_once": atesman(metin),
                "atesman_sonra": atesman(sade),
            }
            r = sonuc[ad][kisa]
            print(f"  {ad[:30]:<30} {BOLUM_ADI[kisa][:28]:<28} {r['atesman_once']:>5} -> {r['atesman_sonra']:>5}"
                  f"   silinen satır: {len(silinen)}")
            for s in silinen:
                print(f"      ✂ {s}")
            # Her bölümden sonra kaydet (uzun işlem yarıda kalırsa emek kaybolmasın)
            config.SADE_DOSYASI.write_text(json.dumps(sonuc, ensure_ascii=False, indent=1), encoding="utf-8")

    onceler = [b["atesman_once"] for i in sonuc.values() for b in i.values()]
    sonralar = [b["atesman_sonra"] for i in sonuc.values() for b in i.values()]
    if onceler:
        print(f"\nOrtalama Ateşman: {sum(onceler)/len(onceler):.1f} -> {sum(sonralar)/len(sonralar):.1f}")
        tutulan = sum(len(b["sade"].splitlines()) for i in sonuc.values() for b in i.values())
        silinen = sum(len(b.get("silinen", [])) for i in sonuc.values() for b in i.values())
        if tutulan + silinen:
            print(f"Süzgeç: {silinen}/{tutulan + silinen} satır dayanaksız bulunup silindi "
                  f"(%{100 * silinen / (tutulan + silinen):.0f})")


if __name__ == "__main__":
    main()
