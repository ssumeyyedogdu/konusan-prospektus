"""
ADIM 3: RAG = Retrieval-Augmented Generation (Erişimle Güçlendirilmiş Üretim)

Akış:
  soru -> [güvenlik ön kontrol]
       -> [arama: en yakın 4 parça]                     (indeks.py)
       -> [eşik kontrolü]
       -> [LLM-1: soruyu cevaplayan cümleyi AYNEN kopyala]
       -> [KOD: kopyalanan cümle gerçekten kaynakta mı?]
       -> [LLM-2: SADECE doğrulanmış cümleleri sade dille yaz]
       -> cevap + dayandığı resmi cümleler

NEDEN RAG (modele doğrudan sormak yerine):
Küçük bir model "Parol hamilelikte kullanılır mı?" sorusuna kendi
hafızasından cevap verirse uydurabilir (halüsinasyon). RAG'da modele
resmi metni gösterip "sadece buradan cevap ver" diyoruz. Model bir bilgi
kaynağı değil, bir okuma ve sadeleştirme aracı oluyor.

NEDEN İKİ AŞAMA (kanıt cümlesi, sonra cevap) — DENEYLE VARILAN TASARIM:
  Deneme 1: Tek adımda "kaynaklardan cevap ver, yoksa BILGI_YOK yaz".
    -> Model fiyat sorusunda BILGI_YOK yazmadı, alakasız bilgi sıraladı.
       Cevaplara soruyla ilgisiz uyarılar ve kaynakta olmayan cümleler ekledi.
  Deneme 2: Önce modele "kaynak soruyu cevaplıyor mu? EVET/HAYIR / VAR/YOK".
    -> Alakasız soruları reddetti ama "Alkol alabilir miyim?" sorusunu da
       reddetti; kaynakta "alkol almayınız" yazmasına rağmen. 4B'lik model
       soyut karar vermekte zayıf.
  Deneme 3 (bu dosya): Modelden KARAR değil, KOPYALAMA istiyoruz.
    Küçük modeller metinden cümle kopyalamada iyidir. Kopyalanan cümlenin
    kaynakta gerçekten geçip geçmediğini ise model değil KOD kontrol eder.
    Model bir şey uydurursa kaynakta bulunamaz ve elenir. Sonra sade cevap
    SADECE doğrulanmış cümlelerden yazılır, alakasız bilgi eklenemez.

HALÜSİNASYONA KARŞI KİLİTLER:
  1. Benzerlik eşiği: En iyi parça çok uzaksa modeli hiç çağırma.
  2. Kanıt doğrulama: Modelin kopyaladığı cümle kaynakta yoksa cevap verme.
  3. Daraltılmış girdi: Sade cevabı yazan model sadece kanıt cümlelerini görür.
  4. Cevap süzgeci: Sade cevaptaki, kanıtlarda karşılığı olmayan cümleler silinir.
"""
from __future__ import annotations

import re
from typing import List, Optional, Tuple

import config
from src import guvenlik, indeks, ollama_istemci
from src.pdf_isle import cumlelere_bol, tr_kucuk

KANIT_SISTEM = """Görevin: SORU'yu cevaplayan cümleleri KAYNAKLAR'dan AYNEN kopyalamak.

KURALLAR:
- Cümleyi hiç değiştirmeden, kelimesi kelimesine kopyala. Her cümleyi ayrı satıra yaz.
- Cevap olumsuz olsa da kopyala. Örnek: Soru "Süt ile içebilir miyim?", kaynakta
  "Süt ile birlikte almayınız." yazıyorsa bu cümleyi kopyala.
- En fazla 3 cümle seç. Sadece sorudaki konuyu doğrudan anlatan cümleleri seç.
  Örnek: Soru araba kullanmakla ilgiliyse, alkol veya doz cümlesi SEÇME.
- Hiçbir cümle soruyu cevaplamıyorsa sadece şunu yaz: YOK
- Açıklama, yorum, giriş cümlesi yazma."""

