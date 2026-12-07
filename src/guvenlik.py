"""
Güvenlik katmanı: modelden ÖNCE ve SONRA çalışan basit kurallar.

NEDEN KURAL TABANLI (model değil): Acil bir durumda (zehirlenme, intihar
düşüncesi) cevabın %100 öngörülebilir olması gerekir. Küçük bir dil modeli
bazen yanlış anlayabilir; anahtar kelime kuralı ise hiç şaşmaz ve
denetlenebilir. Sağlık yazılımlarında "kritik yolda deterministik kural,
geri kalanda model" yaygın bir tasarım ilkesidir. Rapora da böyle yazın.
"""
from __future__ import annotations

from typing import Optional

from src.pdf_isle import tr_kucuk

ACIL_IFADELER = [
    "zehirlen", "fazla içtim", "fazla aldım", "fazla yuttu", "fazla içti", "kutuyu içti", "kutusunu içti", "bütün kutu", "tüm kutu",
    "yanlışlıkla içti", "yanlışlıkla yuttu", "nefes alamı", "bayıl", "bilinci kapa",
    "kriz geçir", "intihar", "kendimi öldür", "ölmek istiyorum",
]

RISKLI_IFADELER = [
    "dozu artır", "iki katı", "çift doz", "daha fazla içebilir", "daha fazla alabilir",
    "bırakabilir miyim", "kesebilir miyim", "birden bırak", "çocuğuma ver", "bebeğime ver",
    "başkasının ilac", "artırabilir", "arttırabilir", "artırılabilir", "arttırılabilir",
]

ACIL_MESAJ = (
    "**Bu acil bir durum olabilir.**\n\n"
    "- Hayati tehlike varsa hemen **112**'yi arayın.\n"
    "- Zehirlenme veya fazla ilaç alımında **114 Ulusal Zehir Danışma Merkezi**'ni arayın (7/24).\n"
    "- Mümkünse ilacın kutusunu yanınızda bulundurun.\n\n"
    "Bu uygulama acil durumlarda yardım edemez."
)

RISK_UYARISI = (
    "⚠️ *Doz değiştirmek, ilacı bırakmak ya da ilacı başkasına vermek için "
    "önce doktorunuza veya eczacınıza danışın.*"
)

SABIT_NOT = (
    "Bu cevap ilacın resmi kullanma talimatından otomatik üretilmiştir; "
    "doktor veya eczacı tavsiyesinin yerini tutmaz."
)


def acil_mi(soru: str) -> bool:
    s = tr_kucuk(soru)
    return any(ifade in s for ifade in ACIL_IFADELER)


def risk_uyarisi(soru: str) -> Optional[str]:
    s = tr_kucuk(soru)
    return RISK_UYARISI if any(ifade in s for ifade in RISKLI_IFADELER) else None
