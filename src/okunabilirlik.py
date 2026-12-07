"""
Ateşman Okunabilirlik Formülü (Ateşman, 1997)

  Puan = 198.825 - 40.175 * (hece / kelime) - 2.610 * (kelime / cümle)

NEDEN BU FORMÜL: İngilizcedeki Flesch formülünün Türkçeye uyarlanmış
hâlidir ve Türkçe okunabilirlik çalışmalarında en çok atıf alan ölçüttür.
"Sadeleştirme işe yaradı mı?" sorusuna sayısal cevap verir; rapordaki
"önce / sonra" tablosunun temeli budur.

Yorum:  90-100 çok kolay | 70-89 kolay | 50-69 orta | 30-49 zor | 1-29 çok zor

NEDEN HECE = SESLİ HARF SAYISI: Türkçede her hecede tam bir sesli harf
bulunur. Bu yüzden hece saymak için sesli harfleri saymak yeterlidir.
İngilizcedeki gibi karmaşık kurallara gerek yoktur.
"""
from __future__ import annotations

import re

SESLILER = set("aeıioöuüAEIİOÖUÜâîûÂÎÛ")


def atesman(metin: str) -> float:
    kelimeler = re.findall(r"[A-Za-zÇĞİÖŞÜçğıöşüâîûÂÎÛ]+", metin)
    if not kelimeler:
        return 0.0
    cumle_sayisi = max(1, len(re.findall(r"[.!?]+(?:\s|$)", metin)))
    hece = sum(1 for ch in metin if ch in SESLILER)
    puan = 198.825 - 40.175 * (hece / len(kelimeler)) - 2.610 * (len(kelimeler) / cumle_sayisi)
    return round(max(0.0, min(100.0, puan)), 1)


def seviye(puan: float) -> str:
    if puan >= 90:
        return "çok kolay"
    if puan >= 70:
        return "kolay"
    if puan >= 50:
        return "orta"
    if puan >= 30:
        return "zor"
    return "çok zor"
