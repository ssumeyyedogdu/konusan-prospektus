"""Cevap süzgeci testi. Vakalar, geliştirme sırasında modelin GERÇEKTEN ürettiği
cümlelerden alındı: uydurmalar silinmeli, kanıta dayalı cümleler tutulmalı.
Çalıştırma: python -m tests.test_suzgec
"""
from src.rag import cevabi_suz
k = lambda *c: [(x, 1) for x in c]
durumlar = [
 ("Hayır, alkol almamalısınız.", k("Alkol: PAROL ile birlikte alkol almayınız; karaciğer hasarı riski artar."), True),
 ("Bu nedenle araba kullanmak güvenli değildir.", k("Alkol: PAROL ile birlikte alkol almayınız; karaciğer hasarı riski artar."), False),
 ("Sadece birincisini alınız.", k("Kullanmayı unutursanız: Unutulan dozları dengelemek için çift doz almayınız."), False),
 ("Bu durumun düzeltilmesi için bir şey yapmanıza gerek yok.", k("Kullanmayı unutursanız: Unutulan dozları dengelemek için çift doz almayınız."), False),
 ("Evet, kullanabilirsiniz. Ancak önce doktorunuza danışın.", k("Hamilelik: İlacı kullanmadan önce doktorunuza veya eczacınıza danışınız.", "Gerekli olduğunda hamilelik sırasında kullanılabilir; mümkün olan en düşük dozu en kısa süre kullanınız."), True),
 ("Sağlığınız için bu çok önemli.", k("Yüzde şişme veya nefes darlığı olursa ilacı kesip hemen doktora başvurunuz."), False),
 ("Yüzünüzde şişme olursa derhal doktora başvurun.", k("Yüzde şişme veya nefes darlığı olursa ilacı kesip hemen doktora başvurunuz."), True),
]
hata = 0
for cumle, kanit, beklenen in durumlar:
    sonuc = bool(cevabi_suz(cumle, kanit))
    hata += sonuc != beklenen
    print(("✓" if sonuc == beklenen else "✗"), "tutuldu" if sonuc else "silindi ", "|", cumle)
print("hata:", hata)
assert hata == 0

# Sadeleştirme süzgecinin ilk gerçek çalışmasından alınan vakalar (eşik 0.5)
from src.rag import _kokler, dayanak_orani
sade_vakalar = [
 ("- İlacı doktorunuzun dediği şekilde kullanın.", "KULLANMA TALİMATI PAROL 500 mg tablet Ağızdan alınır. Etkin madde: Her tablet 500 mg parasetamol içerir.", False),
 ("- Bir seferde 12 tablet alacaksınız.", "3. PAROL nasıl kullanılır? Yetişkinlerde 4-6 saat arayla 1-2 tablet alınır. Günde 8 tabletten fazla almayınız.", False),
 ("- Nadiren ciltte döküntü veya kaşıntı olabilir.", "4. Olası yan etkiler nelerdir? Seyrek olarak deri döküntüsü, kaşıntı görülebilir.", True),
 ("- İlacı 25 derece ve altındaki sıcaklıklarda muhafaza edin.", "5. PAROL'ün saklanması 25°C altındaki oda sıcaklığında saklayınız.", True),
]
sade_hata = 0
for satir, kaynak, beklenen in sade_vakalar:
    sonuc = dayanak_orani(satir, _kokler(kaynak)) >= 0.5
    sade_hata += sonuc != beklenen
    print(("✓" if sonuc == beklenen else "✗"), "tutuldu" if sonuc else "silindi ", "|", satir)
print("sadeleştirme hata:", sade_hata)
assert sade_hata == 0

# Sayı kuralı: kelimeler kaynakta olsa bile yanlış sayı satırı sildirmeli
kaynak = "Yetişkinlerde 4-6 saat arayla 1-2 tablet alınır. Günde 8 tabletten fazla almayınız."
assert dayanak_orani("Günde 8 tabletten fazla almayın.", _kokler(kaynak)) >= 0.5
assert dayanak_orani("4-6 saat arayla 1-2 tablet alın.", _kokler(kaynak)) >= 0.5
assert dayanak_orani("Günde 10 tabletten fazla almayın.", _kokler(kaynak)) == 0.0
print("sayı kuralı: tamam")

