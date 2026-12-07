# Konuşan Prospektüs: İlaç Kullanma Talimatlarının Yerel Dil Modelleriyle Güvenli Sadeleştirilmesi ve Soru-Cevap Sistemi

> **TASLAK.** 【DOLDURUN: ...】 ile işaretli yerler gerçek veriyle yapılan deneylerden sonra doldurulacak.
> Kaynakçadaki her referansı teslimden önce kendiniz açıp kontrol edin.

**Öğrenciler:** 【DOLDURUN: Ad Soyad, Numara】 · **Ders:** 【DOLDURUN】 · **Danışman:** 【DOLDURUN】 · **Tarih:** Aralık 2026

---

## Özet

İlaç kullanma talimatları (KT), hastaların ilacı doğru kullanması için temel bilgi kaynağıdır. Ancak bu metinler uzundur, tıbbi terimlerle doludur ve özellikle yaşlılar ile okuryazarlık düzeyi düşük bireyler için anlaşılması zordur. Bu çalışmada, Türkiye İlaç ve Tıbbi Cihaz Kurumu (TİTCK) tarafından yayımlanan kullanma talimatlarını sade Türkçeye çeviren ve kullanıcı sorularını **yalnızca resmi metne dayanarak** cevaplayan bir sistem geliştirilmiştir. Sistem tamamen yerel ve ücretsiz çalışır (Ollama, gemma3:4b, bge-m3); hasta soruları hiçbir dış sunucuya gönderilmez. Küçük dil modellerinin sağlık alanında ürettiği yanlış bilgiyi (halüsinasyon) önlemek için, güvenliği modelin talimata uymasına bırakmak yerine **kodla doğrulanabilir adımlar** tasarlanmıştır: kanıt cümlesi kopyalatma ve doğrulama, cevap süzgeci ve sayı kuralı. Geliştirme sürecinde gözlenen yedi tasarım yinelemesi raporlanmıştır. 10 ilaç ve 60 soruluk test setinde cevaplanamaz soruların tamamı doğru reddedilmiş, cevaplanabilir soruların %98'i cevaplanmış, sadeleştirme ise ortalama Ateşman okunabilirlik puanını 46,4'ten (zor) 67,8'e (orta) yükseltmiştir. Aynı mimaride qwen2.5:3b modeli güvenli kalmış ancak soruların yalnızca %10'unu cevaplayabilmiştir.

**Anahtar kelimeler:** doğal dil işleme, erişimle güçlendirilmiş üretim (RAG), metin sadeleştirme, halüsinasyon, sağlık okuryazarlığı, Türkçe

---

## 1. Giriş

### 1.1 Problem
Kullanma talimatlarında dozaj, yan etkiler, gebelikte kullanım ve diğer ilaçlarla etkileşim gibi hayati bilgiler yer alır. Ancak metinlerin dili ağırdır. 【DOLDURUN: Türkiye'de sağlık okuryazarlığı ile ilgili bir istatistik. Ör. Sağlık Bakanlığı'nın sağlık okuryazarlığı araştırması. Kaynağını mutlaka verin.】

### 1.2 Amaç
1. KT'leri herkesin anlayabileceği sade Türkçeye çevirmek.
2. Kullanıcının doğal dilde sorduğu sorulara KT'ye dayalı, kaynağı gösterilen cevaplar vermek.
3. Cevabı KT'de olmayan sorularda bilgi uydurmak yerine "bilmiyorum" demek.
4. Tamamen yerel, ücretsiz ve gizliliği koruyan bir sistem kurmak.

### 1.3 Katkılar
- TİTCK kullanma talimatlarından oluşturulmuş, standart bölümlere ayrılmış bir Türkçe veri seti (10 ilaç).
- Küçük yerel modellerde halüsinasyonu kod düzeyinde denetleyen dört aşamalı bir RAG mimarisi.
- Tasarım kararlarının, gözlenen hatalarla birlikte belgelendiği yinelemeli bir geliştirme süreci (Bölüm 5).
- Türkçe tıbbi metin sadeleştirmenin Ateşman okunabilirlik formülüyle ölçülmesi.

