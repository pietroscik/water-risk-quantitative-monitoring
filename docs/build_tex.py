"""Genera docs/working_paper.tex da docs/working_paper.md (pandoc -> XeLaTeX).

Il blocco mermaid viene sostituito con una descrizione testuale dei due rami
(LaTeX non renderizza mermaid). Le figure puntano a docs/figures/.

Uso: python docs/build_tex.py   (richiede pypandoc-binary)
Compilazione PDF: bash docs/build_pdf.sh  (richiede xelatex / TeX Live)
"""

from __future__ import annotations

import re
from pathlib import Path

import pypandoc

DOCS = Path(__file__).resolve().parent
MD = DOCS / "working_paper.md"
TEX = DOCS / "working_paper.tex"

HEADER = DOCS / "header.tex"

MERMAID_REPLACEMENT = """\\begin{quote}
\\textbf{Architettura a doppio motore.} Dal blocco hazard $\\rightarrow$ damage $\\rightarrow$ AAL partono due rami:
\\textbf{Ramo A} (tariffazione: GLM Tweedie + Hurdle, relativit\\`a $\\exp(\\hat{\\beta})$, Gini, $D^2$)
e \\textbf{Ramo B} (tail risk: copula $t_5$ gerarchica con 100.000 simulazioni MC e CRN,
VaR/TVaR 99,5\\%, allocazione Euler per bacino, risk layering PPP 2/15 Mld \\texteuro,
stress test SSP). Il diagramma Mermaid sorgente \\`e nel file \\texttt{docs/working_paper.md}.
\\end{quote}"""


def _fix_unicode_math(text: str) -> str:
    """Sostituisce simboli unicode math (≠, →) con comandi LaTeX fuori dai math span."""
    parts = re.split(r"(\$\$.*?\$\$|\$[^$\n]*\$)", text, flags=re.DOTALL)
    for i, p in enumerate(parts):
        if not p.startswith("$"):
            parts[i] = (p.replace("≠", "$\\neq$")
                         .replace("→", "$\\rightarrow$")
                         .replace("⇏", "$\\nRightarrow$"))
    return "".join(parts)


def _preprocess(text: str) -> str:
    lines = text.splitlines()
    title = lines[0][2:].strip() if lines and lines[0].startswith("# ") else "Working Paper"
    body = lines[1:]  # il titolo H1 va nei metadati (\maketitle)
    # rimuovi il blocco Autore/Data/Repository duplicato dal maketitle
    body = [ln for ln in body if not re.match(r"^\*\*(Autore|Data|Repository)\b", ln.strip())]
    out = []
    for ln in body:
        m = re.match(r"^(#{1,6})\s+(.*)$", ln)
        if m:
            level, content = m.groups()
            # elimina la numerazione manuale "1. ", "3.1 " (pandoc numera in automatico)
            content = re.sub(r"^\d+(?:\.\d+)*\.?\s+", "", content)
            if content.strip().lower() in ("abstract",) or content.strip().startswith("Appendice"):
                content = content.strip() + " {.unnumbered}"
            out.append(f"{level} {content}")
        else:
            out.append(ln)
    text = "\n".join(out)
    text = re.sub(r"```mermaid.*?```", lambda _m: MERMAID_REPLACEMENT, text, flags=re.DOTALL)
    text = _fix_unicode_math(text)
    return text, title


def md_to_tex() -> str:
    text, title = _preprocess(MD.read_text(encoding="utf-8"))
    tex = pypandoc.convert_text(
        text,
        to="latex",
        format="markdown+pipe_tables+raw_tex",
        extra_args=[
            "--standalone",
            "--wrap=none",
            "-V", "lang=it",
            "-V", "babel-lang=italian",
            "-V", "geometry:margin=2.5cm",
            "-V", "fontsize=11pt",
            "-V", "documentclass=article",
            "-V", "numbersections=true",
            "-V", "secnumdepth=3",
            "--shift-heading-level-by=-1",
            "--metadata", f"title={title}",
            "--metadata", "author=Pietro Maietta — Dottore in Scienze Statistiche ed Attuariali (LM-83)",
            "--metadata", "date=Dicembre 2026",
            "--include-in-header", str(HEADER),
            "--resource-path", str(DOCS),
        ],
    )
    return tex


def main() -> Path:
    tex = md_to_tex()
    TEX.write_text(tex, encoding="utf-8")
    print(f"scritto: {TEX} ({len(tex)/1024:.0f} KB)")
    return TEX


if __name__ == "__main__":
    main()
