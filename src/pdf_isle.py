"""
ADIM 1: PDF -> temiz metin -> bölümler -> küçük parçalar

Çalıştırma:  python -m src.pdf_isle

NEDEN BÖLÜMLERE AYIRIYORUZ:
Türkiye'deki tüm kullanma talimatları (KT) TİTCK şablonuna uyar ve aynı
5 başlığı taşır:
  1. X nedir ve ne için kullanılır?
  2. X'i kullanmadan önce dikkat edilmesi gerekenler
  3. X nasıl kullanılır?
  4. Olası yan etkiler nelerdir?
  5. X'in saklanması
Bu yapıyı yakalarsak (a) kullanıcıya "bu bilgi Yan Etkiler bölümünden"
diyebiliriz, (b) değerlendirmede "doğru bölümü buldu mu?" ölçebiliriz,
(c) her bölümü ayrı sadeleştirebiliriz.

NEDEN PARÇALIYORUZ (chunking):
Bir KT 10-20 sayfa olabilir. Tamamını küçük bir modele vermek hem yavaş
hem de modeli boğar. Metni ~700 karakterlik parçalara bölüp sadece soruyla
ilgili 3-4 parçayı vermek (RAG'ın "R"si = Retrieval) hem hızlı hem doğru.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Dict, List, Tuple

import pymupdf  # PDF okuma kütüphanesi (eski adı "fitz")

import config

# (kısa_ad, ekranda görünen ad, başlığı yakalayan düzenli ifade)
BOLUMLER: List[Tuple[str, str, str]] = [
    ("ne_icin", "Nedir ve ne için kullanılır", r"nedir\s+ve\s+ne\s+için\s+kullan"),
    ("dikkat", "Kullanmadan önce dikkat edilmesi gerekenler", r"kullanmadan\s+önce\s+dikkat"),
    ("nasil", "Nasıl kullanılır", r"nasıl\s+kullanılır"),
    ("yan_etki", "Olası yan etkiler", r"olası\s+yan\s+etkiler"),
    ("saklama", "Saklama koşulları", r"saklanması"),
]
BOLUM_ADI: Dict[str, str] = {k: ad for k, ad, _ in BOLUMLER}
BOLUM_ADI["genel"] = "Genel bilgi"


def tr_kucuk(s: str) -> str:
    """Türkçeye uygun küçük harfe çevirme.

    NEDEN: Python'un .lower() fonksiyonu 'I' harfini 'i' yapar, oysa
    Türkçede 'ı' olmalı; 'İ' harfini de iki karaktere böler. Bu da
    "NASIL KULLANILIR" gibi büyük harfli başlıkları kaçırmamıza ve
    karakter konumlarının kaymasına yol açar. Önce elle çeviriyoruz.
    Uzunluk korunur, böylece küçük harfli kopyada bulduğumuz konumu
    orijinal metinde aynen kullanabiliriz.
    """
    return s.replace("İ", "i").replace("I", "ı").lower()


def pdf_metni(yol: Path) -> str:
    """PDF'in tüm sayfalarındaki metni çıkarıp temizler."""
    with pymupdf.open(yol) as doc:
        ham = "\n".join(sayfa.get_text("text") for sayfa in doc)
    return temizle(ham)


def temizle(metin: str) -> str:
    """PDF'ten gelen tipik bozuklukları düzeltir.

    PDF'ler metni "satır satır" saklar; cümleler satır sonunda bölünür,
    kelimeler tire ile ikiye ayrılır, her sayfada sayfa numarası olur.
    Bunlar hem aramayı hem okunabilirlik ölçümünü bozar.
    """
    metin = metin.replace("­", "")                  # görünmez yumuşak tire
    # PDF'ler kelime arasına sıkça "bölünmez boşluk" (\xa0) koyar; aramayı bozar.
    metin = re.sub(r"[  -​ 　]", " ", metin)
    metin = re.sub(r"(\w)-\n(\w)", r"\1\2", metin)       # "kul-\nlanın" -> "kullanın"
    satirlar = []
    for satir in metin.split("\n"):
        s = satir.strip()
        if re.fullmatch(r"\d+(\s*/\s*\d+)?", s):         # "3" veya "3/12" sayfa numarası
            continue
        satirlar.append(s)

    # Cümlenin ortasında kırılmış satırları birleştir:
    # önceki satır nokta vb. ile bitmiyorsa ve sonraki küçük harfle başlıyorsa.
    birlesik: List[str] = []
    for s in satirlar:
        if (
            birlesik
            and birlesik[-1]
            and s
            and not re.search(r"[.:;!?]$", birlesik[-1])
            and s[0].islower()
        ):
            birlesik[-1] += " " + s
        else:
            birlesik.append(s)
    metin = "\n".join(birlesik)
    metin = re.sub(r"\n{3,}", "\n\n", metin)
    metin = re.sub(r"[ \t]+", " ", metin)
    return metin.strip()