CEVAP_SISTEM = """Sen ilaç kullanma talimatlarını herkesin anlayacağı dille açıklayan bir yardımcısın.
Okuyucun yaşlı biri olabilir, okuma alışkanlığı az olabilir.

Sana resmi kullanma talimatından alınmış KANIT cümleleri ve bir SORU verilecek.

KURALLAR:
1. SADECE KANIT cümlelerindeki bilgiyi kullan. Hiçbir bilgi ekleme, tahmin yürütme.
2. Soruya doğrudan cevap ver. "Evet" veya "Hayır" ile BAŞLAMA; kaynaktaki ifadeyi kullan.
3. Kısa ve basit cümleler kur (en fazla 15 kelime). Tıbbi terimleri günlük dille söyle.
   Örnek: "hipertansiyon" yerine "yüksek tansiyon".
4. En fazla 3 cümle yaz. Sohbet cümlesi, yorum veya "endişelenmeyin" gibi ifadeler ekleme.
5. Türkçe yaz."""

BILMIYORUM = (
    "Bu sorunun cevabını ilacın kullanma talimatında bulamadım. "
    "Lütfen doktorunuza veya eczacınıza danışın."
)


def _kaynak_metni(parcalar: List[dict]) -> str:
    return "\n\n".join(
        f"[K{i}] ({p['ilac']} - {p['bolum_adi']})\n{p['metin']}" for i, p in enumerate(parcalar, 1)
    )