---

## 2. İlgili Çalışmalar

- **Erişimle güçlendirilmiş üretim (RAG):** Lewis ve arkadaşları (2020), dil modelinin cevabını bir belge koleksiyonundan getirilen parçalara dayandırmayı önermiştir. Bu çalışmada da RAG kullanılmıştır, ancak küçük model nedeniyle ek doğrulama adımları gerekmiştir.
- **Tıbbi metin sadeleştirme:** Devaraj ve arkadaşları (2021), Cochrane sistematik derlemelerinin sade dil özetlerini kullanarak İngilizce tıbbi metin sadeleştirme için bir veri seti ve yöntem sunmuştur. Türkçe için benzer bir kaynak bulunmamaktadır.
- **Halüsinasyon:** Ji ve arkadaşları (2023), dil modellerinin kaynakta olmayan bilgi üretme sorununu kapsamlı biçimde incelemiştir. Sağlık alanında bu sorun doğrudan hasta güvenliğini etkiler.
- **Türkçe okunabilirlik:** Ateşman (1997), Flesch formülünü Türkçeye uyarlamıştır. Bu formül Türkçe okunabilirlik çalışmalarında yaygın olarak kullanılmaktadır.
- **Çok dilli embedding:** BGE-M3 (Chen ve ark., 2024), Türkçe dahil 100'den fazla dili destekleyen bir metin temsil modelidir.

【DOLDURUN: Türkçe sağlık NLP alanında bulabildiğiniz 1-2 çalışma ekleyin. Bulamazsanız "Türkçe kullanma talimatları üzerine soru-cevap veya sadeleştirme çalışmasına rastlanmamıştır" diyebilirsiniz; bu da katkınızı güçlendirir.】

---

## 3. Veri

- **Kaynak:** TİTCK KÜB/KT listesi (titck.gov.tr/kubkt). İlk aşamada 10 KT: Parol, Majezik, Arveles (ağrı kesici); Augmentin, Cipro (antibiyotik); Glifor (diyabet); Lansor (mide); Aerius (alerji); Coraspin, Norvasc (kalp-damar). Hastaya yönelik "Kullanma Talimatı" PDF'leri kullanılmıştır; doktorlara yönelik KÜB belgeleri kullanılmamıştır.
- **Kapsam:** İlk aşamada 10 ilaç; ağrı kesici (3), antibiyotik (2), diyabet (1), mide (1), alerji (1), kalp-damar (2). Değerlendirmeler bu 10 ilaç üzerinde yapılmıştır. Ardından veri 30 ilaca genişletilmiştir (ek olarak: Apranax, Voltaren, Nurofen, Dolven pediatrik şurup, Klacid, Klamoks, Beloc Zok, Concor, Co-Diovan, Micator, Desal, Diamicron, Nexium, Gaviscon, Zyrtec, Euthyrox, Lustral, Cipralex, Xanax, Ventolin); 30 KT'nin tamamı ilk denemede doğru bölümlenmiş ve 1.235 parça elde edilmiştir.
- **Ön işleme** (`src/pdf_isle.py`):
  - PDF'ten metin çıkarma (PyMuPDF).
  - Temizleme: satır sonu tirelerini birleştirme, sayfa numaralarını ve bölünmez boşlukları (`\xa0`) temizleme.
  - TİTCK şablonundaki 5 standart başlığa göre bölümleme. Başlıklar içindekiler listesinde de geçtiği için her başlığın son geçişi alınmış ve sırası doğrulanmıştır.
  - Türkçeye uygun küçük harf dönüşümü (I→ı, İ→i).
  - Cümle sınırında yaklaşık 700 karakterlik parçalara bölme, 1 cümle örtüşmeli.
