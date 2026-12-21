"""Unit tests for detection (no filesystem). All inputs are synthetic strings."""

import pytest

from figdeps import (DATA, DYNAMIC, EMPTY, INLINE_DATA, MALFORMED, PATH, TABLE_REF, TEX_SOURCE,
                     TYPESET, VISUAL, detect_references, find_graphicspath, mask_non_code,
                     table_bindings)


def refs(tex):
    return detect_references(tex)


def one(tex):
    r = refs(tex)
    assert len(r) == 1, r
    return r[0]


# --------------------------------------------------------------------- masking

class TestMasking:
    def test_preserves_length_and_newlines(self):
        tex = "a % c1\n\\verb|%x| b\n\\begin{verbatim}\n\\input{x}\n\\end{verbatim}\n"
        m = mask_non_code(tex)
        assert len(m) == len(tex)
        assert m.count("\n") == tex.count("\n")

    def test_escaped_percent_is_not_a_comment(self):
        assert "\\includegraphics{a.png}" in mask_non_code("50\\% \\includegraphics{a.png}")

    def test_double_backslash_then_percent_is_a_comment(self):
        assert "includegraphics" not in mask_non_code("x\\\\% \\includegraphics{a.png}")


# --------------------------------------------------------------- comments etc.

class TestCommentsAndVerbatim:
    def test_full_line_comment_ignored(self):
        assert refs("% \\includegraphics{old.png}\n") == []

    def test_trailing_comment_after_command(self):
        r = one("\\includegraphics{new.png} % \\includegraphics{old.png}")
        assert r.target == "new.png"

    def test_escaped_percent_before_command(self):
        assert one("100\\% done \\includegraphics{a.png}").target == "a.png"

    def test_comment_inside_argument_is_not_part_of_target(self):
        r = one("\\includegraphics{a.png% trailing note\n}")
        assert r.target == "a.png"

    def test_verbatim_environment_ignored(self):
        tex = "\\begin{verbatim}\n\\includegraphics{v.png}\n\\end{verbatim}\n\\input{real}"
        assert [r.target for r in refs(tex)] == ["real"]

    def test_lstlisting_environment_ignored(self):
        tex = "\\begin{lstlisting}[language=TeX]\n\\input{v}\n\\end{lstlisting}"
        assert refs(tex) == []

    def test_verb_ignored(self):
        assert refs("\\verb|\\includegraphics{v.png}|") == []


# -------------------------------------------------------------- includegraphics

class TestIncludegraphics:
    def test_basic(self):
        r = one("\\node {\\includegraphics{figs/logo.png}};")
        assert (r.command, r.category, r.kind, r.target) == ("includegraphics", VISUAL, PATH, "figs/logo.png")
        assert r.candidates == ("figs/logo.png",)

    def test_options_with_nested_braces_and_brackets(self):
        r = one("\\includegraphics[width=0.5\\linewidth, trim={1 2 3 4}, clip]{figs/a.pdf}")
        assert r.target == "figs/a.pdf"
        assert r.options == ("width=0.5\\linewidth, trim={1 2 3 4}, clip",)

    def test_bracket_inside_braces_in_options(self):
        r = one("\\includegraphics[alt={[x]}]{a.png}")
        assert r.target == "a.png" and r.options == ("alt={[x]}",)

    def test_star_and_two_optionals(self):
        r = one("\\includegraphics*[0,0][10,10]{a.png}")
        assert r.target == "a.png" and r.options == ("0,0", "10,10")

    def test_whitespace_and_newlines_between_parts(self):
        r = one("\\includegraphics\n  [\n width=3cm\n ]\n  {figs/logo.png}")
        assert r.target == "figs/logo.png"

    def test_braced_name_protecting_dots(self):
        assert one("\\includegraphics{{figs/my.logo}.png}").target == "{figs/my.logo}.png"

    def test_quoted_name(self):
        assert one('\\includegraphics{"my file.png"}').target == "my file.png"

    def test_extension_inference_candidates(self):
        r = one("\\includegraphics{figs/logo}")
        assert r.candidates[0] == "figs/logo.pdf" and "figs/logo.png" in r.candidates
        assert r.candidates[-1] == "figs/logo"

    def test_empty(self):
        assert one("\\includegraphics{}").kind == EMPTY

    def test_bare_command_without_argument_is_not_reported(self):
        assert refs("\\let\\oldig\\includegraphics\n\\newcommand{\\ig}{\\includegraphics}") == []

    def test_line_and_column(self):
        r = one("line1\n  \\includegraphics{a.png}")
        assert (r.line, r.column) == (2, 3)

    def test_span_covers_command(self):
        tex = "x \\includegraphics[w=1]{a.png} y"
        r = one(tex)
        assert tex[r.start:r.end] == "\\includegraphics[w=1]{a.png}"


