#!/usr/bin/env bash
# Compila docs/working_paper.pdf da docs/working_paper.md
# Richiede: pypandoc-binary (pip) e TeX Live con xelatex.
# Uso: bash docs/build_pdf.sh
set -euo pipefail
cd "$(dirname "$0")"
python build_tex.py
mkdir -p build
xelatex -interaction=nonstopmode -halt-on-error -output-directory build working_paper.tex
xelatex -interaction=nonstopmode -halt-on-error -output-directory build working_paper.tex
mv build/working_paper.pdf working_paper.pdf
echo "PDF generato: docs/working_paper.pdf"