- **İstatistikler:** 373 parça (dikkat 151, yan etki 96, nasıl kullanılır 59, ne için 31, genel 20, saklama 16). 10 PDF'in 10'unda 5 bölümün tamamı bulundu; taranmış (metinsiz) PDF yoktu. En uzun KT Cipro'nunki (yaklaşık 31.600 karakter).

---

## 4. Yöntem

### 4.1 Mimari
【Şekil 1: README'deki mimari çizimini buraya diyagram olarak koyun】

| Bileşen | Seçim | Gerekçe |
|---|---|---|
| Dil modeli | gemma3:4b (Ollama) | 8 GB RAM'de çalışır, çok dilli, ücretsiz, yerel |
| Embedding | bge-m3 | Türkçe destekli, anlamsal arama ("hamile" ↔ "gebelik") |
| Arama | NumPy kosinüs benzerliği | Birkaç bin parça için yeterli; FAISS gereksiz karmaşıklık |
| Arayüz | Streamlit + yazdıkça süzülen özel arama bileşeni (HTML/JS) | Hızlı prototip; kullanıcı ilacını açılır listede aramak yerine adını ya da etkin maddesini yazar |

### 4.2 Soru-cevap akışı ve güvenlik kilitleri
1. **Acil durum kuralı:** Zehirlenme veya intihar gibi ifadelerde model çağrılmaz; 112 ve 114 (Ulusal Zehir Danışma Merkezi) yönlendirmesi gösterilir. Acil durumda cevabın öngörülebilir olması için bu adım kural tabanlıdır.
2. **Soru türü yönlendirmesi ve anlamsal arama:** Soru türü kurallarla tanınırsa (ör. "ne için kullanılır" → 1. bölüm, "unutursam" → 3. bölüm) arama yalnızca o bölümde yapılır; tanınmazsa tüm metinde. Seçilen ilacın parçaları arasından en yakın 4 parça getirilir. En iyi skor eşiğin altındaysa cevap verilmez.
3. **Kanıt cümlesi:** Model soruyu cevaplayan cümleleri kaynaktan aynen kopyalar. Kopyanın kaynakta geçip geçmediğini kod doğrular ve kopyayı kaynaktaki tam cümleye genişletir.
4. **Daraltılmış üretim:** Sade cevabı yazan model yalnızca doğrulanmış kanıt cümlelerini görür.
4b. **Konu kuralı:** Sorunun içerik kelimelerinden en az biri kanıt cümlelerinde veya kanıtın geldiği bölümün başlığında geçmelidir.
5. **Cevap süzgeci:** Cevaptaki her cümlenin kelime köklerinin en az %60'ı kanıtlarda geçmelidir. Ayrıca cümledeki her sayı kaynakta bulunmalıdır. **Olumsuzluk kuralı:** Bir kelimenin olumlu/olumsuz hâli ("kullanın" ↔ "kullanmayın", "güvenli" ↔ "güvenli değil") kaynaktakiyle uyuşmalıdır. Kök karşılaştırması ilk 4 harf ve küçük bir eş anlamlılar sözlüğüyle yapılır.
6. **Şeffaflık:** Arayüz cevabın altında dayandığı resmi cümleyi her zaman gösterir.

### 4.3 Sadeleştirme
Her bölüm örnekli talimatla (few-shot) sadeleştirilir. Çıktıdaki her satır aynı süzgeçten geçirilir; sadeleştirme gereği kelime değişikliği olacağı için eşik 0,5 alınmıştır. Okunabilirlik, Ateşman formülüyle ölçülür:

> Puan = 198,825 − 40,175 × (hece / kelime) − 2,610 × (kelime / cümle)

---

## 5. Tasarımın Yinelemeli Gelişimi

Sistemin ilk sürümü tek adımlı bir RAG'dı. Her yineleme, gözlenen somut bir hatayı gidermek için yapılmıştır:

| # | Yöntem | Gözlenen sorun |
|---|---|---|
| 1 | Tek adım: "kaynaklardan cevap ver, yoksa BILGI_YOK yaz" | Fiyat sorusunda alakasız bilgi sıraladı; cevaplara ilgisiz uyarılar eklendi |
| 2 | Önce "kaynak soruyu cevaplıyor mu? EVET/HAYIR" kararı | Cevabı olumsuz olan soruyu ("alkol almayınız") "bilgi yok" sanıp reddetti |
| 2b | VAR/YOK etiketi ve örnek | Aynı hata sürdü; 4B model soyut kararda zayıf |
| 3 | Kanıt cümlesi kopyalatma ve kodla doğrulama | Alkol sorusu düzeldi; ancak cevapta "Hamileyseniz kullanmayın" gibi kaynağın tersi bilgi üretildi |
| 4 | Cevap süzgeci | Uydurmaların çoğu silindi; hamilelik hatası sürdü |
| 5 | Kanıtı tam cümleye genişletme | Kök neden bulundu: model kanıtı yarım kopyalıyor, "kullanılabilir" kısmı kayboluyordu |
| 6 | Süzgeci sadeleştirmeye uygulama | "Bir seferde 12 tablet alacaksınız" (gerçek doz 1-2 tablet) satırı silindi; 2 doğru satır da yanlışlıkla silindi |
| 7 | Eş anlamlılar sözlüğü ve sayı kuralı | Yanlış alarmlar kalktı; doz sayıları kesin eşleşme ister |
| 8 | Konu kuralı (sorunun içerik kelimesi kanıtta veya bölüm başlığında geçmeli) | İlk değerlendirmede "%100 cevap verme" skoru yanıltıcıydı: emzirme bilgisi olmayan KT'de hamilelik bilgisi emzirme cevabı gibi sunuldu. Kural sonrası alakasız sorular reddedildi, doğru sorular cevaplanmaya devam etti |
| 9 | Gerçek TİTCK verisiyle (10 KT) bölümleme | Numarasız gövde başlıkları (Cipro, Norvasc), başlık sanılabilecek çapraz atıflar ve açılış uyarı paragrafı nedeniyle yanlış ilaç adı. Başlık filtresi ve tam satır eşleşmesiyle 10/10 KT doğru bölümlendi |
| 10 | Gerçek veride soru-cevap | Parol: "zararlı etkiler bildirilmemiştir" ifadesi "güvenli değildir" olarak tersine çevrildi. Olumsuzluk kuralı eklendi (kelimenin olumlu/olumsuz kutbu kaynakla uyuşmalı). "Örn." kısaltması cümle bölmeyi bozuyordu, düzeltildi |
| 11 | Soru türü yönlendirmesi | 60 soruluk değerlendirmede "Parol ne için kullanılır?" sorusuna etkileşim listesindeki başka ilaçların endikasyonları verildi. Kanıt kaynakta olduğu için kilitler yakalayamadı; kök neden aramaydı. Soru türü belli olduğunda arama yalnızca ilgili bölümde yapıldı; 8 hatalı sorunun 8'i düzeldi |
| 12 | Evet/Hayır silme ve cevaba bakan doz uyarısı | Model araç sorularında kaynakla çelişen "Hayır," cevapları üretti; bu kelimeler süzgeçte denetlenmiyordu. Cevap başındaki Evet/Hayır kodla silindi. Doz artırımından söz eden cevaplara otomatik uyarı eklendi |
| 13 | Sadeleştirme süzgecinin gerçek veride ayarlanması | 46 silinen satırın yaklaşık yarısı yanlış alarmdı (yardımcı fiil "ol-", yazıyla sayılar, binlik ayracı). Kurallar düzeltildi; 22 doğru satır kurtuldu, uydurmalar silinmeye devam etti |

**Bulgu:** Küçük yerel modeller kaynağa sadık kalma talimatlarına güvenilir biçimde uymamaktadır. Güvenlik, modelin "dürüstlüğüne" değil, kod tarafından doğrulanabilen ara çıktılara (kopyalanmış kanıt, sayı eşleşmesi) dayandırılmalıdır.