# ------------------------------------------------------------------------ input

class TestInput:
    def test_braced(self):
        r = one("\\input{sections/plot}")
        assert (r.category, r.kind, r.candidates) == (TEX_SOURCE, PATH, ("sections/plot.tex", "sections/plot"))

    def test_braced_with_tex_extension(self):
        assert one("\\input{plot.tex}").candidates == ("plot.tex",)

    def test_unbraced_primitive_syntax(self):
        r = one("\\input sections/plot.tex\n")
        assert r.target == "sections/plot.tex" and "unbraced" in r.note

    def test_inputencoding_is_not_input(self):
        assert refs("\\inputencoding{utf8}") == []

    def test_input_without_argument_is_not_reported(self):
        assert refs("\\let\\oldinput\\input\n\\relax") == []

    def test_include_and_subfile(self):
        assert [r.command for r in refs("\\include{ch1}\\subfile{ch2}")] == ["include", "subfile"]

    def test_import_joins_dir_and_file(self):
        r = one("\\subimport{figures/}{plot}")
        assert r.target == "figures/plot" and r.candidates[0] == "figures/plot.tex"


# ------------------------------------------------------------- other commands

class TestOtherCommands:
    def test_includepdf(self):
        r = one("\\includepdf[pages={1-2}]{figs/panel.pdf}")
        assert (r.category, r.target, r.options) == (VISUAL, "figs/panel.pdf", ("pages={1-2}",))

    def test_csvreader_path_is_first_mandatory_argument(self):
        r = one("\\csvreader[head to column names]{data/p.csv}{}{\\node at (\\x,\\y) {\\name};}")
        assert (r.category, r.kind, r.target) == (DATA, PATH, "data/p.csv")
        assert r.note == ""

    def test_csvreader_with_missing_trailing_args_is_flagged(self):
        r = one("\\csvreader{data/p.csv}")
        assert r.target == "data/p.csv" and "fewer mandatory" in r.note

    def test_lstinputlisting(self):
        r = one("\\lstinputlisting[language=Python]{code/a.py}")
        assert (r.category, r.target) == (TYPESET, "code/a.py")

    def test_pgfdeclareimage_uses_second_argument(self):
        assert one("\\pgfdeclareimage[width=1cm]{logo}{figs/logo}").target == "figs/logo"

    def test_dtlloaddb_uses_second_argument(self):
        assert one("\\DTLloaddb{db}{data/x.csv}").target == "data/x.csv"


# ------------------------------------------------------------- pgfplots tables

class TestPgfplots:
    @pytest.mark.parametrize("tex", [
        "\\addplot table {data/r.csv};",
        "\\addplot[blue, mark=*] table[x=a, y=b] {data/r.csv};",
        "\\addplot+ table[col sep=comma] {data/r.csv};",
        "\\addplot+[red] table {data/r.csv};",
        "\\addplot3[surf] table {data/r.csv};",
        "\\addplot\n  [blue]\n  table\n  [x=a]\n  {data/r.csv};",
    ])
    def test_addplot_table_variants(self, tex):
        r = one(tex)
        assert (r.command, r.category, r.kind, r.target) == ("addplot table", DATA, PATH, "data/r.csv")

    def test_addplot_table_options_collected(self):
        r = one("\\addplot[blue] table[x=a] {d.csv};")
        assert r.options == ("blue", "x=a")

    def test_addplot_inline_data(self):
        r = one("\\addplot table {\n x y\n 0 0\n 1 1\n};")
        assert r.kind == INLINE_DATA

    def test_addplot_inline_data_with_row_sep(self):
        assert one("\\addplot table[row sep=\\\\] {x y\\\\ 0 0\\\\};").kind == INLINE_DATA

    def test_addplot_table_macro_reference(self):
        r = one("\\addplot table[x=a] {\\loadedtable};")
        assert (r.kind, r.bound_macro) == (TABLE_REF, "\\loadedtable")

    def test_addplot_coordinates_and_expressions_ignored(self):
        assert refs("\\addplot coordinates {(0,0) (1,1)};\\addplot {x^2};\\addplot gnuplot {x};") == []

    def test_addplot_file_and_graphics(self):
        r = refs("\\addplot file {d.dat};\\addplot graphics[xmin=0] {figs/bg.png};")
        assert [(x.command, x.category) for x in r] == [("addplot file", DATA), ("addplot graphics", VISUAL)]

    @pytest.mark.parametrize("tex", [
        "\\pgfplotstableread[col sep=comma]{data/r.csv}\\loadedtable",
        "\\pgfplotstableread{data/r.csv}{\\loadedtable}",
        "\\pgfplotstableread{data/r.csv}\n  \\loadedtable",
    ])
    def test_pgfplotstableread_binding(self, tex):
        r = one(tex)
        assert (r.kind, r.target, r.bound_macro) == (PATH, "data/r.csv", "\\loadedtable")

    def test_pgfplotstableread_inline(self):
        r = one("\\pgfplotstableread{\n a b\n 1 2\n}\\inl")
        assert (r.kind, r.bound_macro) == (INLINE_DATA, "\\inl")

    def test_table_bindings_links_use_to_source(self):
        r = refs("\\pgfplotstableread{data/r.csv}\\t\n\\addplot table {\\t};")
        b = table_bindings(r)
        use = [x for x in r if x.kind == TABLE_REF][0]
        assert b[use.bound_macro].target == "data/r.csv"

    def test_pgfplotstabletypeset_macro_vs_file(self):
        r = refs("\\pgfplotstabletypeset{\\t}\\pgfplotstabletypeset[col sep=comma]{data/r.csv}")
        assert [x.kind for x in r] == [TABLE_REF, PATH]


