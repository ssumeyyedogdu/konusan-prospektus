# 💊 Konuşan Prospektüs

İlaç kullanma talimatlarını (KT) herkesin anlayacağı dile çeviren ve sorulara
**sadece resmi metne dayanarak** cevap veren, tamamen **ücretsiz ve yerel**
çalışan bir NLP sistemi.

---

## 1. Problem ve çözüm

**Problem:** Prospektüsler uzun, tıbbi terimlerle dolu ve küçük puntolu.
Yaşlılar, okuma alışkanlığı az olanlar ve Türkçeyi yeni öğrenenler bunları
anlamakta zorlanıyor. Bu da yanlış ilaç kullanımına yol açabiliyor.

**Çözüm:** Kullanıcı ilacını seçer ve sorusunu yazar. Sistem resmi kullanma
talimatında ilgili yeri bulur, sade dille cevap verir ve **cevabın dayandığı
cümleyi gösterir.** Ayrıca her bölümün sadeleştirilmiş hâlini Ateşman
okunabilirlik puanıyla birlikte sunar.

## 2. Mimari

```
 TİTCK KT PDF'leri
        │  src/pdf_isle.py   (metin çıkarma, temizleme, 5 standart bölüm, parçalama)
        ▼
 parcalar.json ──► src/indeks.py (bge-m3 ile embedding) ──► vektorler.npy
                                                              │
 Kullanıcı sorusu ─► src/guvenlik.py (acil durum?) ─► src/indeks.ara (en yakın 4 parça)
                                                              │
                         src/rag.py: eşik kontrolü ─► LLM (gemma3:4b) ─► kaynak kontrolü
                                                              │
                                     app.py (Streamlit): cevap + kaynak cümleler
```

| Dosya | Ne yapar | Neden böyle |
|---|---|---|
| `config.py` | Tüm ayarlar | Deney yaparken tek satır değişsin |
| `src/pdf_isle.py` | PDF'i metne, metni bölümlere ve parçalara ayırır | KT'ler standart 5 başlıklı; bu yapı kaynak göstermeyi ve ölçmeyi sağlar |
| `src/ollama_istemci.py` | Yerel modelle konuşur | Model değişirse sadece bu dosya değişsin |
| `src/indeks.py` | Embedding üretir ve anlamsal arama yapar | Kelime eşleşmesi değil anlam eşleşmesi ("hamile" ↔ "gebelik") |
| `src/guvenlik.py` | Acil durum ve riskli soru kuralları | Kritik yolda öngörülebilir kurallar |
| `src/rag.py` | Arama + kanıt cümlesi + LLM + 4 halüsinasyon kilidi | Model bilgi kaynağı değil, okuma aracı olsun |
| `tests/` | Modelsiz mantık ve süzgeç testleri | Bir değişiklik eski bir hatayı geri getirirse hemen görülsün |
| `src/sadelestir.py` | Bölümleri sadeleştirir ve puanlar | Örnekli talimat (few-shot), fine-tune gerektirmez |
| `src/okunabilirlik.py` | Ateşman formülü | Türkçe için standart okunabilirlik ölçütü |
| `degerlendirme/` | Test soruları ve ölçüm scripti | Raporun "Sonuçlar" bölümü buradan çıkar |
| `app.py` | Web arayüzü | Demo |

### Neden bu teknolojiler?
- **Ollama + gemma3:4b:** Ücretsizdir, internet gerektirmez ve **hasta soruları
  dışarı gönderilmez** (gizlilik avantajı, rapora yazın). 8 GB RAM'li bir M1'de
  çalışabilecek en iyi çok dilli modellerden biri. Yavaş kalırsa `config.py`
  içinde `qwen2.5:3b` modeline geçebilirsiniz.
- **bge-m3:** Türkçeyi destekleyen, çok dilli, açık kaynak bir embedding modeli.
  Ollama üzerinden çalışır, ek kurulum (PyTorch vb.) gerekmez.
- **NumPy (FAISS yerine):** Birkaç bin parça için tek bir matris çarpımı yeterli.
- **PyMuPDF:** Hızlı ve doğru PDF metin çıkarımı yapar, tek komutla kurulur.