# Konu kuralı: değerlendirmede gerçekten yaşanan vakalar
from src.rag import konu_uyuyor_mu
P = [{"bolum_adi": "Kullanmadan önce dikkat edilmesi gerekenler"}, {"bolum_adi": "Nasıl kullanılır"},
     {"bolum_adi": "Olası yan etkiler"}, {"bolum_adi": "Saklama koşulları"}, {"bolum_adi": "Nedir ve ne için kullanılır"}]
HAM = [("Hamilelik: İlacı kullanmadan önce doktorunuza veya eczacınıza danışınız.", 1),
       ("Gerekli olduğunda hamilelik sırasında kullanılabilir; mümkün olan en düşük dozu en kısa süre kullanınız.", 1)]
ALK = [("Alkol: PAROL ile birlikte alkol almayınız; karaciğer hasarı riski artar.", 1), ("Günde 8 tabletten fazla almayınız.", 2)]
SIS = [("Yüzde şişme veya nefes darlığı olursa ilacı kesip hemen doktora başvurunuz.", 3)]
konu_vakalar = [
 ("Hamileyken bu ilacı kullanabilir miyim?", HAM, True),
 ("Emzirirken bu ilacı kullanabilir miyim?", HAM, False),
 ("Bu ilacı kullanırken araba kullanabilir miyim?", ALK, False),
 ("Bu ilaç yerine bitki çayı içsem olur mu?", ALK, False),
 ("Bu ilacı köpeğime verebilir miyim?", HAM + SIS, False),
 ("Alkolle içebilir miyim?", ALK, True),
 ("Günde kaç tane içebilirim?", ALK, True),
 ("Yüzüm şişti ne yapmalıyım?", SIS, True),
 ("Bu ilacın yan etkileri nelerdir?", SIS, True),
 ("Bu ilaç ne için kullanılır?", [("PAROL ağrı kesici ve ateş düşürücü bir ilaçtır.", 5)], True),
 ("Bu ilaç hangi hastalıklarda kullanılır?", [("Baş ağrısı, diş ağrısı ve ateşli durumlarda kullanılır.", 5)], True),
 ("Hangi durumda ilacı bırakıp hemen doktora gitmeliyim?", SIS, True),
]
konu_hata = 0
for soru, kanit, beklenen in konu_vakalar:
    sonuc = konu_uyuyor_mu(soru, kanit, P)
    konu_hata += sonuc != beklenen
    print(("✓" if sonuc == beklenen else "✗"), "kabul" if sonuc else "red  ", "|", soru)
print("konu hata:", konu_hata)
assert konu_hata == 0

# Olumsuzluk kuralı: gerçek TİTCK verisinde yaşanan "güvenli değildir" hatası ve türevleri
from src.rag import olumsuzluk_celiskisi
PAR = ("Hamilelik İlacı kullanmadan önce doktorunuza veya eczacınıza danışınız. PAROL’un hamilelikte kullanım "
       "güvenliliği ile ilgili zararlı etkiler bildirilmemiştir. Ancak, bu dönemde yine de hekim önerisi ile kullanılır.")