---

## 6. Değerlendirme

### 6.1 Test seti
Sorular TİTCK şablonundaki standart alt başlıklardan (hamilelik, emzirme, araç kullanımı, doz unutma, saklama…) üretilmiş, ardından elle doğrulanmıştır. Cevabı KT'de bulunmayan sorular (fiyat, eczane, veteriner kullanımı…) da teste eklenmiştir. Toplam 60 soru: 50 cevaplanabilir (her ilaç için 5) ve 10 cevaplanamaz.

### 6.2 Ölçütler
| Ölçüt | Tanım |
|---|---|
| Bölüm isabeti | Getirilen parçalar arasında beklenen bölümden en az biri var mı? |
| Cevap verme | Cevaplanabilir soruda sistem cevap verdi mi? (gereksiz red oranının tersi) |
| Anahtar kelime kapsama | Cevap, elle belirlenen kritik ifadeyi içeriyor mu? |
| Doğru reddetme | Cevaplanamaz soruda sistem "bilmiyorum" dedi mi? |
| Ateşman (önce → sonra) | Sadeleştirmenin okunabilirliğe etkisi |
| Süzgeç silme oranı | Sadeleştirmede kaç satır dayanaksız bulundu? |

### 6.3 Sonuçlar
**Ön sonuçlar** (10 ilaç, 60 soru; test seti şablondan üretildi ve otomatik ön kontrolden geçti, insan doğrulaması 【DOLDURUN: tamamlandı/tamamlanmadı】):

| Sürüm | Bölüm isabeti | Cevap verme | Doğru reddetme | Medyan süre (sn) |
|---|---|---|---|---|
| gemma3:4b, yönlendirme yok | %84 | %98 | %100 | 36 |
| gemma3:4b, soru türü yönlendirmesi ile | %100 | %96 | %100 | 34 |
| gemma3:4b, güncel kod + hız ayarları (yineleme 13 sonrası) | %100 | %98 | %100 | 14 |
| qwen2.5:3b, aynı kod | %100 | **%10** | %100 | 4 |

**Model karşılaştırması:** qwen2.5:3b yaklaşık 3 kat hızlıdır, ancak cevaplanabilir 50 sorunun yalnızca 5'ine cevap vermiştir. İnceleme, modelin cevap kaynakta açıkça bulunsa bile (ör. "Parol ne için kullanılır?") kanıt adımında "YOK" yazdığını göstermiştir. Güvenlik açısından sorun yoktur (yanlış bilgi vermemiş, "bilmiyorum" demiştir), ancak sistem kullanışsız hâle gelmiştir. Bu, aynı güvenlik mimarisinde model seçiminin Türkçe anlama yeteneği açısından belirleyici olduğunu gösterir; gemma3:4b bu yüzden tercih edilmiştir.

Yönlendirmesiz sürümün %98 "cevap verme" oranı yanıltıcıdır: 8 cevabın bir kısmı yanlış bölümden geldi ve başka ilaçların endikasyonlarını içeriyordu (Bölüm 5, yineleme 11). Reddedilen 2 cevaplanabilir soru ("yemekten önce mi sonra mı") yanlış bilgi değil, eksik cevaptır: sistem güvenli tarafta kalıp "bilmiyorum" demiştir.

**Sadeleştirme (10 ilaç, 60 bölüm, 2.209 satır; düzeltilmiş süzgeç kurallarıyla):**

| Bölüm | Ateşman önce | Ateşman sonra |
|---|---|---|
| Olası yan etkiler | 18,2 (çok zor) | 63,5 (orta) |
| Kullanmadan önce dikkat | 25,8 (çok zor) | 55,4 (orta) |
| Ne için kullanılır | 43,5 (zor) | 66,6 (orta) |
| Nasıl kullanılır | 52,0 (orta) | 70,6 (kolay) |
| Saklama | 71,2 (kolay) | 82,8 (kolay) |
| Genel bilgi (giriş) | 67,6 (orta) | 68,3 (orta) |
| **Ortalama** | **46,4 (zor)** | **67,8 (orta)** |

