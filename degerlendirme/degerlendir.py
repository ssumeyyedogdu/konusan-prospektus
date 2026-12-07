"""
ADIM 5: Sistemi ölç (raporun "Sonuçlar" bölümü buradan çıkar)

Çalıştırma:  python -m degerlendirme.degerlendir

NEDEN ÖLÇÜYORUZ: "Çalışıyor gibi görünüyor" bir üniversite projesinde
yeterli değil. Hoca "ne kadar iyi?" diye soracak. Bu script üç soruya
sayıyla cevap verir:

  1. Bölüm isabeti (arama kalitesi): Doğru bilgi, getirilen 4 parçanın
     içinde var mı? Beklenen bölümden en az bir parça gelmiş mi?
  2. Anahtar kelime kapsama (cevap kalitesi): Cevap, olması gereken
     kritik kelimeleri içeriyor mu? Örnek: hamilelik sorusunda "doktor".
     Kaba ama otomatik, tekrarlanabilir ve açıklaması kolay bir ölçüt.
  3. Doğru reddetme (güvenlik): KT'de cevabı OLMAYAN sorularda sistem
     uydurmak yerine "bilmiyorum" diyor mu? Sağlıkta en önemli ölçüt bu.

Test sorularını `test_sorulari.json` dosyasına SİZ yazacaksınız
(50 soru hedefleyin). Neden elle: Soruyu ve beklenen cevabı insanın
belirlemesi, değerlendirmenin güvenilir olmasının şartıdır.
"""
from __future__ import annotations

import json
import argparse
import csv
import time
from pathlib import Path

import config
from src import rag
from src.pdf_isle import tr_kucuk

KLASOR = Path(__file__).parent


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dosya", default="test_sorulari.json", help="degerlendirme/ içindeki soru dosyası")
    ap.add_argument("--model", default=None,
                    help="Sohbet modelini geçici olarak değiştir (ör. qwen2.5:3b). Önce: ollama pull <model>")
    args = ap.parse_args()

    # NEDEN BURADA DEĞİŞTİRİYORUZ: config.py'yi elle düzenlemeden aynı test
    # setini farklı modellerle çalıştırıp adil bir karşılaştırma yapabilmek için.
    if args.model:
        config.LLM_MODEL = args.model

    sorular = json.loads((KLASOR / args.dosya).read_text(encoding="utf-8"))
    satirlar = []
    bolum_isabet, cevap_verdi, kapsama, red_dogru, sureler = [], [], [], [], []

    for i, t in enumerate(sorular, 1):
        bas = time.time()
        s = rag.cevapla(t["soru"], ilac=t.get("ilac"))
        sure = time.time() - bas
        sureler.append(sure)
        cevap_k = tr_kucuk(s["cevap"])

        if t["cevaplanabilir"]:
            isabet = any(p["bolum"] == t["beklenen_bolum"] for p in s["bulunan"])
            bolum_isabet.append(isabet)
            verdi = s["durum"] == "cevap"
            cevap_verdi.append(verdi)
            ozet = f"bölüm={'✓' if isabet else '✗'} cevap={'✓' if verdi else '✗ (gereksiz red)'}"
            # Anahtar kelime ölçütü sadece anahtar kelime girilmiş sorularda hesaplanır.
            # NEDEN: Boş listeyi %100 saymak sonucu şişirirdi.
            anahtarlar = t.get("anahtar_kelimeler", [])
            if anahtarlar:
                oran = (sum(tr_kucuk(a) in cevap_k for a in anahtarlar) / len(anahtarlar)) if verdi else 0.0
                kapsama.append(oran)
                ozet += f" kapsama={oran:.0%}"
        else:
            dogru = s["durum"] in ("bilgi_yok", "acil")
            red_dogru.append(dogru)
            ozet = f"reddetti={'✓' if dogru else '✗ (UYDURMA RİSKİ)'}"

        print(f"[{i:>2}/{len(sorular)}] {sure:5.1f}s  {ozet}  | {t['soru'][:60]}")
        satirlar.append({**t, "sistem_cevabi": s["cevap"], "durum": s["durum"],
                         "kanitlar": [k["cumle"] for k in s.get("kanitlar", [])], "sure_sn": round(sure, 1)})

    def yuzde(x):
        return f"%{100 * sum(x) / len(x):.0f}" if x else "-"

    ort_sure = sum(sureler) / len(sureler) if sureler else 0.0
    print(f"\n================ SONUÇ ({config.LLM_MODEL}) ================")
    print(f"Bölüm isabeti (arama doğru bölümü buldu mu)  : {yuzde(bolum_isabet)}  ({len(bolum_isabet)} soru)")
    print(f"Cevap verme (cevaplanabilir soruda cevap verdi): {yuzde(cevap_verdi)}")
    print(f"Anahtar kelime kapsama                        : {yuzde(kapsama)}  ({len(kapsama)} soruda anahtar var)")
    print(f"Doğru reddetme (cevaplanamazda 'bilmiyorum')   : {yuzde(red_dogru)}  ({len(red_dogru)} soru)")
    print(f"Ortalama süre                                 : {ort_sure:.1f} sn/soru")

    model_adi = config.LLM_MODEL.replace(":", "_").replace("/", "_")
    cikti = KLASOR / f"sonuclar_{model_adi}.json"
    cikti.write_text(json.dumps(satirlar, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Ayrıntılar: {cikti}  (her cevabı elle de okuyun; rapora 3-4 örnek koyun)")

    # Her çalıştırma ozet.csv'ye bir satır ekler -> rapordaki karşılaştırma tablosu
    ozet = KLASOR / "ozet.csv"
    yeni = not ozet.exists()
    with ozet.open("a", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        if yeni:
            w.writerow(["tarih", "model", "soru_dosyasi", "soru_sayisi", "bolum_isabeti",
                        "cevap_verme", "anahtar_kapsama", "dogru_reddetme", "ort_sure_sn"])
        w.writerow([time.strftime("%Y-%m-%d %H:%M"), config.LLM_MODEL, args.dosya, len(sorular),
                    yuzde(bolum_isabet), yuzde(cevap_verdi), yuzde(kapsama), yuzde(red_dogru), f"{ort_sure:.1f}"])
    print(f"Özet satırı eklendi: {ozet}")


if __name__ == "__main__":
    main()
