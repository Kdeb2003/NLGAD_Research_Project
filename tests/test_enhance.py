"""Tests for figdeps.enhance (Phase 6C). Synthetic fixtures only (tmp_path); no real arXiv data."""
from figdeps.enhance import category_of, classify_files, file_level_dependencies, is_figure_unit_file, resolve_token

DOC = "\\documentclass{article}\n\\begin{document}\n%s\n\\end{document}\n"


def test_example_path_is_sample():
    r = classify_files({"main.tex": DOC % "", "graphics/examples/out1.tex": "\\begin{tikzpicture}\\end{tikzpicture}"})
    assert r["graphics/examples/out1.tex"]["kind"] == "sample"
    assert r["main.tex"]["kind"] == "author"


def test_secondary_complete_document_is_sample_but_equal_depth_mains_are_both_author():
    r = classify_files({"a.tex": DOC % "", "b.tex": DOC % "", "sub/c.tex": DOC % ""})
    assert r["a.tex"]["kind"] == r["b.tex"]["kind"] == "author"
    assert r["sub/c.tex"] == {"kind": "sample", "reason": "secondary complete document"}


def test_reachability_by_name_mention_is_transitive():
    r = classify_files({"main.tex": DOC % "\\input{sections/intro}",
                        "sections/intro.tex": "see \\input{figs/arch}", "figs/arch.tex": "x", "figs/other.tex": "y"})
    assert r["sections/intro.tex"]["kind"] == "author"
    assert r["figs/arch.tex"]["kind"] == "author"
    assert r["figs/other.tex"]["kind"] == "unreached"


def test_commented_or_verbatim_mention_does_not_reach():
    r = classify_files({"main.tex": DOC % "% \\input{figs/arch}\n\\begin{verbatim}figs/arch\\end{verbatim}", "figs/arch.tex": "x"})
    assert r["figs/arch.tex"]["kind"] == "unreached"


def test_short_stems_are_not_linked():
    r = classify_files({"main.tex": DOC % "mlp is mentioned", "fig/mlp.tex": "x"})
    assert r["fig/mlp.tex"]["kind"] == "unreached"


def test_no_main_document_means_unreached_not_author():
    r = classify_files({"figs/a_figure.tex": "x"})
    assert r["figs/a_figure.tex"]["kind"] == "unreached"


def _tree(tmp_path, files):
    for rel, content in files.items():
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(content)
    return str(tmp_path)


def test_wrapper_macro_token_outside_environment_is_found(tmp_path):
    root = _tree(tmp_path, {"icons/pencil.pdf": b"%PDF", "fig.tex": b""})
    text = "\\sbox{\\pencil}{\\includegraphics{pencil.pdf}}\n\\begin{tikzpicture}\n\\end{tikzpicture}\n"
    deps = file_level_dependencies("fig.tex", text, root, ["icons"], (2, 3), set())
    assert [(d["resolved"], d["scope"], d["category"], d["tier"]) for d in deps] == [("icons/pencil.pdf", "file_level", "visual", "context")]


def test_macro_argument_inside_figure_is_flagged_in_figure(tmp_path):
    root = _tree(tmp_path, {"a.png": b"x", "b.csv": b"x", "fig.tex": b""})
    text = "\\begin{tikzpicture}\n\\model{a.png}{b.csv}\n\\end{tikzpicture}"
    deps = file_level_dependencies("fig.tex", text, root, [], (1, 3), set())
    assert {(d["resolved"], d["scope"], d["category"]) for d in deps} == {("a.png", "in_figure", "visual"), ("b.csv", "in_figure", "data")}


def test_missing_commented_url_and_known_tokens_are_excluded(tmp_path):
    root = _tree(tmp_path, {"have.pdf": b"x", "known.pdf": b"x", "fig.tex": b""})
    text = ("% \\includegraphics{have.pdf}\n\\url{http://example.org/have.pdf}\n\\x{nothere.pdf}\n\\y{known.pdf}\n")
    assert file_level_dependencies("fig.tex", text, root, [], (1, 4), {"known.pdf"}) == []


def test_escape_absolute_and_case_mismatch_are_rejected(tmp_path):
    root = _tree(tmp_path / "root", {"Pic.PDF": b"x"})
    (tmp_path / "outside.pdf").write_bytes(b"x")
    assert resolve_token("../outside.pdf", "f.tex", root) is None
    assert resolve_token("/etc/x.pdf", "f.tex", root) is None
    assert resolve_token("pic.pdf", "f.tex", root) is None
    assert resolve_token("Pic.PDF", "f.tex", root) == "Pic.PDF"


def test_token_resolves_relative_to_file_directory_and_not_to_itself(tmp_path):
    root = _tree(tmp_path, {"figs/data.csv": b"x", "figs/f.tex": b""})
    assert resolve_token("data.csv", "figs/f.tex", root) == "figs/data.csv"
    assert resolve_token("f.tex", "figs/f.tex", root) is None


def test_categories():
    assert [category_of(t) for t in ("a.PNG", "b.csv", "c.tex", "d.eps", "e.txt")] == ["visual", "data", "tex_source", "visual", "data"]


def test_tokens_outside_the_figure_in_paper_text_files_are_not_attributed(tmp_path):
    root = _tree(tmp_path, {"plot.png": b"x", "other.png": b"x", "main.tex": b""})
    body = ("\\documentclass{article}\n\\begin{document}\n\\includegraphics{other.png}\n"
            "\\begin{tikzpicture}\n\\node{\\includegraphics{plot.png}};\n\\end{tikzpicture}\n\\end{document}\n")
    deps = file_level_dependencies("main.tex", body, root, [], (4, 6), set())
    assert [(d["resolved"], d["scope"]) for d in deps] == [("plot.png", "in_figure")]


def test_section_or_caption_file_is_paper_text(tmp_path):
    root = _tree(tmp_path, {"a.png": b"x", "s.tex": b""})
    text = "\\section{Intro}\n\\includegraphics{a.png}\n\\begin{tikzpicture}\n\\end{tikzpicture}\n"
    assert file_level_dependencies("s.tex", text, root, [], (3, 4), set()) == []
    assert not is_figure_unit_file("\\caption{x}")
    assert is_figure_unit_file("\\sbox{\\a}{\\includegraphics{a.png}}")


from figdeps.enhance import container_kind  # noqa: E402

CK = ("\\newcommand{\\glyph}{\\mathord{\n\\begin{tikzpicture}\n\\end{tikzpicture}}}\n"      # lines 1-4
      "\\begin{figure}\n\\begin{tikzpicture}\n\\end{tikzpicture}\n\\caption{c}\n\\end{figure}\n"  # 5-9: tikz 6-7
      "\\begin{equation}\n\\begin{tikzpicture}\n\\end{tikzpicture}\n\\end{equation}\n"            # 10-13: tikz 11-12
      "\\begin{tikzpicture}\n\\end{tikzpicture}\n")                                               # 14-15


def test_container_kinds():
    assert container_kind(CK, 2, 3) == "macro_body"
    assert container_kind(CK, 6, 7) == "float"
    assert container_kind(CK, 11, 12) == "math"
    assert container_kind(CK, 14, 15) == "inline"


def test_commented_float_does_not_count():
    t = "% \\begin{figure}\n\\begin{tikzpicture}\n\\end{tikzpicture}\n% \\end{figure}\n"
    assert container_kind(t, 2, 3) == "inline"