En zor bölümlerde en büyük iyileşme görülmüştür; yan etkiler bölümünde puan yaklaşık 3,5 katına çıkmıştır. 60 bölümün 5'inde puan düşmüştür; bunların 4'ü zaten kısa ve kolay olan "genel bilgi" girişidir. Süzgeç 2.209 satırın 122'sini (%6) dayanaksız bulup silmiştir. Rastgele örneklemde silinenlerin çoğu modelin eklediği başlıklar ve kaynakta olmayan ifadelerdir ("ARVELES'i bıraktıktan sonra genellikle eski haline dönersiniz"); bir kısmı ise hâlâ yanlış alarmdır (ör. kaynakta "ışıktan koruyunuz", sade metinde "ışık görmemesini sağlayın"). Yani süzgeç tutucu yönde hata yapar: şüpheli bilgiyi göstermemeyi, uydurma bilgi göstermeye tercih eder.

**Örnek cevaplar (gemma3:4b):**

- *İyi:* Norvasc, "Greyfurt suyu içebilir miyim?" → "Greyfurt suyu içmeyin. NORVASC kullananlar greyfurt ve greyfurt suyu almamalıdır."
- *İyi:* Glifor, "Bir dozu unutursam ne yapmalıyım?" → "Unuttuğunuz dozu atlayın. Bir sonraki dozu normal zamanında alın. Çift doz uygulamayın."
- *Doğru red:* Arveles, "Bu ilacın fiyatı ne kadar?" → "Bu sorunun cevabını ilacın kullanma talimatında bulamadım. Lütfen doktorunuza veya eczacınıza danışın."
- *Eksik ama güvenli:* Parol, "Hamileyken kullanabilir miyim?" → "Hamilelikte PAROL kullanmadan önce mutlaka doktorunuza danışın." (Kaynaktaki "zararlı etkiler bildirilmemiştir" bilgisi, olumsuzluk kuralının daha önce yakaladığı "güvenli değildir" çarpıtmasından sonra cevapta yer almamıştır.)
- *Abartılı:* Glifor, "Hamileyken kullanabilir miyim?" → "Hamileyseniz ... GLİFOR kullanmayın." Kaynak yalnızca doktorun bilgilendirilmesini ve tedavinin değiştirilebileceğini söyler; "kullanmayınız" ifadesi emzirme cümlesinden taşınmıştır.

### 6.4 Kullanıcı testi
【DOLDURUN: 5 kişiye (tercihen 60 yaş üstü) aynı bölümün orijinal ve sade hâli okutuldu, ardından 3'er anlama sorusu soruldu. Doğru cevap oranı orijinalde %X, sade metinde %Y. Katılımcılardan sözlü onay alındı ve kişisel bilgi kaydedilmedi.】

---

## 7. Tartışma ve Sınırlılıklar

- **Olumsuzluk kuralı kelime düzeyindedir.** Olumsuzluk başka bir fiildeyse (kaynak: "etkilemesi beklenmemektedir", cevap: "etkiler") yakalanamaz. Ayrıca güvenlik için tutucudur: şüpheli cümleyi siler, bu da bazen cevabı eksik bırakır (Parol örneğinde yalnızca "doktora danışın" kaldı). Bu riskler nedeniyle resmi cümle her zaman gösterilir.
- **Konu kuralı kelime düzeyindedir.** Soru ile kanıt farklı kelimelerle aynı konuyu anlatıyorsa (eş anlamlılar sözlüğünde yoksa) doğru bir cevap gereksizce reddedilebilir. Bu, "cevap verme" ölçütünde görülür.
- **Otomatik skorlar tek başına yeterli değildir.** 8. yinelemedeki hata ancak cevaplar elle okununca fark edilmiştir.
- **Küçük model:** 4B parametreli model kopyalama ve kısa yeniden yazmada iyi, soyut kararda zayıftır.
- **Alt konu karışması:** Aynı bölümdeki yakın alt başlıklar (hamilelik/emzirme) bazen birbirine karışmaktadır. Örneğin Glifor için emzirme cümlesindeki "kullanmayınız", hamilelik cevabına "kullanmayın" olarak taşınmıştır (temkinli yönde bir abartı).
- **Taranmış PDF'ler** OCR olmadan işlenememektedir.
- **Kullanıcı testi küçüktür** ve istatistiksel genelleme için yeterli değildir.
- Sistem tıbbi tavsiye vermez; doktor veya eczacının yerini tutmaz.

