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

MERMAID_REPLACEMENT = """\\begin{figure}[H]
\\centering
\\begin{tikzpicture}[node distance=7mm and 8mm, box/.style={draw, rounded corners, align=center, inner sep=4pt, font=\\small}, arr/.style={-{Latex}, thick}]
\\node[box] (dati) {Dati pubblici ufficiali\\ISTAT $\\times$ ISPRA IdroGEO $\\times$ WRI Aqueduct 4.0\\+ calibrazione empirica\\ASIA 2024 / OMI 2026-1 / Catasto 2025};
\\node[box, right=of dati] (score) {Scoring non compensativo\\+ curve danno JRC};
\\node[box, right=of score] (aal) {AAL analitica\\(curva EP per comune)};
\\node[box, below right=6mm and 4mm of aal] (ra) {\\textbf{Ramo A} — Tariffazione\\GLM Tweedie + Hurdle\\relativit\\`a $\\exp(\\hat{\\beta})$, Gini, $D^2$};
\\node[box, above right=6mm and 4mm of aal] (rb) {\\textbf{Ramo B} — Tail risk\\copula $t_5$ gerarchica (100k MC, CRN)\\VaR/TVaR 99,5\\% $\\rightarrow$ Euler per bacino\\$\\rightarrow$ PPP 2/15 Mld \\texteuro{} $\\rightarrow$ stress SSP};
\\draw[arr] (dati) -- (score);
\\draw[arr] (score) -- (aal);
\\draw[arr] (aal) -- (ra);
\\draw[arr] (aal) -- (rb);
\\end{tikzpicture}
\\caption{Architettura a doppio motore: dal blocco hazard $\\rightarrow$ damage $\\rightarrow$ AAL partono il Ramo A (tariffazione GLM, Sezione 8) e il Ramo B (tail risk: copula, Euler, PPP, stress climatici, Sezioni 3--6).}
\\end{figure}"""


def _inline_md_to_tex(s: str) -> str:
    s = re.sub(r"\*\*(.+?)\*\*", r"\\textbf{\1}", s)
    s = re.sub(r"\*([^*]+)\*", r"\\textit{\1}", s)
    s = re.sub(r"`([^`]+)`", r"\\texttt{\1}", s)
    return s


def _pipe_table_to_latex(block: str) -> str:
    """Converte una pipe table markdown in float table[H] con tabular a colonne
    p{} calibrate sul contenuto (niente longtable: la tabella non si spezza)."""
    lines = [ln for ln in block.strip().splitlines() if ln.strip()]
    header = [c.strip() for c in lines[0].strip().strip("|").split("|")]
    aligns = []
    for c in lines[1].strip().strip("|").split("|"):
        c = c.strip()
        if c.startswith(":") and c.endswith(":"):
            aligns.append("c")
        elif c.endswith(":"):
            aligns.append("r")
        else:
            aligns.append("l")
    rows = [[c.strip() for c in ln.strip().strip("|").split("|")] for ln in lines[2:]]
    ncol = len(header)
    # calibrazione larghezze: max lunghezza contenuto (senza markdown) per colonna
    weights = []
    for j in range(ncol):
        w = max([len(re.sub(r"[*`$]", "", header[j]))] + [len(re.sub(r"[*`$]", "", r[j])) for r in rows if j < len(r)])
        weights.append(max(w, 6))
    tot = sum(weights)
    fracs = [max(w / tot, 0.07) for w in weights]
    s = sum(fracs)
    fracs = [f / s for f in fracs]
    nsep = ncol - 1
    colspec = "".join(
        f">{{\\raggedright\\arraybackslash}}p{{(\\linewidth - {nsep}\\tabcolsep) * \\real{{{f:.4f}}}}}"
        if a == "l" else
        f">{{\\raggedleft\\arraybackslash}}p{{(\\linewidth - {nsep}\\tabcolsep) * \\real{{{f:.4f}}}}}"
        if a == "r" else
        f">{{\\centering\\arraybackslash}}p{{(\\linewidth - {nsep}\\tabcolsep) * \\real{{{f:.4f}}}}}"
        for a, f in zip(aligns, fracs)
    )
    out = ["\\begin{table}[H]", "\\centering", "\\small",
           f"\\begin{{tabular}}{{{colspec}}}", "\\toprule"]
    out.append(" & ".join(_inline_md_to_tex(c) for c in header) + " \\\\")
    out.append("\\midrule")
    for r in rows:
        out.append(" & ".join(_inline_md_to_tex(c) for c in r) + " \\\\")
    out += ["\\bottomrule", "\\end{tabular}", "\\end{table}"]
    return "\n".join(out)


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
    # rimuovi il blocco Autore/Data/Repository duplicato dal maketitle,
    # ma solo nel frontespizio (prima del primo heading ##)
    first_h2 = next((i for i, ln in enumerate(body) if ln.startswith("## ")), len(body))
    front, rest = body[:first_h2], body[first_h2:]
    front = [ln for ln in front if not re.match(r"^\*\*(Autore|Data|Repository)\b", ln.strip())]
    body = front + rest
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
    # pipe tables -> float table[H] tabular (no split di pagina, colonne calibrate)
    text = re.sub(r"(?m)^\|[^\n]*\n\|[- :|]+\n(?:\|[^\n]*\n?)+",
                  lambda m: _pipe_table_to_latex(m.group(0)), text)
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
