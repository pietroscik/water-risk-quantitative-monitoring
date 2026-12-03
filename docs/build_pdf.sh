#!/usr/bin/env bash
# Compila docs/working_paper.pdf da docs/working_paper.md
# Uso: bash docs/build_pdf.sh
set -uo pipefail
cd "$(dirname "$0")"

python build_tex.py || { echo "ERRORE: generazione .tex fallita" >&2; exit 1; }
mkdir -p build

ENGINE=""
for e in xelatex lualatex pdflatex; do
  if command -v "$e" >/dev/null 2>&1; then ENGINE="$e"; break; fi
done
if [ -z "$ENGINE" ]; then
  echo "Nessun motore TeX trovato. Su Colab installa:" >&2
  echo "  apt-get update -qq && apt-get install -y -qq texlive-xetex texlive-latex-recommended texlive-latex-extra texlive-fonts-recommended texlive-lang-italian lmodern" >&2
  exit 1
fi
echo "Motore TeX: $ENGINE"
command -v "$ENGINE"

for pass in 1 2; do
  if ! "$ENGINE" -interaction=nonstopmode -output-directory build working_paper.tex; then
    echo "ERRORE: passata $pass fallita, ultime righe del log:" >&2
    tail -40 build/working_paper.log >&2 || true
    exit 1
  fi
done

mv build/working_paper.pdf working_paper.pdf
echo "PDF generato: docs/working_paper.pdf"