def ilac_adi(metin: str, yedek: str) -> str:
    """İlaç adı, tek başına "KULLANMA TALİMATI" yazan satırdan hemen sonra gelir.

    GERÇEK VERİDE ÖĞRENİLEN: Bazı KT'ler (Parol, Augmentin) bir uyarı
    paragrafıyla başlıyor: "Bu ilacı kullanmaya başlamadan önce bu KULLANMA
    TALİMATINI dikkatlice okuyunuz..." İlk sürüm bu cümleyi başlık sanıp
    ilaç adını "o" veya "• Bu kullanma talimatını saklayınız" olarak aldı.
    Bu yüzden satırın TAMAMEN "kullanma talimatı" olmasını istiyoruz ve
    ilk 30 satıra bakıyoruz (Augmentin'de 11. satırda).
    """
    satirlar = [s for s in metin.split("\n") if s.strip()]
    for i, s in enumerate(satirlar[:30]):
        if tr_kucuk(s).strip() == "kullanma talimatı" and i + 1 < len(satirlar):
            return satirlar[i + 1].strip()[:80]
    return yedek


def _baslik_gibi_mi(satir: str) -> bool:
    """Bir satır gerçek bir bölüm başlığı mı, yoksa metin içi atıf mı?

    GERÇEK VERİDE ÖĞRENİLEN: Numara zorunluluğu kalkınca Cipro'daki
    "(2. Bölüm “CİPRO'yu kullanmadan önce dikkat edilmesi gerekenler”
    başlığı altına bakınız.)" gibi onlarca çapraz atıf da başlık
    sanılabilirdi. Gerçek başlıklar kısadır, parantez/tırnak/madde
    işaretiyle başlamaz ve "bakınız" içermez.
    """
    s = satir.strip()
    return (
        len(s) <= 100
        and "bakınız" not in s
        and "bölüm" not in s
        and not s.startswith(("(", "“", '"', "•", "-", "", "o "))
    )


def bolumlere_ayir(metin: str) -> Dict[str, str]:
    """Metni 5 standart bölüme ayırır.

    ZORLUK: Başlıklar KT'nin başındaki içindekiler listesinde de geçer
    ("Bu Kullanma Talimatında: 1. ... nedir ..."). Gerçek bölüm başlığı
    ise sonra gelir. Bu yüzden her başlığın SON geçtiği yeri alıyoruz ve
    sıralarının 1<2<3<4<5 olduğunu kontrol ediyoruz.
    """
    kucuk = tr_kucuk(metin)
    konumlar: List[Tuple[int, str]] = []
    for no, (kisa, _, desen) in enumerate(BOLUMLER, start=1):
        # Başlık satırı: isteğe bağlı "3." / "3)" numarası + anahtar ifade.
        # GERÇEK VERİDE ÖĞRENİLEN: Cipro ve Norvasc'ta gövdedeki başlıklarda
        # numara yok ("CİPRO nasıl kullanılır?"). Numarayı zorunlu tutan ilk
        # sürüm bu iki KT'yi bölümleyemedi.
        satir_deseni = rf"^[ \t]*(?:{no}\s*[.)])?[^\n]*?{desen}[^\n]*$"
        eslesmeler = [m for m in re.finditer(satir_deseni, kucuk, flags=re.M) if _baslik_gibi_mi(m.group(0))]
        if eslesmeler:
            konumlar.append((eslesmeler[-1].start(), kisa))

    konumlar.sort()
    # Sıra bozuksa (ör. bir başlık metin içinde tekrar geçmişse) güvenilmez say
    sirali = [k for _, k in konumlar] == [k for k, _, _ in BOLUMLER if k in {x for _, x in konumlar}]
    if len(konumlar) < 2 or not sirali:
        return {"genel": metin}

    bolumler: Dict[str, str] = {}
    giris = metin[: konumlar[0][0]].strip()
    if giris:
        bolumler["genel"] = giris
    for i, (bas, kisa) in enumerate(konumlar):
        son = konumlar[i + 1][0] if i + 1 < len(konumlar) else len(metin)
        bolumler[kisa] = metin[bas:son].strip()
    return bolumler


