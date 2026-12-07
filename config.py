"""
Tüm ayarlar tek yerde.

NEDEN: Model adı, eşik değeri gibi şeyleri kodun içine gömersek her
denemede 5 dosyayı değiştirmek gerekir. Burada toplayınca deney yapmak
(ör. "3B model mi 4B model mi daha iyi?") tek satır değişikliğe iner.
"""
from pathlib import Path

# --- Klasörler -------------------------------------------------------------
KOK = Path(__file__).resolve().parent
HAM_PDF_KLASORU = KOK / "data" / "raw"          # TİTCK'ten indirdiğiniz KT PDF'leri
ISLENMIS_KLASOR = KOK / "data" / "processed"    # Üretilen JSON / vektör dosyaları
BOLUMLER_DOSYASI = ISLENMIS_KLASOR / "bolumler.json"   # PDF -> bölümler
PARCALAR_DOSYASI = ISLENMIS_KLASOR / "parcalar.json"   # bölümler -> küçük parçalar
VEKTOR_DOSYASI = ISLENMIS_KLASOR / "vektorler.npy"      # parçaların embedding'leri
SADE_DOSYASI = ISLENMIS_KLASOR / "sade.json"            # sadeleştirilmiş bölümler

# --- Ollama (yerel, ücretsiz model sunucusu) -------------------------------
OLLAMA_URL = "http://localhost:11434"

# 8 GB RAM'li M1 için seçim:
#   gemma3:4b  ~3.3 GB, çok dilli, Türkçesi bu boyutta iyi.
#   qwen2.5:3b ~1.9 GB, daha hızlı ama Türkçesi biraz zayıf. Yavaşsa buna geçin.
LLM_MODEL = "gemma3:4b"

# bge-m3: çok dilli (Türkçe dahil) embedding modeli, ~1.2 GB.
EMBED_MODEL = "bge-m3"

# Düşük sıcaklık = daha az "yaratıcılık" = daha az uydurma. Sağlıkta istediğimiz bu.
SICAKLIK = 0.1

# --- Parçalama ve arama ----------------------------------------------------
PARCA_KARAKTER = 700     # Bir parçanın yaklaşık uzunluğu
EN_IYI_K = 4             # Soruya en yakın kaç parça LLM'e gönderilsin
BENZERLIK_ESIGI = 0.45   # En iyi parça bundan düşükse "bilmiyorum" de