# ----------------------------------------------------------- dynamic / unsupported

class TestDynamic:
    @pytest.mark.parametrize("tex", [
        "\\foreach \\i in {1,2} {\\node {\\includegraphics{figs/icon\\i.png}};}",
        "\\includegraphics{\\figdir/logo.png}",
        "\\newcommand{\\logo}[1]{\\includegraphics{#1}}",
        "\\addplot table {\\jobname.dat};",
        "\\input{\\chapterfile}",
    ])
    def test_macro_or_parameter_in_path_is_dynamic(self, tex):
        assert one(tex).kind == DYNAMIC

    def test_dynamic_refs_have_no_candidates(self):
        assert one("\\includegraphics{\\figdir/a}").candidates == ()

    def test_macro_wrapping_includegraphics_is_not_followed(self):
        # \logo is defined to include a file, but uses of \logo are not expanded (documented gap).
        tex = "\\newcommand{\\logo}{\\includegraphics{figs/logo.png}}\n\\node {\\logo};"
        assert [r.target for r in refs(tex)] == ["figs/logo.png"]


class TestMalformed:
    def test_unclosed_argument_reported_not_dropped(self):
        r = one("\\includegraphics[width=2cm]{figs/logo.png")
        assert r.kind == MALFORMED

    def test_unclosed_option_reported(self):
        assert one("\\includegraphics[width=2cm").kind == MALFORMED

    def test_later_valid_commands_still_found(self):
        r = refs("\\includegraphics{a.png}\n\\input{b")
        assert [x.kind for x in r] == [PATH, MALFORMED]


# ----------------------------------------------------------------- graphicspath

class TestGraphicspath:
    def test_parse(self):
        assert find_graphicspath("\\graphicspath{{img/}{assets/}}") == ["img/", "assets/"]

    def test_last_declaration_wins_and_comments_ignored(self):
        tex = "\\graphicspath{{a/}}\n% \\graphicspath{{z/}}\n\\graphicspath{ {b/} {c/} }"
        assert find_graphicspath(tex) == ["b/", "c/"]

    def test_none(self):
        assert find_graphicspath("\\includegraphics{a}") == []


# ------------------------------------------------- Phase 2A regression tests

class TestPhase2ARegressions:
    def test_linebreak_before_command_name_is_not_a_command(self):
        # "\\" is a line break; "includegraphics" after it is plain text.
        assert refs("foo\\\\includegraphics{a.png}") == []
        assert refs("foo\\\\\\\\input{a}") == []          # four backslashes: still two breaks

    def test_odd_backslash_run_is_a_real_command(self):
        # "\\" + "\includegraphics": three backslashes = line break then the command.
        r = one("foo\\\\\\includegraphics{a.png}")
        assert r.target == "a.png"

    def test_real_command_after_linebreak_with_space(self):
        assert one("x\\\\ \\includegraphics{a.png}").target == "a.png"

    @pytest.mark.parametrize("tex", [
        "\\input\n{sections/plot}",
        "\\input\n\n  {sections/plot}",
        "\\input %note\n{sections/plot}",
        "\\input\r\n{sections/plot}",
    ])
    def test_braced_input_after_newline(self, tex):
        r = one(tex)
        assert (r.kind, r.target) == (PATH, "sections/plot") and r.note == ""

    def test_unbraced_input_must_stay_on_the_same_line(self):
        assert refs("\\input\nsections/plot.tex") == []
        assert one("\\input   sections/plot.tex").target == "sections/plot.tex"
