"""
ADIM 6: Web arayüzü (demo)

Çalıştırma:  streamlit run app.py

NEDEN STREAMLIT: Tamamen Python ile, HTML/JS bilmeden 100 satırda
çalışan bir arayüz yazılabilir. Ders projesi demosu için en hızlı yol.

İki sekme var:
  1. Soru sor   -> RAG cevabı + hangi resmi cümleye dayandığı
  2. Sade metin -> orijinal ve sadeleştirilmiş bölüm yan yana + Ateşman puanı
"""
import json

import streamlit as st
import streamlit.components.v1 as components

import config
from src import guvenlik, indeks, rag
from src.okunabilirlik import seviye

st.set_page_config(page_title="Konuşan Prospektüs", page_icon="💊", layout="centered")
st.title("💊 Konuşan Prospektüs")
st.caption("İlacınızın kullanma talimatını sade dille sorun. " + guvenlik.SABIT_NOT)

if not config.VEKTOR_DOSYASI.exists():
    st.error("Önce veriyi hazırlayın: `python -m src.pdf_isle` ve ardından `python -m src.indeks`")
    st.stop()

# İlaç seçimi: yazdıkça süzülen arama kutusu (bilesenler/ilac_arama/index.html).
# NEDEN: Açılır listeden 30+ ilaç arasında aramak zaman alıyor ve özellikle yaşlı
# kullanıcılar ilacını bulmakta zorlanabilir. Kullanıcı "a" yazdığında A ile
# başlayan ilaçlar anında listelenir; etkin maddeyle de aranabilir ("parasetamol").
ilac_arama = components.declare_component("ilac_arama", path=str(config.KOK / "bilesenler" / "ilac_arama"))

bolum_kayitlari = json.loads(config.BOLUMLER_DOSYASI.read_text(encoding="utf-8"))
ilaclar = sorted(({"ad": i["ilac"], "etkin": i.get("etkin_madde", "")} for i in bolum_kayitlari), key=lambda x: x["ad"])
indeks.yukle()  # vektörleri bir kez belleğe al

secilen = ilac_arama(ilaclar=ilaclar, secili=st.session_state.get("secilen_ilac"), key="ilac_arama", default=None)
if secilen:
    st.session_state["secilen_ilac"] = secilen
secilen = st.session_state.get("secilen_ilac")

if not secilen:
    st.info("Başlamak için yukarıya ilacınızın adını yazın ve listeden seçin.")
    st.caption(f"Model: {config.LLM_MODEL} · Embedding: {config.EMBED_MODEL} · {len(ilaclar)} ilaç")
    st.stop()

etkin = next((i["etkin"] for i in ilaclar if i["ad"] == secilen), "")
st.markdown(f"**Seçili ilaç:** {secilen}" + (f"  \n<small>Etkin madde: {etkin}</small>" if etkin else ""), unsafe_allow_html=True)

sekme_soru, sekme_sade = st.tabs(["❓ Soru sor", "📖 Sade metin"])

with sekme_soru:
    ornekler = ["Ne için kullanılır?", "Hamileyken kullanabilir miyim?", "Bir dozu unutursam ne yapmalıyım?",
                "Yan etkileri nelerdir?", "Alkolle alınır mı?"]
    st.write("Örnek sorular: " + " · ".join(f"*{o}*" for o in ornekler))
    soru = st.text_input("Sorunuz", placeholder="Örn: Bu ilacı aç karnına içebilir miyim?")

    if soru:
        with st.spinner("Kullanma talimatı okunuyor..."):
            try:
                sonuc = rag.cevapla(soru, ilac=secilen)
            except RuntimeError as e:  # Ollama kapalı / model yok
                st.error(str(e))
                st.stop()

        if sonuc["durum"] == "acil":
            st.error(sonuc["cevap"])
        elif sonuc["durum"] == "bilgi_yok":
            st.warning(sonuc["cevap"])
        else:
            st.success(sonuc["cevap"])

        # Şeffaflık: cevabın dayandığı resmi cümleleri HER ZAMAN göster.
        # NEDEN: Sade cevap küçük bir model tarafından yazılır ve süzgeçten geçse de
        # hata yapabilir. Kullanıcı resmi cümleyi görerek kendisi doğrulayabilir.
        if sonuc["kanitlar"]:
            st.markdown("**📄 Kullanma talimatındaki resmi ifade:**")
            for k in sonuc["kanitlar"]:
                st.markdown(f"> {k['cumle']}  \n> <small>— {k['bolum_adi']}</small>", unsafe_allow_html=True)
            with st.expander("Aramada bulunan tüm bölümler"):
                for k in sonuc["kaynaklar"]:
                    st.markdown(f"**[{k['etiket']}] {k['bolum_adi']}** (benzerlik: {k['skor']:.2f})")
                    st.write(k["metin"])

with sekme_sade:
    if not config.SADE_DOSYASI.exists():
        st.info("Sadeleştirilmiş metin yok. Üretmek için: `python -m src.sadelestir`")
    else:
        sade = json.loads(config.SADE_DOSYASI.read_text(encoding="utf-8")).get(secilen, {})
        if not sade:
            st.info("Bu ilaç henüz sadeleştirilmedi.")
        for kisa, b in sade.items():
            st.subheader(b["bolum_adi"])
            sol, sag = st.columns(2)
            with sol:
                st.markdown(f"**Orijinal** — Ateşman: {b['atesman_once']} ({seviye(b['atesman_once'])})")
                st.text(b["orijinal"][:3000])
            with sag:
                st.markdown(f"**Sade** — Ateşman: {b['atesman_sonra']} ({seviye(b['atesman_sonra'])})")
                st.markdown(b["sade"])
