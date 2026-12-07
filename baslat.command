#!/bin/zsh
# Konuşan Prospektüs'ü tek tıkla başlatır (Finder'da çift tıklayın).
# 1) Ollama açık değilse açar  2) Arayüzü başlatır  3) Tarayıcıyı açar.
# Kapatmak için bu Terminal penceresini kapatın.

cd "$(dirname "$0")" || exit 1
echo "💊 Konuşan Prospektüs başlatılıyor..."

if ! curl -s -m 2 http://localhost:11434/api/tags > /dev/null; then
  echo "• Ollama açılıyor..."
  open -a Ollama
  for i in {1..30}; do
    curl -s -m 2 http://localhost:11434/api/tags > /dev/null && break
    sleep 1
  done
fi

# Sanal ortam yoksa ya da klasör taşındığı için bozulduysa yeniden kur.
# (python -m kullanıyoruz: taşınan klasörde .venv/bin/streamlit betiği eski yolu
#  gösterir ve çalışmaz, ama python -m streamlit çalışır.)
if ! .venv/bin/python -c "import streamlit, pymupdf" 2>/dev/null; then
  echo "• Kurulum yapılıyor (bir kez, birkaç dakika)..."
  rm -rf .venv
  python3 -m venv .venv && .venv/bin/python -m pip install -q -r requirements.txt || { echo "Kurulum başarısız. README'deki adımlara bakın."; read; exit 1; }
fi

echo "• Arayüz açılıyor: http://localhost:8501"
echo "  (İlk soruda model belleğe yüklendiği için cevap biraz gecikebilir.)"
.venv/bin/python -m streamlit run app.py --server.port 8501
