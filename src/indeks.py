"""
ADIM 2: Parçaları vektöre çevir (embedding) ve kaydet + arama fonksiyonu

Çalıştırma:  python -m src.indeks

EMBEDDING NEDİR, NEDEN KULLANIYORUZ:
Embedding modeli bir metni anlamını temsil eden bir sayı dizisine çevirir.
Anlamca yakın metinlerin vektörleri de birbirine yakın olur. Böylece
"Hamileyken içebilir miyim?" sorusu, içinde "gebelik" kelimesi geçen
parçayı da bulur; kelime eşleşmesi gerekmez. Basit anahtar kelime
aramasından üstün olduğu nokta budur.

NEDEN FAISS DEĞİL DE NUMPY:
100 ilaç ≈ birkaç bin parça eder. Bu boyutta tüm vektörlerle tek bir
matris çarpımı milisaniyeler sürer. FAISS milyonlarca vektör için
tasarlanmıştır; burada ek kurulum ve karmaşıklıktan başka bir şey
getirmez. (Rapora "ölçek büyürse FAISS'e geçilebilir" yazabilirsiniz.)
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from typing import List, Optional, Tuple

import numpy as np

import config
from src import ollama_istemci


def main() -> None:
    parcalar = json.loads(config.PARCALAR_DOSYASI.read_text(encoding="utf-8"))
    print(f"{len(parcalar)} parça vektöre çevriliyor ({config.EMBED_MODEL})...")
    vektorler = ollama_istemci.embed([p["embed_metni"] for p in parcalar])
    np.save(config.VEKTOR_DOSYASI, vektorler)
    print(f"Kaydedildi: {config.VEKTOR_DOSYASI}  boyut={vektorler.shape}")


@lru_cache(maxsize=1)
def yukle() -> Tuple[list, np.ndarray]:
    """Parçaları ve vektörleri bir kez yükleyip bellekte tutar."""
    parcalar = json.loads(config.PARCALAR_DOSYASI.read_text(encoding="utf-8"))
    vektorler = np.load(config.VEKTOR_DOSYASI)
    return parcalar, vektorler


# Soru türü -> cevabın bulunduğu KT bölümü (TİTCK şablonu bunu sabitler).
# Sıra önemli: ilk eşleşen kural kazanır.
SORU_TURU_KURALLARI = [
    ("yan_etki", r"yan etki|bırak\w* .*doktor|hemen doktor|ne zaman doktor"),
    ("saklama", r"sakla|buzdolab|son kullanma"),
    ("nasil", r"unut|kaç kez|kaç tane|günde kaç|nasıl kullan|nasıl al|ne zaman al|yemek|aç karn|tok karn|\bdoz"),
    ("ne_icin", r"ne için|ne işe yarar|hangi hastalık|neye iyi gel|\bnedir\b"),
    ("dikkat", r"hamile|gebe|emzir|araba|araç|alkol|kimler kullan|kimler kullanmamal"),
]


def soru_bolumu(soru: str) -> Optional[str]:
    """Sorunun cevabının hangi KT bölümünde olması gerektiğini tahmin eder (kural tabanlı).

    GERÇEK VERİDE ÖĞRENİLEN: 60 soruluk değerlendirmede "Parol ne için
    kullanılır?" sorusuna sistem, Parol'ün "diğer ilaçlarla etkileşim"
    listesindeki BAŞKA ilaçların endikasyonlarını ("kolestiramin, yüksek
    kolesterol tedavisinde kullanılır") Parol'ünmüş gibi verdi: "HIV ve
    kanser tedavisinde kullanılır". "Dikkat" bölümü çok büyük (373 parçanın
    151'i) ve "...tedavisinde kullanılır" ifadeleriyle dolu olduğu için arama
    küçük "ne için" bölümünü kaçırıyordu. Kanıt kaynakta gerçekten var olduğu
    için hiçbir kilit yakalayamadı. Soru türü belliyse sadece ilgili bölümde
    aramak bu sınıf hataları kökten engeller.
    """
    from src.pdf_isle import tr_kucuk
    s = tr_kucuk(soru)
    for bolum, desen in SORU_TURU_KURALLARI:
        if re.search(desen, s):
            return bolum
    return None


def ara(soru: str, ilac: Optional[str] = None, k: int = config.EN_IYI_K) -> List[dict]:
    """Soruya anlamca en yakın k parçayı (benzerlik skoruyla) döndürür.

    `ilac` verilirse yalnızca o ilacın parçalarında arar.
    NEDEN: Kullanıcı arayüzde ilacı seçtiyse başka bir ilacın yan etkisini
    getirmek tehlikeli bir hata olur. Filtre bu riski sıfırlar.

    Soru türü tanınırsa (bkz. soru_bolumu) yalnızca o bölümde arar. O bölümde
    o ilaç için hiç parça yoksa (bölümleme başarısız olmuşsa) tüm metinde arar.
    """
    parcalar, vektorler = yukle()
    soru_v = ollama_istemci.embed([soru])[0]
    skorlar = vektorler @ soru_v              # normalize vektörler -> kosinüs benzerliği

    maske = np.ones(len(parcalar), dtype=bool)
    if ilac:
        maske &= np.array([p["ilac"] == ilac for p in parcalar])
    bolum = soru_bolumu(soru)
    if bolum:
        bolum_maskesi = maske & np.array([p["bolum"] == bolum for p in parcalar])
        if bolum_maskesi.any():
            maske = bolum_maskesi
    skorlar = np.where(maske, skorlar, -1.0)

    en_iyiler = np.argsort(-skorlar)[:k]
    return [dict(parcalar[i], skor=float(skorlar[i])) for i in en_iyiler if skorlar[i] > -1.0]


if __name__ == "__main__":
    main()
