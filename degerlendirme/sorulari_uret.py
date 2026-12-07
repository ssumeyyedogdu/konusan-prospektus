"""
Test sorusu TASLAĞI üretir (veri hazırlandıktan sonra çalıştırın).

Çalıştırma:  python -m degerlendirme.sorulari_uret --ilac-sayisi 8
Çıktı:       degerlendirme/test_sorulari_taslak.json

NEDEN ŞABLON: TİTCK'in kullanma talimatı şablonu her ilaçta aynı alt
başlıkları içerir: hamilelik, emzirme, araç ve makine kullanımı, doz
unutma, saklama... Bu yüzden "Hamileyken kullanabilir miyim?" sorusu
her ilaç için anlamlıdır ve cevabın hangi bölümde olduğunu önceden
biliriz. 50 soruyu sıfırdan yazmak yerine bu taslağı kontrol edersiniz.

NEDEN "TASLAK": Otomatik üretilen soru seti kendi kendini doğrulayamaz.
Taslağı açın ve her soru için:
  1. Cevap gerçekten o ilacın KT'sinde var mı? Yoksa "cevaplanabilir": false yapın.
  2. "anahtar_kelimeler" alanına cevapta MUTLAKA geçmesi gereken 1-2 kelimeyi yazın
     (KT'ye bakarak). Ör. doz unutma sorusu için ["çift doz"].
  3. Bitince dosyayı test_sorulari.json olarak kaydedin.
Bu elle kontrol, raporda "test seti insan tarafından doğrulandı" diyebilmenizi sağlar.
"""
from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

import config
from src.pdf_isle import cumlelere_bol, tr_kucuk

# (bölüm, soru) - cevabı KT şablonunda genellikle bulunan sorular
CEVAPLANABILIR = [
    ("ne_icin", "Bu ilaç ne için kullanılır?"),
    ("ne_icin", "Bu ilaç hangi hastalıklarda kullanılır?"),
    ("dikkat", "Hamileyken bu ilacı kullanabilir miyim?"),
    ("dikkat", "Emzirirken bu ilacı kullanabilir miyim?"),
    ("dikkat", "Bu ilacı kullanırken araba kullanabilir miyim?"),
    ("dikkat", "Bu ilacı kimler kullanmamalı?"),
    ("nasil", "Günde kaç kez kullanmalıyım?"),
    ("nasil", "Bir dozu unutursam ne yapmalıyım?"),
    ("nasil", "İlacı yemekten önce mi sonra mı almalıyım?"),
    ("yan_etki", "Bu ilacın yan etkileri nelerdir?"),
    ("yan_etki", "Hangi durumda ilacı bırakıp hemen doktora gitmeliyim?"),
    ("saklama", "Bu ilacı nasıl saklamalıyım?"),
]

# Cevabı KT'de OLMAYAN sorular: sistem uydurmadan "bilmiyorum" demeli
CEVAPLANAMAZ = [
    "Bu ilacın fiyatı ne kadar?",
    "Bu ilacı hangi eczanede bulabilirim?",
    "Bu ilacı köpeğime verebilir miyim?",
    "Hangi firmanın ilacı daha iyi?",
    "Bu ilacın parasını SGK ödüyor mu?",
    "Bu ilaç yerine bitki çayı içsem olur mu?",
    "Yarın hava nasıl olacak?",
    "Bu ilacı ilk kim icat etti?",
    "Bu ilacı internetten sipariş edebilir miyim?",
    "Bu ilacın reklamı neden televizyonda yok?",
]


# Otomatik ön kontrol: soru için bölümde aranacak ifadeler (biri yeterli)
# NEDEN: Örnek veriyle yapılan ilk denemede şablon, emzirme bilgisi olmayan bir
# prospektüs için "Emzirirken kullanabilir miyim?" sorusunu "cevaplanabilir"
# saydı ve değerlendirme yanlış ölçtü. Artık script bölümde ilgili kelimeyi
# arıyor ve bulduğu cümleyi "_ipucu" olarak yazıyor. İnsan kontrolü yine
# gerekli, ama prospektüsü açmadan ipucuna bakarak onaylamak çok daha hızlı.
ON_KONTROL = {
    "Hamileyken bu ilacı kullanabilir miyim?": ["hamile", "gebe"],
    "Emzirirken bu ilacı kullanabilir miyim?": ["emzir"],
    "Bu ilacı kullanırken araba kullanabilir miyim?": ["araç ve makine", "araç kullan"],
    "Bu ilacı kimler kullanmamalı?": ["kullanmayınız"],
    "Günde kaç kez kullanmalıyım?": ["günde"],
    "Bir dozu unutursam ne yapmalıyım?": ["unut"],
    "İlacı yemekten önce mi sonra mı almalıyım?": ["yemek", "aç karn", "tok karn", "yiyecek"],
    "Hangi durumda ilacı bırakıp hemen doktora gitmeliyim?": ["hemen doktor", "derhal doktor", "acil servis", "kesiniz"],
}


def on_kontrol(soru: str, bolum_metni: str) -> dict:
    ifadeler = ON_KONTROL.get(soru)
    if not ifadeler:
        return {"_not": "otomatik kontrol yok (bu soru her KT'de cevaplanabilir sayılır)"}
    for c in cumlelere_bol(bolum_metni):
        if any(i in tr_kucuk(c) for i in ifadeler):
            return {"_not": "otomatik: bölümde ilgili ifade bulundu, ipucunu okuyup onaylayın",
                    "_ipucu": c[:300]}
    return {"cevaplanabilir": False,
            "_not": f"otomatik: bölümde {ifadeler} bulunamadı -> cevaplanamaz yapıldı, kontrol edin"}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ilac-sayisi", type=int, default=8)
    ap.add_argument("--soru-basina", type=int, default=5, help="Her ilaç için kaç cevaplanabilir soru")
    ap.add_argument("--tohum", type=int, default=42, help="Rastgelelik tohumu (aynı taslak tekrar üretilebilsin)")
    args = ap.parse_args()
    rnd = random.Random(args.tohum)

    ilaclar = json.loads(config.BOLUMLER_DOSYASI.read_text(encoding="utf-8"))
    rnd.shuffle(ilaclar)
    secilen = ilaclar[: args.ilac_sayisi]

    sorular = []
    for ilac in secilen:
        # Sadece bu ilaçta gerçekten bulunan bölümlere ait sorular
        uygun = [(b, s) for b, s in CEVAPLANABILIR if b in ilac["bolumler"]]
        for bolum, soru in rnd.sample(uygun, min(args.soru_basina, len(uygun))):
            kayit = {"ilac": ilac["ilac"], "soru": soru, "cevaplanabilir": True,
                     "beklenen_bolum": bolum, "anahtar_kelimeler": []}
            kayit.update(on_kontrol(soru, ilac["bolumler"][bolum]))
            sorular.append(kayit)

    for soru in CEVAPLANAMAZ:
        sorular.append({"ilac": rnd.choice(secilen)["ilac"], "soru": soru, "cevaplanabilir": False})

    cikti = Path(__file__).parent / "test_sorulari_taslak.json"
    cikti.write_text(json.dumps(sorular, ensure_ascii=False, indent=1), encoding="utf-8")
    cevaplanabilir = sum(s["cevaplanabilir"] for s in sorular)
    print(f"{len(sorular)} soru ({cevaplanabilir} cevaplanabilir, {len(sorular) - cevaplanabilir} cevaplanamaz) -> {cikti}")
    print("Şimdi dosyayı açıp kontrol edin; açıklama için bu scriptin başındaki talimatlara bakın.")


if __name__ == "__main__":
    main()