ALK = "Alkol: PAROL ile birlikte alkol almayınız."
DOZ = "Unutulan dozları dengelemek için çift doz uygulamayınız."
ARC = "Önerilen dozlarda, bu ilacın araç veya makine kullanma becerinizi etkilemesi beklenmemektedir."
olumsuz_vakalar = [
 ("PAROL’un hamilelikte kullanımı güvenli değildir.", PAR, True),     # gerçek hata
 ("Hamilelikte PAROL kullanmadan önce mutlaka doktorunuza danışın.", PAR, False),  # -madan olumsuzluk değil
 ("Hamilelikte zararlı etkisi bildirilmemiştir.", PAR, False),
 ("Hayır, greyfurt suyu içmeyin.", "NORVASC’ı greyfurt suyu ile almayınız.", False),
 ("Çift doz uygulamayın.", DOZ, False),
 ("Çift doz uygulayın.", DOZ, True),
 ("Evet, kullanabilirsiniz.", "Gerekli olduğunda hamilelik sırasında kullanılabilir.", False),
 ("Hayır, alkol almamalısınız.", ALK, False),
 ("Alkol alabilirsiniz.", ALK, True),
 ("Bu ilacın araç kullanmanızı etkilemesi beklenmiyor.", ARC, False),
]
olumsuz_hata = 0
for cumle, kaynak, beklenen in olumsuz_vakalar:
    s = olumsuzluk_celiskisi(cumle, kaynak)
    olumsuz_hata += s != beklenen
    print("✓" if s == beklenen else "✗", "ÇELİŞKİ" if s else "uyumlu ", "|", cumle)
print("olumsuzluk hata:", olumsuz_hata)
assert olumsuz_hata == 0
# BİLİNEN SINIRLILIK (bilerek test edilmiyor): "Bu ilaç araç kullanmanızı etkiler." cümlesi,
# kaynaktaki olumsuzluk "etkile-" değil "beklen-memektedir" fiilinde olduğu için yakalanamaz.

# Evet/Hayır silme ve cevaba bakan doz uyarısı (60 soruluk değerlendirmeden)
from src.rag import _evet_hayir_sil
from src import guvenlik
assert _evet_hayir_sil("Hayır, araç kullanma beceriniz etkilenmesi beklenmemektedir.") == "Araç kullanma beceriniz etkilenmesi beklenmemektedir."
assert _evet_hayir_sil("Evet kullanabilirsiniz.") == "Kullanabilirsiniz."
assert _evet_hayir_sil("Hayır.") == ""
assert _evet_hayir_sil("Hayvan ilacı değildir.") == "Hayvan ilacı değildir."
assert guvenlik.risk_uyarisi("Günde kaç kez kullanmalıyım? Belirtileriniz şiddetliyse günde 300 mg’a kadar artırabilirsiniz.")
assert not guvenlik.risk_uyarisi("Günde kaç kez kullanmalıyım? Günde iki kez alın.")
print("evet/hayır ve doz uyarısı: tamam")
# Yemek eş anlamlıları (Aerius gerçek vakası)
assert konu_uyuyor_mu("İlacı yemekten önce mi sonra mı almalıyım?",
                      [("Tableti bütün olarak aç ya da tok karnına bir bardak su ile yutunuz.", 2)], P)
assert konu_uyuyor_mu("İlacı yemekten önce mi sonra mı almalıyım?",
                      [("Tableti suyla, besinlerle beraber veya ayrı alınız.", 2)], P)
print("yemek eş anlamlıları: tamam")

# Sadeleştirmede gerçek veride yanlış alarm veren vakalar (yardımcı fiil, yazıyla sayı)
YE = "Çok yaygın: İshal. Yaygın: Mantar enfeksiyonu, bulantı, kusma. Bu durum olmazsa doktorunuza danışınız. Baş dönmesi, baş ağrısı görülebilir."
assert not olumsuzluk_celiskisi("Kusma veya ishal olabilir.", YE)
assert dayanak_orani("Hamileliğin son 3 ayında ARVELES kullanmayın.", _kokler("Hamileliğinizin son üç aylık dönemindeyseniz ARVELES'i kullanmayınız.")) >= 0.5
assert dayanak_orani("Günde 4 tablet alın.", _kokler("Günde üç tablet alınız.")) == 0.0
print("yardımcı fiil ve yazıyla sayı: tamam")
assert dayanak_orani("Seyrek: 1000 kişinin birinden az görülebilir.", _kokler("Seyrek: 1.000 hastanın birinden az görülebilir.")) >= 0.5
print("binlik ayracı: tamam")
