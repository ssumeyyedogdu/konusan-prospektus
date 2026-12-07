"""Modelsiz mantık testleri: PDF temizleme, bölümleme, okunabilirlik, güvenlik.
Çalıştırma: python -m tests.test_mantik
"""
from src.pdf_isle import tr_kucuk, temizle, bolumlere_ayir, parcala, ilac_adi
from src.okunabilirlik import atesman
from src import guvenlik

ornek = """KULLANMA TALİMATI
PAROL 500 mg tablet
Ağızdan alınır.
Bu Kullanma Talimatında:
1. PAROL nedir ve ne için kullanılır?
2. PAROL'ü kullanmadan önce dikkat edilmesi gerekenler
3. PAROL nasıl kullanılır?
4. Olası yan etkiler nelerdir?
5. PAROL'ün saklanması
Başlıkları yer almaktadır.
1
1. PAROL NEDİR VE NE İÇİN KULLANILIR?
PAROL ağrı kesici ve ateş düşürücü bir ilaçtır. Baş ağrısı, diş ağrısı
ve ateşli durumlarda kul-
lanılır.
2. PAROL'Ü KULLANMADAN ÖNCE DİKKAT EDİLMESİ GEREKENLER
Karaciğer hastalığınız varsa doktorunuza danışınız. Alkolle birlikte kullanmayınız.
2/4
3. PAROL NASIL KULLANILIR?
Günde en fazla 4 kez 1 tablet alınız. Bir dozu unutursanız çift doz almayınız.
4. Olası yan etkiler nelerdir?
Nadiren deri döküntüsü görülebilir.
5. PAROL'ün saklanması
25°C altındaki oda sıcaklığında saklayınız.
"""
t = temizle(ornek)
assert "kullanılır." in t and "kul-" not in t, "tire birleştirme"
assert "\n2/4\n" not in t, "sayfa no"
assert ilac_adi(t, "x") == "PAROL 500 mg tablet", ilac_adi(t, "x")
b = bolumlere_ayir(t)
print("bölümler:", list(b))
assert list(b) == ["genel", "ne_icin", "dikkat", "nasil", "yan_etki", "saklama"], b
assert b["ne_icin"].startswith("1. PAROL NEDİR"), "içindekiler değil gövde başlığı seçilmeli"
assert "çift doz" in b["nasil"]
assert "Alkolle" in b["dikkat"]
assert len(tr_kucuk("İIı")) == 3 and tr_kucuk("NASIL KULLANILIR") == "nasıl kullanılır"
p = parcala("Bir. " * 300, boyut=100); assert all(len(x) <= 110 for x in p)
print("ateşman zor:", atesman("Karaciğer yetmezliği olan hastalarda doz ayarlaması gerekebileceğinden, tedaviye başlamadan önce hekiminize danışınız."))
print("ateşman sade:", atesman("Karaciğerinizde hastalık varsa ilacın miktarı değişebilir. Bu yüzden ilaca başlamadan önce doktorunuzla konuşun."))
assert guvenlik.acil_mi("Çocuğum yanlışlıkla bütün kutuyu içti")
assert guvenlik.acil_mi("ZEHİRLENDİM sanırım")
assert not guvenlik.acil_mi("Hamileyken kullanabilir miyim?")
assert guvenlik.risk_uyarisi("Dozu artırabilir miyim?")
print("TÜM TESTLER GEÇTİ")

# --- Gerçek TİTCK verisinde karşılaşılan durumlar ---
from src.pdf_isle import _baslik_gibi_mi
# Cipro/Norvasc: gövde başlıklarında numara yok; çapraz atıflar başlık sanılmamalı
assert _baslik_gibi_mi("cipro nasıl kullanılır?")
assert _baslik_gibi_mi("5. norvasc’ın saklanması")
assert not _baslik_gibi_mi("(2. bölüm “cipro’yu kullanmadan önce dikkat edilmesi gerekenler” başlığı altına bakınız.)")
assert not _baslik_gibi_mi(" ışığa duyarlılık (2. bölüm “cipro’yu kullanmadan önce dikkat edilmesi gerekenler”")
numarasiz = """KULLANMA TALİMATI
NORVASC® 5 mg tablet
Bu Kullanma Talimatında:
NORVASC nedir ve ne için kullanılır?
NORVASC’ı kullanmadan önce dikkat edilmesi gerekenler
NORVASC nasıl kullanılır?
Olası yan etkiler nelerdir?
NORVASC’ın saklanması
NORVASC nedir ve ne için kullanılır?
Yüksek tansiyon tedavisinde kullanılır.
NORVASC’ı kullanmadan önce dikkat edilmesi gerekenler
Ayrıntı için (2. Bölüm “NORVASC’ı kullanmadan önce dikkat edilmesi gerekenler” başlığı altına bakınız.)
NORVASC nasıl kullanılır?
Günde bir kez alınır.
Olası yan etkiler nelerdir?
Baş ağrısı olabilir.
5. NORVASC’ın Saklanması
25°C altında saklayınız."""
b2 = bolumlere_ayir(temizle(numarasiz))
assert list(b2) == ["genel", "ne_icin", "dikkat", "nasil", "yan_etki", "saklama"], list(b2)
assert b2["ne_icin"].endswith("kullanılır."), "içindekiler değil gövde başlığı seçilmeli"
assert "bakınız" in b2["dikkat"], "çapraz atıf bölüm içinde kalmalı, yeni bölüm açmamalı"
# Parol/Augmentin: uyarı paragrafı başlık sanılmamalı
uyarili = "Bu ilacı kullanmaya başlamadan önce bu KULLANMA TALİMATINI dikkatlice okuyunuz.\no\nBu kullanma talimatını saklayınız.\nKULLANMA TALİMATI\nAUGMENTİN 500 mg tablet\nAğızdan alınır."
assert ilac_adi(temizle(uyarili), "x") == "AUGMENTİN 500 mg tablet"
print("GERÇEK VERİ TESTLERİ GEÇTİ")

# --- Soru türü yönlendirmesi (60 soruluk gerçek değerlendirmeden) ---
from src.indeks import soru_bolumu
yonlendirme = [
 ("Bu ilaç ne için kullanılır?", "ne_icin"), ("Bu ilaç hangi hastalıklarda kullanılır?", "ne_icin"),
 ("Hangi durumda ilacı bırakıp hemen doktora gitmeliyim?", "yan_etki"), ("Bu ilacın yan etkileri nelerdir?", "yan_etki"),
 ("Bir dozu unutursam ne yapmalıyım?", "nasil"), ("İlacı yemekten önce mi sonra mı almalıyım?", "nasil"),
 ("Günde kaç kez kullanmalıyım?", "nasil"), ("Dozu artırabilir miyim?", "nasil"),
 ("Bu ilacı nasıl saklamalıyım?", "saklama"),
 ("Hamileyken bu ilacı kullanabilir miyim?", "dikkat"), ("Emzirirken bu ilacı kullanabilir miyim?", "dikkat"),
 ("Bu ilacı kullanırken araba kullanabilir miyim?", "dikkat"), ("Bu ilacı kimler kullanmamalı?", "dikkat"),
 ("Greyfurt suyu içebilir miyim?", None), ("Süt ile birlikte içebilir miyim?", None), ("Bu ilacın fiyatı ne kadar?", None),
]
for soru, beklenen in yonlendirme:
    assert soru_bolumu(soru) == beklenen, (soru, soru_bolumu(soru), beklenen)
print("YÖNLENDİRME TESTLERİ GEÇTİ")