# GERÇEK VERİDE ÖĞRENİLEN: Cipro KT'sindeki "...mineral takviyeli içeceklerle
# (Örn. kalsiyumla zenginleştirilmiş portakal suyu)..." cümlesi "Örn." noktasında
# bölündü; kanıt ve cevap yarım kaldı. Bu kısaltmalardaki nokta cümle sonu sayılmaz.
_KISALTMALAR = ["Örn.", "örn.", "vb.", "vs.", "bkz.", "Bkz.", "Dr.", "Prof.", "yak.", "Yak.", "No.", "max.", "min."]


def cumlelere_bol(metin: str) -> List[str]:
    for k in _KISALTMALAR:
        metin = metin.replace(k, k[:-1] + "§")       # noktayı geçici olarak gizle
    parcalar = re.split(r"(?<=[.!?])\s+|\n+", metin)
    return [p.replace("§", ".").strip() for p in parcalar if p and p.strip()]


def parcala(metin: str, boyut: int = config.PARCA_KARAKTER) -> List[str]:
    """Cümleleri bölmeden ~boyut karakterlik parçalar oluşturur.

    NEDEN CÜMLE SINIRINDA: Bir cümleyi ortadan bölersek "alkolle
    birlikte KULLANMAYINIZ" cümlesinin "kullanmayınız" kısmı başka
    parçaya düşebilir; anlam tersine döner. Sağlıkta bu kabul edilemez.

    NEDEN 1 CÜMLE ÖRTÜŞME: Bir bilgi iki parçanın sınırına denk gelirse
    bağlam kaybolmasın diye her parça bir öncekinin son cümlesini tekrarlar.
    """
    cumleler = cumlelere_bol(metin)
    sonuc: List[str] = []
    mevcut: List[str] = []
    for c in cumleler:
        if mevcut and sum(len(x) + 1 for x in mevcut) + len(c) > boyut:
            sonuc.append(" ".join(mevcut))
            mevcut = [mevcut[-1]]
        mevcut.append(c)
    if mevcut:
        sonuc.append(" ".join(mevcut))
    return sonuc


def main() -> None:
    pdfler = sorted(config.HAM_PDF_KLASORU.glob("*.pdf"))
    if not pdfler:
        print(f"PDF bulunamadı. KT PDF'lerini şuraya koyun: {config.HAM_PDF_KLASORU}")
        return
    config.ISLENMIS_KLASOR.mkdir(parents=True, exist_ok=True)

    # Etkin madde: arayüzde etkin maddeyle arama için (ör. "parasetamol" -> Parol).
    # Kaynak TİTCK listesinin "Etkin Madde Adı" sütunu; bkz. data/etkin_maddeler.json
    etkin_dosyasi = config.KOK / "data" / "etkin_maddeler.json"
    etkinler = json.loads(etkin_dosyasi.read_text(encoding="utf-8")) if etkin_dosyasi.exists() else {}

    ilaclar = []
    parcalar = []
    for yol in pdfler:
        metin = pdf_metni(yol)
        if len(metin) < 200:
            # Taranmış (resim) PDF olabilir; OCR gerekir. Şimdilik atlıyoruz.
            print(f"  ATLANDI (metin yok, taranmış olabilir): {yol.name}")
            continue
        ad = ilac_adi(metin, yol.stem)
        bolumler = bolumlere_ayir(metin)
        ilaclar.append({"dosya": yol.name, "ilac": ad, "etkin_madde": etkinler.get(yol.stem, ""), "bolumler": bolumler})
        for kisa, bolum_metni in bolumler.items():
            for j, p in enumerate(parcala(bolum_metni)):
                parcalar.append({
                    "id": len(parcalar),
                    "ilac": ad,
                    "dosya": yol.name,
                    "bolum": kisa,
                    "bolum_adi": BOLUM_ADI[kisa],
                    "metin": p,
                    # Embedding'e ilaç ve bölüm adını da katıyoruz: kullanıcı
                    # "Parol'ün yan etkileri" diye sorduğunda bu bilgiler
                    # parça metninde geçmese bile eşleşmeye yardım eder.
                    "embed_metni": f"{ad} - {BOLUM_ADI[kisa]}: {p}",
                })
        bulunan = ", ".join(k for k in bolumler if k != "genel") or "YOK (tek parça)"
        print(f"  {ad:<40} bölümler: {bulunan}")

    config.BOLUMLER_DOSYASI.write_text(json.dumps(ilaclar, ensure_ascii=False, indent=1), encoding="utf-8")
    config.PARCALAR_DOSYASI.write_text(json.dumps(parcalar, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n{len(ilaclar)} ilaç, {len(parcalar)} parça kaydedildi -> {config.ISLENMIS_KLASOR}")


if __name__ == "__main__":
    main()