### Halüsinasyona karşı 4 kilit (`src/rag.py`)
1. **Benzerlik eşiği:** En iyi parçanın benzerliği `0.45`'ten düşükse model hiç çağrılmaz.
2. **Kanıt doğrulama:** Model önce soruyu cevaplayan cümleyi kaynaktan **aynen kopyalar**. Kopyalanan cümlenin kaynakta geçip geçmediğini **kod** kontrol eder. Geçmiyorsa sistem cevap vermez. Geçiyorsa kopya, kaynaktaki tam cümleye genişletilir.
3. **Daraltılmış girdi:** Sade cevabı yazan model sadece doğrulanmış kanıt cümlelerini görür.
4. **Cevap süzgeci:** Sade cevaptaki her cümlenin kelime köklerinin en az %60'ı kanıtlarda geçmeli. Geçmeyen cümleler uydurma sayılıp silinir.

Arayüz ayrıca cevabın altında **resmi cümleyi her zaman gösterir**.

### Geliştirme sırasında yapılan deneyler (rapora koyun)
Bu tasarım ilk denemede böyle değildi. Her adım gözlenen bir hatayı düzeltmek için eklendi:

| Deneme | Yöntem | Gözlenen sorun |
|---|---|---|
| 1 | Tek adım: "kaynaklardan cevap ver, yoksa BILGI_YOK yaz" | Fiyat sorusunda uydurdu, cevaplara ilgisiz uyarılar ekledi |
| 2 | Önce modele "kaynak soruyu cevaplıyor mu? EVET/HAYIR" | Cevabı olumsuz olan soruyu (alkol: "almayınız") "bilgi yok" sanıp reddetti |
| 2b | EVET/HAYIR yerine VAR/YOK + örnek | Aynı hata sürdü: 4B model soyut kararda zayıf |
| 3 | Karar yerine **kanıt cümlesi kopyalatma + kodla doğrulama** | Alkol düzeldi. Ama sade cevap yazılırken "Hamileyseniz kullanmayın" gibi **tam tersi** bilgi uyduruldu |
| 4 | + **cevap süzgeci** | Uydurmaların çoğu silindi. Ama hamilelik hatası sürdü |
| 5 | + **kanıtı tam cümleye genişletme** | Hatanın kökü bulundu: model kanıtı yarım kopyalıyordu, "kullanılabilir" kısmı kayboluyordu. Düzeldi |
| 6 | Süzgeci **sadeleştirmeye** de uygulama | Kaynakta olmayan "Bir seferde 12 tablet alacaksınız" (gerçek doz 1-2 tablet) ve "İlacı doktorunuzun dediği şekilde kullanın" satırları silindi. Ama 2 doğru satır da silindi (yanlış alarm) |
| 7 | + **eş anlamlılar sözlüğü** (nadiren=seyrek, cilt=deri, °C=derece...) + **sayı kuralı** (cümledeki her sayı kaynakta geçmeli) | Yanlış alarmlar kalktı. Dozda yanlış sayı artık kelime oranına bakılmadan silinir |
| 8 | Otomatik test setiyle ilk değerlendirme | Skor %100 "cevap verme" gösterdi ama cevaplar okununca: emzirme bilgisi olmayan prospektüste **hamilelik bilgisi emzirme cevabı gibi verildi**; köpek/bitki çayı/araba sorularına alakasız uyarılar verildi. Çözüm: **konu kuralı** (sorunun içerik kelimesi kanıtta veya bölüm başlığında geçmeli). Sonra 12 cevaplanamazın 12'si reddedildi, 7 cevaplanabilirin 7'si cevaplandı |
| 9 | **Gerçek TİTCK verisi** (10 KT) ile bölümleme | İlk denemede 8/10 bölümlendi. Cipro ve Norvasc'ta gövde başlıklarında numara yoktu. Numara isteğe bağlı yapılınca Cipro'daki onlarca çapraz atıf ("2. Bölüm '...' başlığı altına bakınız") başlık sanılabilirdi; başlık filtresi eklendi. İki KT'de ilaç adı, açılıştaki uyarı paragrafı yüzünden yanlış okundu. Sonuç: 10/10 |
| 10 | Gerçek veride 11 soru | Parol: kaynak "hamilelikte zararlı etkiler **bildirilmemiştir**", sistem "**güvenli değildir**" dedi (anlam tersine döndü, kök süzgeci kaçırdı). Çözüm: **olumsuzluk kuralı** (kelimenin olumlu/olumsuz hâli kaynakla aynı olmalı). Cipro: "Örn." kısaltması cümleyi böldü, cevap yarım kaldı; kısaltma listesi eklendi. Sonra 11/11 soru güvenli cevaplandı |
| 11 | **60 soruluk tam değerlendirme** (gerçek veri) | Bölüm isabeti %84. Cevaplar okununca: "Parol ne için kullanılır?" sorusuna sistem, Parol'ün etkileşim listesindeki **başka ilaçların** endikasyonlarını verdi ("HIV ve kanser tedavisinde kullanılır"). Kanıt kaynakta gerçekten vardı, hiçbir kilit yakalayamadı. Kök neden aramadaydı: dev "dikkat" bölümü küçük "ne için" bölümünü bastırıyordu. Çözüm: **soru türü yönlendirmesi** ("ne için", "unutursam", "yan etki" gibi sorular sadece ilgili bölümde aranır). 8 hatalı sorunun 8'i düzeldi |
| 12 | 48 cevabın elle okunması | Bölüm isabeti %100, cevap verme %96, doğru reddetme %100. Ama cevaplar okununca: araba sorularında modelin "**Hayır**," diye başladığı çelişkili cevaplar (Aerius KT'si "etkilemesi beklenmemektedir" diyor). "Evet/Hayır" kelimeleri süzgeçte hiç denetlenmiyordu. Çözüm: talimattan "Evet/Hayır ile başla" kaldırıldı, cevap başındaki Evet/Hayır kodla siliniyor. Majezik cevabı "300 mg'a kadar artırabilirsiniz" dedi ama doz uyarısı çıkmadı (uyarı sadece soruya bakıyordu); artık cevaba da bakıyor. "Yemek ↔ besin/aç-tok karnına" eş anlamlıları eklendi |
| 13 | **Gerçek veride sadeleştirme** (3 ilaç, 593 satır) | Ateşman 43,5 → 64,1. Süzgeç 46 satır sildi; elle incelenince yarısına yakını yanlış alarmdı: "Kusma veya ishal **ol**abilir" (yardımcı fiil "ol-" kaynakta hep olumsuz geçtiği için çelişki sanıldı), "son **3** ayında" (kaynakta "son **üç** aylık"), "1000" ↔ "1.000". Çözüm: yardımcı fiiller (ol, et, yap, bul) kutup kontrolünden çıkarıldı, yazıyla sayılar ve binlik ayracı normalleştirildi. 46 silinenin 22'si kurtuldu; kalanlar çoğunlukla uydurma ya da modelin eklediği başlıklar. Ayrıca işin ortasında Ollama çöktü; bağlantı kopmalarına karşı otomatik yeniden deneme eklendi |
| 14 | Hız ayarları + **model karşılaştırması** | Token sınırı ve küçük bağlam penceresiyle soru başına süre yaklaşık yarıya indi (medyan 14 sn). qwen2.5:3b 3 kat hızlı ama cevaplanabilir 50 sorunun sadece 5'ine cevap verdi: cevap kaynakta açıkça varken bile kanıt adımında "YOK" yazıyor (Türkçe anlama zayıf). Yanlış bilgi vermedi ama kullanışsız. Sonuç: gemma3:4b'de kalındı |
| 15 | **Veri 30 ilaca çıkarıldı** + **yazarak ilaç arama** | 20 yeni KT (tansiyon, kolesterol yerine beta bloker ve ARB, tiroid, depresyon, kaygı, astım, çocuk şurubu, mide, alerji) indirildi. Önceki yinelemelerdeki bölümleme düzeltmeleri sayesinde 30 KT'nin 30'u ilk denemede doğru bölümlendi (1.235 parça). Kenar çubuğundaki açılır liste kaldırıldı; yerine her tuşta süzülen arama kutusu geldi ("a" → A ile başlayan ilaçlar; "parasetamol" → Parol; Türkçe karakter gerekmez). Streamlit'in metin kutusu sadece Enter'da güncellendiği için küçük bir özel bileşen yazıldı: `bilesenler/ilac_arama/index.html` |

**Çıkarım:** Küçük yerel modellerde güvenliği modelin "dürüstlüğüne" bırakmak yerine
**kodla doğrulanabilir adımlara** bölmek gerekiyor. Rapordaki en güçlü bulgu bu olabilir.

**Ders:** Skorlara körü körüne güvenmeyin; `sonuclar_*.json` içindeki cevapları mutlaka okuyun. 8. denemedeki hata yalnızca cevaplar okununca fark edildi.

---

## 3. Kurulum (bir kez yapılır)

### 3.1 Python (✅ bu bilgisayarda kuruldu)
Bu bilgisayarda Python yok. **python.org/downloads** adresinden macOS için
Python 3.12 (veya daha yeni) yükleyicisini indirip kurun.
(Alternatif: Terminalde `python3` yazınca çıkan "Komut Satırı Geliştirici
Araçları" penceresinden kurmak. Bu yol daha eski bir Python 3.9 kurar, o da çalışır.)

### 3.2 Ollama (✅ kuruldu, iki model de indirildi)
**ollama.com/download** adresinden macOS uygulamasını indirin, Uygulamalar
klasörüne sürükleyip açın. Menü çubuğunda lama simgesi görünmeli. Sonra
Terminalde modelleri indirin (toplam yaklaşık 4,5 GB):

```bash
ollama pull gemma3:4b
```
```bash
ollama pull bge-m3
```

### 3.3 Proje bağımlılıkları (✅ bu bilgisayarda kuruldu; arkadaşınızın bilgisayarı için)
Terminalde proje klasöründe:

```bash
python3 -m venv .venv
```
```bash
source .venv/bin/activate
```
```bash
pip install -r requirements.txt
```

**Neden venv:** Projenin paketleri bilgisayarın geri kalanından ayrı tutulur.
Arkadaşınızın bilgisayarında da aynı sürümlerle çalışır.

---

## 4. Veri: TİTCK kullanma talimatları

1. **titck.gov.tr/kubkt** sayfasını açın.
2. Arama kutusuna ilaç adını yazın (ör. *parol*).
3. Satırdaki **"Kt Dokümanı"** (kullanma talimatı) PDF'ini indirin.
   **KÜB'ü değil, KT'yi alın.** KÜB doktorlar için yazılmış daha teknik bir belge.
4. PDF'i `data/raw/` klasörüne koyun.

**Hedef:** 50-100 yaygın ilaç (ağrı kesici, antibiyotik, tansiyon, şeker, mide
ilaçları). İki kişi 25'er tane indirirseniz yaklaşık 1-2 saat sürer.

**Neden elle:** TİTCK listesi JavaScript ile yükleniyor. Otomatik toplama
(scraping) yapmadan önce sitenin kullanım koşullarını kontrol etmek gerekir.
50-100 PDF için elle indirmek hem hızlı hem de sorunsuz bir yol.

---

## 5. Çalıştırma (sırayla)

Her yeni Terminal penceresinde önce sanal ortamı açın:
```bash
source .venv/bin/activate
```

Kodun mantığını modelsiz kontrol eden testler (birkaç saniye sürer):
```bash
python -m tests.test_mantik && python -m tests.test_suzgec
```

```bash
python -m src.pdf_isle
```
Her ilaç için hangi bölümlerin bulunduğunu yazdırır. **"YOK (tek parça)"** görürseniz
o PDF'in formatı farklıdır. Sistem yine çalışır, sadece bölüm bilgisi olmaz.

```bash
python -m src.indeks
```
Embedding üretir. 100 ilaç için yaklaşık 5-15 dakika sürer.

```bash
python -m src.sadelestir --en-fazla 5
```
Önce 5 ilaçla deneyin. Bir bölüm 20-60 saniye sürer. Beğenirseniz `--en-fazla`
olmadan bütün ilaçlar için çalıştırın. Bir gece açık bırakabilirsiniz, yarıda
kalırsa kaldığı yerden devam eder.

```bash
streamlit run app.py
```
Tarayıcıda demo açılır.

```bash
python -m degerlendirme.sorulari_uret --ilac-sayisi 8
```
Şablondan ~60 soruluk **taslak** üretir (`test_sorulari_taslak.json`). Script her soru için ilgili bölümde anahtar kelimeyi arar; bulursa ilgili cümleyi `_ipucu` alanına yazar, bulamazsa soruyu cevaplanamaz yapar. Doğrulama adımları:
1. Her sorunun `_ipucu` cümlesini okuyun; cevap gerçekten orada mı? Değilse `cevaplanabilir` değerini `false` yapın.
2. `anahtar_kelimeler` alanına cevapta mutlaka geçmesi gereken 1-2 kelimeyi yazın (ör. Augmentin yemek sorusu için `["yemek"]`).
3. Dosyayı `test_sorulari.json` adıyla kaydedin. İki kişiyseniz yarısını biriniz, yarısını diğeriniz kontrol etsin (yaklaşık 30-45 dakika).

```bash
python -m degerlendirme.degerlendir
```
Modelleri karşılaştırmak için (önce `ollama pull qwen2.5:3b`):

```bash
python -m degerlendirme.degerlendir --model qwen2.5:3b
```
Her çalıştırma `degerlendirme/ozet.csv` dosyasına bir satır ekler; rapordaki tablo buradan çıkar.
Test sorularıyla sistemi ölçer.

---

## 6. Değerlendirme (raporun Sonuçlar bölümü)

`degerlendirme/test_sorulari.json` dosyasındaki örnekleri çoğaltıp **50 soru**
hazırlayın: yaklaşık 40 cevaplanabilir, 10 cevaplanamaz (fiyat, eczane, "kanseri
tedavi eder mi" gibi). Script üç ölçüt verir:

| Ölçüt | Neyi gösterir |
|---|---|
| Bölüm isabeti | Arama doğru bölümü buluyor mu? |
| Anahtar kelime kapsama | Cevap kritik bilgiyi içeriyor mu? |
| Doğru reddetme | Cevabı olmayan soruda uydurmadan "bilmiyorum" diyor mu? |

Ek olarak `sadelestir.py` çıktısındaki **ortalama Ateşman önce → sonra** değeri
sadeleştirmenin etkisini gösterir.

**Deney önerileri (rapora ayrı bir bölüm):**
- `gemma3:4b` ile `qwen2.5:3b` modellerini karşılaştırın (doğruluk ve süre).
- `BENZERLIK_ESIGI` değerini 0.35, 0.45 ve 0.55 yapıp doğru reddetme oranının nasıl değiştiğine bakın.
- `PARCA_KARAKTER` değerini 400, 700 ve 1000 yapıp bölüm isabetini karşılaştırın.

---

## 7. Sınırlılıklar ve gelecek çalışmalar
- Taranmış (resim) PDF'ler okunamıyor; OCR eklenebilir.
- Embedding ve LLM küçük modeller; daha büyük modellerle kalite artar.
- İlaç-ilaç etkileşim veritabanı (ör. DrugBank) entegrasyonu eklenebilir.
- İlaç kutusunun fotoğrafından ilacı tanıma (OCR + barkod) eklenebilir.
- Sesli okuma (TTS) ve sesli soru sorma eklenebilir.
- Arapça, Kürtçe ve İngilizce gibi diller için çok dilli sürüm yapılabilir.
- Gerçek kullanıcılarla (yaşlılar) daha geniş bir anlama testi yapılabilir.

> ⚠️ Bu sistem eğitim amaçlı bir prototiptir; tıbbi tavsiye yerine geçmez.
