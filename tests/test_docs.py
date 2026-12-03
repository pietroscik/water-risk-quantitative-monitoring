from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / "docs"


def test_working_paper_tex_exists_and_wellformed():
    tex = DOCS / "working_paper.tex"
    assert tex.exists(), "generare docs/working_paper.tex con: python docs/build_tex.py"
    content = tex.read_text(encoding="utf-8")
    assert "\\documentclass" in content
    assert "\\maketitle" in content
    assert "Pietro Maietta" in content
    assert "Beyond Static Flood Maps" in content
    # tutte e 5 le figure devono essere incluse
    for i in range(1, 6):
        assert "fig%d_" % i in content, f"figura fig{i} mancante nel .tex"
    assert content.count("includegraphics") == 5
    # il blocco mermaid deve essere stato sostituito da un diagramma TikZ
    assert "```mermaid" not in content
    assert "tikzpicture" in content
    # tabelle come float [H] (non spezzate) con colonne calibrate
    assert "\\begin{table}[H]" in content
    assert "Repository sorgente" in content  # link repo unico in Appendice A


def test_build_scripts_present():
    assert (DOCS / "build_tex.py").exists()
    assert (DOCS / "build_pdf.sh").exists()
    assert (DOCS / "header.tex").exists()