def _normalize(s: str) -> str:
    """Karşılaştırma için: küçük harf, noktalama yok, tek boşluk."""
    s = tr_kucuk(s)
    s = re.sub(r"[^\w°%]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def kanitlari_dogrula(cikti: str, parcalar: List[dict]) -> List[Tuple[str, int]]:
    """Modelin kopyaladığı cümlelerden kaynakta GERÇEKTEN geçenleri döndürür.

    Dönüş: [(cümle, parça_numarası), ...]   parça_numarası 1'den başlar.

    Kural: Cümle, normalize edilmiş hâliyle bir parçanın içinde aynen geçmeli.
    Model küçük kopyalama hataları yapabilir (bir kelimeyi eksik yazmak gibi).
    Bu yüzden ikinci bir kural da var: cümlenin kelimelerinin en az %85'i aynı
    parçada geçiyorsa kabul ediyoruz. Uydurulmuş bir cümle bu testi geçemez.
    """
    norm_parcalar = [_normalize(p["metin"]) for p in parcalar]
    dogrulanan: List[Tuple[str, int]] = []
    for satir in cikti.split("\n"):
        satir = re.sub(r"^\s*(?:[-*•]|\d+[.)]|\[K\d+\])\s*", "", satir).strip().strip('"“”')
        n = _normalize(satir)
        if len(n.split()) < 3:          # "YOK" veya anlamsız kısa satırlar
            continue
        for i, np_ in enumerate(norm_parcalar, 1):
            kelimeler = n.split()
            parca_kelimeleri = set(np_.split())
            ortak = sum(k in parca_kelimeleri for k in kelimeler) / len(kelimeler)
            if n in np_ or ortak >= 0.85:
                tam = _tam_cumle(n, parcalar[i - 1]["metin"])
                if all(tam != c for c, _ in dogrulanan):      # aynı cümle iki kez gelmesin
                    dogrulanan.append((tam, i))
                break
    return dogrulanan


def _tam_cumle(kopya_norm: str, parca_metni: str) -> str:
    """Modelin kopyaladığı (belki yarım) cümleyi, kaynaktaki TAM cümleyle değiştirir.

    NEDEN: Denemede model "Gerekli olduğunda hamilelik sırasında kullanılabilir;
    mümkün olan en düşük dozu en kısa süre kullanınız." cümlesinin sadece ikinci
    yarısını kopyaladı. Asıl bilgi (kullanılabilir) kayboldu, cevabı yazan
    model de "Hamileyseniz ilaç kullanmayın" diye tam tersini uydurdu.
    Kopyayı kaynaktaki tam cümleye genişletmek bu bağlam kaybını önler.
    """
    kopya = set(kopya_norm.split())
    en_iyi, en_iyi_skor = kopya_norm, 0.0
    for c in cumlelere_bol(parca_metni):
        kelimeler = set(_normalize(c).split())
        skor = len(kopya & kelimeler) / (len(kopya) or 1)
        if skor > en_iyi_skor:
            en_iyi, en_iyi_skor = c, skor
    return en_iyi


_ASCII = str.maketrans("çğıöşüâîû", "cgiosuaiu")
_ONEMSIZ = {"evet", "hayır", "bu", "şu", "ve", "ile", "için", "bir", "siz", "size", "sizin",
            "gibi", "daha", "çok", "en", "ama", "veya", "ya", "da", "de", "ki", "mi", "ise", "olursa"}

# Prospektüslerde sık geçen tıbbi/resmi kelime -> günlük karşılığı.
# NEDEN: Sadeleştirme süzgeci, doğru sadeleştirilmiş "Nadiren ciltte döküntü
# olabilir" satırını, kaynakta "seyrek olarak deri döküntüsü" yazdığı için
# uydurma sandı. Kökleri karşılaştırmadan önce eş anlamlıları aynı kelimeye
# çeviriyoruz. Gerçek veride yeni yanlış alarmlar görürseniz buraya ekleyin.
_ESANLAMLILAR = [
    (r"\bnadir\w*", "seyrek"),
    (r"\bcilt\w*", "deri"),
    (r"\bmuhafaza\w*", "sakla"),
    (r"\bhekim\w*", "doktor"),
    (r"\bgebe\w*", "hamile"),
    (r"\bemzir\w*", "emzir"),
    (r"\bhipertansiyon\w*", "yüksek tansiyon"),
    (r"\bkaraciğer\w*", "karaciğer"),
    (r"\bböbrek\w*", "böbrek"),
    (r"°\s*c\b", " derece"),
    (r"\bderece\w*", "derece"),
    (r"\bilaç\w*|\bilac\w*", "ilaç"),
    # Kısa kökler: ilk 4 harf "yüzüm/yüzde" veya "şişti/şişme" farkını yakalayamaz
    (r"\byüz\w*", "yüz"),
    (r"\bşiş\w*", "şiş"),
    (r"\baraba\w*|\baraç\w*|\bsürüş\w*", "araç"),
    # Gerçek veride: "Yemekten önce mi sonra mı?" sorusuna Aerius KT'si "aç ya da
    # tok karnına" / "besinlerle beraber" diyor; konu kuralı bunları eşleştiremedi.
    (r"\bbesin\w*|\byiyecek\w*|\byemek\w*|\baç karn\w*|\btok karn\w*", "yemek"),
]

# Soru kalıbı kelimelerinin kökleri: konu kontrolünde sayılmaz.
# NEDEN: "Bu ilacı kullanabilir miyim?" sorusunda konuyu belirleyen kelime
# yok; "kullan", "ilaç", "miyim" her kanıtta zaten geçebilir.
_SORU_KALIBI = {"ilac", "kull", "miyi", "muyu", "nasi", "nedi", "nele", "hang", "olur", "yapm",
                "yapa", "gere", "alab", "iceb", "vere", "kac", "hast", "kiml", "kims", "acab"}


# Yazıyla sayılar -> rakam. GERÇEK VERİDE ÖĞRENİLEN: Arveles KT'si "son üç
# aylık dönem" derken sade metin "son 3 ayında" yazdı; sayı kuralı "3"ü kaynakta
# bulamayıp doğru satırı sildi. "bir", "altı", "on" bilerek yok: "bir tablet",
# "18 yaş altı", "on iki parmak" gibi kullanımlarda yanlış sayı üretirlerdi.
_SAYI_KELIMELERI = {"iki": "2", "üç": "3", "dört": "4", "beş": "5", "yedi": "7", "sekiz": "8",
                    "dokuz": "9", "yirmi": "20", "otuz": "30", "kırk": "40", "elli": "50", "yüz": "100"}


def _sayilari_rakama_cevir(s: str) -> str:
    """Küçük harfli metindeki yazıyla sayıları rakama çevirir ("üç ay" -> "3 ay").

    Binlik ayracını da kaldırır ("1.000" -> "1000"): kaynakta "1.000 hastanın
    birinden az", sade metinde "1000 kişinin birinden az" yazılınca sayı tutmuyordu.
    """
    s = re.sub(r"(\d)\.(\d{3})\b", r"\1\2", s)
    return re.sub(r"\b(" + "|".join(_SAYI_KELIMELERI) + r")\b", lambda m: _SAYI_KELIMELERI[m.group(1)], s)


def _kokler(s: str) -> List[str]:
    """Kelimeleri kaba köklerine indirger: ilk 4 harf, Türkçe karakterler ASCII.

    NEDEN: Türkçe sondan eklemeli bir dil. "kullanılır", "kullanın",
    "kullanmadan" aynı kökten gelir. Gerçek bir kök bulucu (ör. Zemberek)
    daha doğru olurdu ama Java gerektirir. İlk 4 harf bu iş için yeterli
    ve açıklaması kolay bir yaklaşık çözüm.
    """
    s = _sayilari_rakama_cevir(tr_kucuk(s))
    for desen, yerine in _ESANLAMLILAR:
        s = re.sub(desen, yerine, s)
    kelimeler = re.findall(r"\w+", s)
    kokler = [k.translate(_ASCII)[:4] for k in kelimeler if k not in _ONEMSIZ and len(k) >= 3 and not k.isdigit()]
    # Sayılar kesilmeden ayrıca eklenir (sayı kuralı için, bkz. dayanak_orani)
    return kokler + re.findall(r"\d+", s)


def _evet_hayir_sil(cumle: str) -> str:
    """Cümle başındaki "Evet,"/"Hayır," kelimesini siler.

    GERÇEK VERİDE ÖĞRENİLEN (60 soruluk değerlendirme): Aerius'un KT'si
    "araç kullanma becerinizi etkilemesi beklenmemektedir" derken model
    "Hayır, ..." diye başladı; Norvasc ve Glifor'da da benzer çelişkili
    "Hayır" cevapları çıktı. Evet/hayır soyut bir karardır ve 4B model
    bunda zayıf (2. yinelemenin dersi). Üstelik bu iki kelime süzgecin
    önemsiz kelimeler listesinde olduğu için HİÇ denetlenmiyordu.
    Denetlenemeyen kararı göstermek yerine siliyoruz; cevabın geri kalanı
    kaynaktaki ifadeyi zaten taşıyor.
    """
    yeni = re.sub(r"^(evet|hayır|hayir|Evet|Hayır|EVET|HAYIR)\b\s*[,.!:]?\s*", "", cumle)
    return (yeni[:1].upper() + yeni[1:]) if yeni else ""


def cevabi_suz(cevap: str, kanitlar: List[Tuple[str, int]], esik: float = 0.6) -> str:
    """Sade cevaptaki, kanıtlara dayanmayan cümleleri siler.

    NEDEN: Denemede model, kanıtta "gerektiğinde hamilelikte kullanılabilir"
    yazarken "Hamileyseniz ilaç kullanmayın" yazdı; tam tersini. Kanıtta
    olmayan "Araba kullanmak güvenli değildir" cümlesini de uydurdu.
    Bu yüzden cevabı da kodla denetliyoruz: bir cümlenin kelime köklerinin
    en az %60'ı kanıt cümlelerinde geçmiyorsa o cümle uydurma sayılır.

    SINIRLILIK (rapora yazın): Bu kontrol "hiç olmayan bilgiyi" yakalar
    ama aynı kelimelerle kurulmuş bir olumsuzluk hatasını ("alın" yerine
    "almayın") her zaman yakalayamaz. Bu yüzden arayüz kanıt cümlelerini
    de her zaman cevabın altında gösterir.
    """
    kanit_kokleri = [k for c, _ in kanitlar for k in _kokler(c)]
    kanit_metni = " ".join(c for c, _ in kanitlar)
    tutulan = []
    for cumle in cumlelere_bol(cevap):
        oran = dayanak_orani(cumle, kanit_kokleri)
        if oran is not None and oran >= esik and not olumsuzluk_celiskisi(cumle, kanit_metni):
            tutulan.append(_evet_hayir_sil(cumle.strip()))
    return " ".join(c for c in tutulan if c)


# Türkçe olumsuzluk ekleri (fiil içinde). "-madan/-meden" ("kullanmadan önce")
# olumsuzluk değil, bu yüzden listede yok.
_OLUMSUZ_EK = re.compile(
    r"m[ae]y[ıiuü]n|m[ae]m[ae]l[ıi]|m[ıiuü]yor|m[ae]m[ae]kte|m[ae]m[ıiuü]ş|m[ae]d[ıi]k?\b|"
    r"m[ae]y[ae]c[ae]k|m[ae]z\b|m[ae]zs|m[ae]y[ıiuü]p|m[ae]s[ıi]n\b|m[ae]y[ae]n\b"
)


_YARDIMCI_FIILLER = {"ol", "et", "ed", "yap", "bul"}  # "ver-", "gel-" bilerek yok: "vermeyiniz" anlam taşır


def _kelime_kutuplari(metin: str) -> List[Tuple[str, bool]]:
    """Her içerik kelimesi için (kök, olumsuz_mu) listesi.

    Olumsuzluk iki yoldan gelir:
      - fiil içindeki ek: "kullanmayın", "bildirilmemiştir", "beklenmiyor"
      - ardından gelen "değil"/"yok": "güvenli değildir", "riski yok"
    """
    kelimeler = re.findall(r"\w+", tr_kucuk(metin))
    sonuc = []
    for i, k in enumerate(kelimeler):
        if k in _ONEMSIZ or len(k) < 3 or k.isdigit() or k.startswith(("değil", "yok")):
            continue
        sonraki = kelimeler[i + 1] if i + 1 < len(kelimeler) else ""
        # Ek aramasını 2. harften başlatıyoruz: "al-may-ınız", "iç-me-yin" gibi
        # 2 harfli fiil kökleri var. (İlk sürüm 4. harften başlıyordu ve
        # "almayınız"daki olumsuzluğu hiç görmüyordu.)
        ek = _OLUMSUZ_EK.search(k, 2)
        olumsuz = bool(ek) or sonraki.startswith(("değil", "yok"))
        # Kutup karşılaştırması için kök: olumsuzluk veya yeterlilik ("-abil")
        # ekinden önceki kısım. Böylece "al-abilirsiniz" ile "al-mayınız" aynı
        # fiil sayılır ("alab" / "alma" ilk-4-harf kökleri farklı çıkıyordu).
        yeter = re.compile(r"[ae]bil").search(k, 2)
        kesim = min([m.start() for m in (ek, yeter) if m] or [len(k)])
        kok = k[:kesim].translate(_ASCII)[:4]
        # Yardımcı fiiller ("ol-abilir", "ed-ilir", "yap-ılmaz") anlam taşımaz;
        # GERÇEK VERİDE ÖĞRENİLEN: "Kusma veya ishal olabilir" satırı, kaynakta
        # "ol-" hep olumsuz geçtiği için ("olmaz", "olmayan") çelişkili sayılıp silindi.
        if kok in _YARDIMCI_FIILLER:
            continue
        sonuc.append((kok, olumsuz))
    return sonuc


def _ayni_kok(a: str, b: str) -> bool:
    """Kısa köklerde (ör. "al", "ic") tam eşitlik iste; yoksa "al" ile "alko"(alkol) eşleşirdi."""
    if len(a) < 4 or len(b) < 4:
        return a == b
    return a.startswith(b) or b.startswith(a)


def olumsuzluk_celiskisi(cumle: str, kaynak: str) -> bool:
    """Cümle, kaynaktaki bir kelimenin olumlu/olumsuz hâlini tersine çeviriyor mu?

    GERÇEK VERİDE ÖĞRENİLEN: Parol KT'sinde "hamilelikte kullanım
    güvenliliği ile ilgili zararlı etkiler bildirilmemiştir" yazıyor.
    Model bunu "PAROL'ün hamilelikte kullanımı güvenli değildir" diye
    çevirdi; anlamın TAM TERSİ. Kelimeler kaynakta geçtiği için kök
    süzgeci bunu yakalayamadı (README'de "bilinen sınırlılık" olarak
    öngörülmüştü).

    Kural: Cevaptaki bir kelimenin kökü kaynakta geçiyor ama kaynaktaki
    HİÇBİR geçişi cevaptakiyle aynı kutupta (olumlu/olumsuz) değilse,
    cümle çelişkili sayılır.
    Örnek: kaynakta "güvenliliği" (olumlu), cevapta "güvenli değil" (olumsuz) -> çelişki.

    SINIRLILIK: Anlamca olumsuz ama dilbilgisi olarak olumlu ifadeleri
    ("riskli", "zararlı") veya çift olumsuzlukları tam çözemez. Kaba ama
    tutucu bir kuraldır: şüphede cümleyi siler, uydurmaktansa eksik söyler.
    """
    kaynak_kutup: dict = {}
    for kok, olumsuz in _kelime_kutuplari(kaynak):
        kaynak_kutup.setdefault(kok, set()).add(olumsuz)
    for kok, olumsuz in _kelime_kutuplari(cumle):
        eslesen = [v for k, v in kaynak_kutup.items() if _ayni_kok(k, kok)]
        if eslesen and all(olumsuz not in v for v in eslesen):
            return True
    return False


def konu_uyuyor_mu(soru: str, kanitlar: List[Tuple[str, int]], parcalar: List[dict]) -> bool:
    """Kanıtlar, sorunun KONUSUYLA ilgili mi?

    NEDEN: Değerlendirmede, emzirme bilgisi olmayan bir prospektüste
    "Emzirirken kullanabilir miyim?" sorusuna sistem hamilelik cümlelerini
    kanıt gösterip "Hamilelik sırasında kullanabilirsiniz" dedi. Köpek,
    bitki çayı ve araba sorularında da alakasız (ama gerçek) uyarılar verdi.
    Kanıt doğrulama sadece cümlenin KAYNAKTA olduğunu kontrol ediyordu,
    SORUYLA ilgili olduğunu değil.

    Kural: Sorudaki içerik kelimelerinden (soru kalıbı dışındakiler) en az
    biri, kanıt cümlelerinde veya kanıtın geldiği bölümün başlığında geçmeli.
    Sorunun hiç içerik kelimesi yoksa ("Ne için kullanılır?") kontrol atlanır.
    """
    soru_kokleri = [k for k in _kokler(soru) if k not in _SORU_KALIBI and not k.isdigit()]
    if not soru_kokleri:
        return True
    kanit_metni = " ".join(f"{c} {parcalar[n - 1]['bolum_adi']}" for c, n in kanitlar)
    kanit_kokleri = _kokler(kanit_metni)
    return any(kk.startswith(k) or k.startswith(kk) for k in soru_kokleri for kk in kanit_kokleri)


def dayanak_orani(cumle: str, kaynak_kokleri: List[str]) -> Optional[float]:
    """Cümlenin kelime köklerinin yüzde kaçı kaynakta geçiyor? (0-1)

    Hem soru-cevapta (cevabi_suz) hem sadeleştirmede (sadelestir.py)
    aynı kural kullanılsın diye ayrı fonksiyon. Kökü olmayan (boş,
    sadece noktalama) satırlar için None döner.
    """
    kokler = _kokler(cumle)
    if not kokler:
        return None
    # SAYI KURALI: Cümledeki her sayı kaynakta da geçmeli. Aksi hâlde 0 döner.
    # NEDEN: Kelime oranı sayılara bakmaz; "Bir seferde 8 tablet alın"
    # cümlesi kelimeleri kaynakta geçtiği için kabul edilebilirdi. Dozda
    # tek bir yanlış sayı bile tehlikelidir, bu yüzden sayılar kesin eşleşmeli.
    # (Sayıları kaynak köklerinden çıkarabilmek için kökler sayıları da içerir.)
    sayilar = re.findall(r"\d+", _sayilari_rakama_cevir(tr_kucuk(cumle)))
    if any(s not in kaynak_kokleri for s in sayilar):
        return 0.0
    return sum(any(kk.startswith(k) or k.startswith(kk) for kk in kaynak_kokleri) for k in kokler) / len(kokler)


def cevapla(soru: str, ilac: Optional[str] = None) -> dict:
    """Soruyu cevaplar. Dönen sözlük arayüzde ve değerlendirmede kullanılır:
      cevap: gösterilecek metin
      kanitlar: cevabın dayandığı, doğrulanmış resmi cümleler
      kaynaklar: kanıtların geldiği parçalar
      bulunan: aramada gelen tüm parçalar (değerlendirme için)
      durum: "acil" | "bilgi_yok" | "cevap"
    """
    bos = {"kanitlar": [], "kaynaklar": [], "bulunan": []}

    # Kilit 0: acil durum -> modeli hiç çalıştırma
    if guvenlik.acil_mi(soru):
        return {**bos, "cevap": guvenlik.ACIL_MESAJ, "durum": "acil"}

    bulunan = indeks.ara(soru, ilac=ilac)

    # Kilit 1: benzerlik eşiği
    if not bulunan or bulunan[0]["skor"] < config.BENZERLIK_ESIGI:
        return {**bos, "bulunan": bulunan, "cevap": BILMIYORUM, "durum": "bilgi_yok"}

    # Kilit 2: kanıt cümlesi kopyala + kodla doğrula
    kanit_ciktisi = ollama_istemci.sohbet(
        KANIT_SISTEM, f"KAYNAKLAR:\n{_kaynak_metni(bulunan)}\n\nSORU: {soru}", en_fazla_token=400
    )
    kanitlar = kanitlari_dogrula(kanit_ciktisi, bulunan)
    # Kilit 2b: kanıt soruyla aynı konuda mı?
    if not kanitlar or not konu_uyuyor_mu(soru, kanitlar, bulunan):
        return {**bos, "bulunan": bulunan, "cevap": BILMIYORUM, "durum": "bilgi_yok"}

    # Kilit 3: sade cevabı SADECE kanıtlardan yaz
    kanit_metni = "\n".join(f"- {c}" for c, _ in kanitlar)
    ham_cevap = ollama_istemci.sohbet(CEVAP_SISTEM, f"KANIT:\n{kanit_metni}\n\nSORU: {soru}", en_fazla_token=200)

    # Kilit 4: cevaptaki dayanaksız cümleleri sil; hiçbiri kalmazsa kanıtları göster
    cevap = cevabi_suz(ham_cevap, kanitlar) or " ".join(c for c, _ in kanitlar)

    # Uyarı hem soruya hem cevaba bakar: Majezik'te soru "günde kaç kez" iken
    # cevap "300 mg'a kadar artırabilirsiniz" oldu ve uyarı çıkmadı.
    uyari = guvenlik.risk_uyarisi(soru + " " + cevap)
    if uyari:
        cevap += "\n\n" + uyari

    numaralar = sorted({n for _, n in kanitlar})
    kaynaklar = [dict(bulunan[n - 1], etiket=f"K{n}") for n in numaralar]
    return {
        "cevap": cevap,
        "ham_cevap": ham_cevap,  # süzgeçten önceki hâl: raporda "kaç cümle silindi" analizi için
        "kanitlar": [{"cumle": c, "etiket": f"K{n}", "bolum_adi": bulunan[n - 1]["bolum_adi"]} for c, n in kanitlar],
        "kaynaklar": kaynaklar,
        "bulunan": bulunan,
        "durum": "cevap",
    }