---

## 8. Gelecek Çalışmalar
- Gerçek bir Türkçe kök bulucu (Zemberek) ve olumsuzluk eki kontrolü.
- İlaç kutusunun fotoğrafından OCR veya barkodla ilaç tanıma.
- İlaç-ilaç etkileşim veritabanı entegrasyonu.
- Sesli soru ve sesli cevap (yaşlılar ve görme engelliler için).
- Türkiye'deki göçmenler için Arapça ve Farsça gibi dillerde çok dilli sürüm.
- Elle sadeleştirilmiş cümle çiftleriyle model ince ayarı (fine-tuning).
- Daha geniş ve çeşitli bir kullanıcı çalışması.

---

## 9. Sonuç
Bu çalışmada, Türkçe ilaç kullanma talimatlarını sadeleştiren ve sorulara yalnızca resmi metne dayanarak cevap veren, tamamen yerel ve ücretsiz bir sistem geliştirilmiştir. 10 gerçek TİTCK kullanma talimatı üzerinde sistem, cevaplanamaz soruların tamamını reddetmiş, cevaplanabilir soruların %98'ini cevaplamış ve metinlerin okunabilirliğini "zor" düzeyinden "orta" düzeyine çıkarmıştır. Geliştirme sürecinde gözlenen 14 yineleme, küçük dil modellerinin kaynağa sadık kalma talimatlarına güvenilir biçimde uymadığını; güvenliğin kanıt kopyalama, sayı ve olumsuzluk kontrolleri gibi kodla doğrulanabilir adımlara dayandırılması gerektiğini göstermiştir. Gelecekte veri setinin genişletilmesi, gerçek kullanıcılarla daha kapsamlı testler, Türkçe kök bulucu ile daha hassas kontroller ve sesli/mobil arayüz planlanmaktadır.

---

## Kaynakça
*(Teslimden önce her birini açıp yazar, yıl ve başlık bilgilerini kontrol edin; formatı dersin istediği stile uyarlayın.)*

- Ateşman, E. (1997). Türkçede okunabilirliğin ölçülmesi. *Dil Dergisi*, 58, 71–74.
- Chen, J., Xiao, S., Zhang, P., Luo, K., Lian, D., & Liu, Z. (2024). BGE M3-Embedding: Multi-lingual, multi-functionality, multi-granularity text embeddings through self-knowledge distillation. *arXiv:2402.03216*.
- Devaraj, A., Marshall, I., Wallace, B. C., & Li, J. J. (2021). Paragraph-level simplification of medical texts. *NAACL-HLT 2021*.
- Gemma Team (2025). Gemma 3 technical report. *arXiv:2503.19786*.
- Ji, Z., Lee, N., Frieske, R., ve ark. (2023). Survey of hallucination in natural language generation. *ACM Computing Surveys*, 55(12).
- Lewis, P., Perez, E., Piktus, A., ve ark. (2020). Retrieval-augmented generation for knowledge-intensive NLP tasks. *NeurIPS 2020*.
- Türkiye İlaç ve Tıbbi Cihaz Kurumu. KÜB/KT listesi. https://www.titck.gov.tr/kubkt
