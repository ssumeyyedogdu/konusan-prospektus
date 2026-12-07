"""
Ollama ile konuşan küçük yardımcı.

NEDEN AYRI DOSYA: Model çağırma kodunu tek yerde tutarsak ileride
Ollama yerine başka bir sağlayıcıya (ör. bir API) geçmek istediğinizde
sadece bu dosyayı değiştirirsiniz; RAG, sadeleştirme, arayüz aynı kalır.

NEDEN `requests` (ollama kütüphanesi değil): Ollama zaten basit bir HTTP
API sunuyor. Ekstra paket kurmadan, ne olup bittiğini açıkça görerek
iki uç nokta kullanıyoruz:
  POST /api/embed -> metin(ler)i vektöre çevirir
  POST /api/chat  -> sohbet modeli cevabı
"""
from __future__ import annotations

import time
from typing import List

import numpy as np
import requests

import config


def _post(yol: str, govde: dict, zaman_asimi: int = 300, deneme: int = 3) -> dict:
    # NEDEN YENİDEN DENEME: Gerçek veride uzun bir sadeleştirme işi sırasında
    # Ollama bağlantıyı kapattı ve iş yarıda kaldı (8 GB RAM'de uzun metinler
    # modeli zorlayabiliyor). Kısa bir bekleme ve yeniden deneme çoğu geçici
    # kopmayı kurtarır; Ollama tamamen kapalıysa yine anlaşılır bir hata verir.
    for i in range(deneme):
        try:
            r = requests.post(f"{config.OLLAMA_URL}{yol}", json=govde, timeout=zaman_asimi)
            break
        except requests.ConnectionError as e:
            if i == deneme - 1:
                raise RuntimeError(
                    "Ollama'ya bağlanılamadı. Ollama uygulaması açık mı? "
                    "(Menü çubuğunda lama simgesi görünmeli.)"
                ) from e
            time.sleep(10 * (i + 1))
    if r.status_code == 404:
        raise RuntimeError(
            f"Model bulunamadı. Terminalde şunu çalıştırın: ollama pull {govde.get('model')}"
        )
    r.raise_for_status()
    return r.json()


def embed(metinler: List[str], parti: int = 16) -> np.ndarray:
    """Metin listesini (n, boyut) vektör matrisine çevirir.

    NEDEN PARTİ PARTİ: 8 GB RAM'de yüzlerce metni tek seferde göndermek
    belleği zorlar; 16'şar göndermek güvenli ve yeterince hızlı.

    NEDEN NORMALİZE: Vektörleri birim uzunluğa getirirsek kosinüs
    benzerliği basit bir nokta çarpımına (a @ b) dönüşür.
    """
    vektorler = []
    for i in range(0, len(metinler), parti):
        cevap = _post("/api/embed", {"model": config.EMBED_MODEL, "input": metinler[i:i + parti]})
        vektorler.extend(cevap["embeddings"])
    m = np.asarray(vektorler, dtype=np.float32)
    m /= np.linalg.norm(m, axis=1, keepdims=True) + 1e-12
    return m


def sohbet(sistem: str, kullanici: str, en_fazla_token: int = 300) -> str:
    """Tek turlu sohbet: sistem talimatı + kullanıcı mesajı -> model cevabı.

    HIZ AYARLARI (60 soruluk değerlendirme yaklaşık 40 dakika sürünce eklendi):
    - num_predict: Model en fazla bu kadar token üretir. Talimat "en fazla 3
      cümle" dese de model bazen uzun metin yazıp soru başına 80-100 saniye
      harcıyordu. 3 cümle için 300 token fazlasıyla yeterli.
    - num_ctx: Bağlam penceresi. Girdilerimiz (talimat + 4 parça) ~1.500 token;
      4.096 yeterli. Küçük pencere hem hızlı hem 8 GB RAM'de daha az bellek.
    - keep_alive: Model 30 dakika bellekte kalır, her soruda yeniden yüklenmez.
    """
    cevap = _post(
        "/api/chat",
        {
            "model": config.LLM_MODEL,
            "messages": [
                {"role": "system", "content": sistem},
                {"role": "user", "content": kullanici},
            ],
            "stream": False,
            "keep_alive": "30m",
            "options": {"temperature": config.SICAKLIK, "num_predict": en_fazla_token, "num_ctx": 4096},
        },
    )
    return cevap["message"]["content"].strip()
