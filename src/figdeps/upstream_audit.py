"""Reproducible checks of how upstream TikZilla handles external dependencies.

The upstream modules cannot be imported here (they need TexSoup, datasets,
nltk, POSIX-only signal.SIGALRM, ...), and we do not modify them. Instead we
parse the upstream files with `ast`, take the *verbatim source* of a few small,
self-contained functions and constants, and execute those in an explicit
namespace. Where a function depends on something unavailable, the stub is
named here and in the report.

Everything this module reports is derived from the upstream checkout given
by the caller; the commit SHA is recorded with every result.
"""

from __future__ import annotations

import ast
import builtins
import gzip
import io
import os
import re
import subprocess
import tarfile
import tempfile
from pathlib import Path

PINNED_SHA = "edd9eaabf34f80c28304f44c0390d43e9532feba"
FINDER = "DaTikZ-V4/arxiv_github_tikz_finder.py"
EXTRACTOR = "DaTikZ-V4/ArXiv/extractor_monthly_post_2021.py"

_CASE_RE = re.compile(r"^%% CASE (\S+): (.*)$", re.MULTILINE)


# ---------------------------------------------------------------------------
# Loading upstream code without importing it
# ---------------------------------------------------------------------------

def upstream_sha(upstream_dir: str | os.PathLike) -> str | None:
    try:
        return subprocess.run(["git", "-C", str(upstream_dir), "rev-parse", "HEAD"],
                              capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def _parse(path: Path) -> tuple[ast.Module, str]:
    src = path.read_text(encoding="utf-8")
    return ast.parse(src, filename=str(path)), src


def load_constants(path: Path, names: set[str]) -> dict:
    tree, _ = _parse(path)
    out = {}
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name) and t.id in names:
                    out[t.id] = ast.literal_eval(node.value)
    missing = names - out.keys()
    if missing:
        raise KeyError(f"constants not found in {path}: {sorted(missing)}")
    return out


def load_functions(path: Path, names: set[str], namespace: dict) -> dict:
    """Exec the verbatim source of top-level functions `names` into `namespace`."""
    tree, src = _parse(path)
    found = set()
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in names:
            seg = ast.get_source_segment(src, node)
            exec(compile(seg, f"{path}::{node.name}", "exec"), namespace)
            found.add(node.name)
    missing = names - found
    if missing:
        raise KeyError(f"functions not found in {path}: {sorted(missing)}")
    return namespace


def undefined_globals(path: Path) -> list[tuple[str, int]]:
    """Names read somewhere in the module but never bound anywhere in it
    (and not builtins). Cheap static check; returns (name, line)."""
    tree, _ = _parse(path)
    bound = set(dir(builtins))
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
            bound.add(node.id)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            bound.add(node.name)
        elif isinstance(node, ast.arg):
            bound.add(node.arg)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            for a in node.names:
                bound.add((a.asname or a.name).split(".")[0])
        elif isinstance(node, ast.ExceptHandler) and node.name:
            bound.add(node.name)
    return sorted({(n.id, n.lineno) for n in ast.walk(tree)
                   if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load) and n.id not in bound},
                  key=lambda x: x[1])


# ---------------------------------------------------------------------------
# Check 1: REM_EXT removal (finder lines 24-32, 275-278, 310-312)
# ---------------------------------------------------------------------------

def load_rem_ext(upstream_dir: Path) -> dict:
    finder = upstream_dir / FINDER
    consts = load_constants(finder, {"EXTERNAL_DEPENDENCY_PATTERNS", "SAME_ENV", "REM_EXT",
                                     "OTHER_IMG", "TEXT_MENTION"})
    ns = {"sub": re.sub, "MULTILINE": re.MULTILINE, **consts}
    load_functions(finder, {"remove_external_dependencies", "remove_empty_lines", "replace_graphics"}, ns)
    return ns


def upstream_strip(code: str, ns: dict) -> str:
    """What build_tikz_document does to the TikZ body when SAME_ENV and REM_EXT
    are True (finder L310-312): remove_external_dependencies, then remove_empty_lines."""
    return ns["remove_empty_lines"](ns["remove_external_dependencies"](code))


def load_cases(path: Path) -> list[dict]:
    text = path.read_text(encoding="utf-8")
    heads = list(_CASE_RE.finditer(text))
    cases = []
    for k, h in enumerate(heads):
        end = heads[k + 1].start() if k + 1 < len(heads) else len(text)
        cases.append({"id": h.group(1), "description": h.group(2).strip(),
                      "code": text[h.end():end].strip("\n")})
    return cases


def audit_rem_ext(upstream_dir: Path, cases_path: Path) -> list[dict]:
    from .detector import detect_references  # local import keeps module importable alone
    ns = load_rem_ext(upstream_dir)
    rows = []
    for case in load_cases(cases_path):
        code = case["code"]
        after = upstream_strip(code, ns)
        baseline = ns["remove_empty_lines"](code)
        refs = []
        for r in detect_references(code):
            span = code[r.start:r.end]
            refs.append({"command": r.command, "target": r.target, "kind": r.kind,
                         "span": span, "span_survives_upstream": span in after})
        rows.append({**case, "upstream_output": after,
                     "upstream_changed": after != baseline, "figdeps_references": refs})
    return rows


# ---------------------------------------------------------------------------
# Check 2: where preamble definitions end up (finder extract_preamble, L66-91, L299-307)
# ---------------------------------------------------------------------------

class _TexSoupUnavailable(Exception):
    pass


def _texsoup_stub(*_a, **_k):
    raise _TexSoupUnavailable("TexSoup stubbed: forces extract_preamble's splitlines() fallback")


def _check_output_stub(*_a, **_k):
    raise FileNotFoundError("kpsewhich stubbed: list_texlive_classes() returns []")


def _load_demacro(upstream_dir: Path):
    """Import upstream DaTikZ-V4/ArXiv/demacro.py (stdlib-only) from its file, unmodified."""
    import importlib.util
    import sys
    spec = importlib.util.spec_from_file_location("tikzilla_demacro",
                                                  upstream_dir / "DaTikZ-V4" / "ArXiv" / "demacro.py")
    mod = importlib.util.module_from_spec(spec)
    # Do not leave __pycache__ inside the upstream checkout (keeps it pristine).
    old, sys.dont_write_bytecode = sys.dont_write_bytecode, True
    try:
        spec.loader.exec_module(mod)
    finally:
        sys.dont_write_bytecode = old
    return mod


def audit_preamble(upstream_dir: Path, tex_path: Path) -> dict:
    finder = upstream_dir / FINDER
    demacro = _load_demacro(upstream_dir)
    ns = {"TexSoup": _texsoup_stub, "check_output": _check_output_stub,
          "CalledProcessError": subprocess.CalledProcessError, "os": os,
          "TexDemacro": demacro.TexDemacro, "DemacroError": demacro.Error,
          "finditer": re.finditer, "search": re.search, "MULTILINE": re.MULTILINE}
    load_functions(finder, {"extract_preamble", "list_texlive_classes", "expand_macros",
                            "extract_color_definitions"}, ns)
    tex = tex_path.read_text(encoding="utf-8")
    imports, macros = ns["extract_preamble"](tex)
    imp_lines = [l.strip() for l in imports.splitlines()]
    mac_lines = [l.strip() for l in macros.splitlines()]

    # What build_tikz_document would re-add (finder L313-318), on the fixture's TikZ body.
    body = tex.partition(r"\begin{document}")[2].partition(r"\end{document}")[0]
    excluded = [l.strip() for l in tex.partition(r"\begin{document}")[0].splitlines()
                if l.strip().startswith((r"\new", r"\renew"))]
    cwd = os.getcwd()
    with tempfile.TemporaryDirectory() as tmp:  # contain any files demacro might write
        os.chdir(tmp)
        try:
            used_macros = ns["expand_macros"](macros, body, expand=False)
            # Control: same call with the excluded \newcommand lines put back.
            control = ns["expand_macros"](macros + "\n" + "\n".join(excluded), body, expand=False)
        finally:
            os.chdir(cwd)
    colors = ns["extract_color_definitions"](macros, body)

    # Re-implementation (not exec) of the clean_imports filter in build_tikz_document,
    # finder L301-307, which cannot be executed in isolation.
    allowed = (r"\usepackage", r"\usetikzlibrary", r"\tikzset", r"\tikzstyle", r"\newcommand", r"\def")

    preamble = tex.partition(r"\begin{document}")[0]
    trace = []
    for line in (l.strip() for l in preamble.splitlines()):
        if not line or line.startswith("%"):
            continue
        if line in imp_lines:
            if line.startswith(r"\documentclass"):
                fate = "replaced by \\documentclass[tikz]{standalone} (L300, L304-305)"
            elif line.startswith(allowed):
                fate = "kept in rebuilt preamble"
            else:
                fate = "DROPPED: in imports but filtered out by clean_imports prefix list (L306)"
        elif line in mac_lines:
            if line in colors:
                fate = "re-added by extract_color_definitions (colour used in TikZ code, L313-315)"
            elif line in used_macros:
                fate = "re-added by expand_macros(expand=False) (L316-318)"
            else:
                fate = "DROPPED: in macros, but neither expand_macros nor extract_color_definitions returns it"
        else:
            fate = "DROPPED: excluded in extract_preamble (starts with \\new/\\renew, L69, L81-82)"
        trace.append({"line": line, "fate": fate})
    return {"imports": imp_lines, "macros": mac_lines, "trace": trace,
            "expand_macros_output": used_macros, "color_definitions_output": colors,
            "control_expand_macros_with_newcommands_restored": control,
            "stubs": ["TexSoup -> raises (splitlines fallback, L73-75)",
                      "check_output -> FileNotFoundError (list_texlive_classes returns [])",
                      "demacro.py imported unmodified from the upstream checkout"]}


# ---------------------------------------------------------------------------
# Check 3: arXiv e-print formats vs safe_extract_tarball (extractor L86-94)
# ---------------------------------------------------------------------------

_SYNTH_TEX = b"% SYNTHETIC\n\\documentclass{article}\\begin{document}\\begin{tikzpicture}\\end{tikzpicture}\\end{document}\n"


def _make_targz() -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        info = tarfile.TarInfo("main.tex")
        info.size = len(_SYNTH_TEX)
        tar.addfile(info, io.BytesIO(_SYNTH_TEX))
    return buf.getvalue()


def audit_tarball_formats(upstream_dir: Path) -> list[dict]:
    ns = {"tarfile": tarfile, "io": io}
    load_functions(upstream_dir / EXTRACTOR, {"safe_extract_tarball"}, ns)
    samples = {
        "gzipped tar (multi-file submission)": _make_targz(),
        "gzipped single .tex (single-file submission)": gzip.compress(_SYNTH_TEX),
    }
    rows = []
    for label, data in samples.items():
        with tempfile.TemporaryDirectory() as tmp:
            ok = ns["safe_extract_tarball"](data, tmp, "synthetic")
            files = sorted(str(p.relative_to(tmp)) for p in Path(tmp).rglob("*") if p.is_file())
        rows.append({"input": label, "safe_extract_tarball_returned": ok, "extracted_files": files})
    return rows


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------

def run_all(upstream_dir: Path, fixtures_dir: Path) -> dict:
    sha = upstream_sha(upstream_dir)
    return {
        "upstream_dir": str(upstream_dir),
        "upstream_sha": sha,
        "pinned_sha": PINNED_SHA,
        "sha_matches_pin": sha == PINNED_SHA,
        "finder_flags": load_constants(upstream_dir / FINDER,
                                       {"SAME_ENV", "REM_EXT", "OTHER_IMG", "TEXT_MENTION"}),
        "rem_ext_patterns": load_constants(upstream_dir / FINDER, {"EXTERNAL_DEPENDENCY_PATTERNS"})
        ["EXTERNAL_DEPENDENCY_PATTERNS"],
        "rem_ext_cases": audit_rem_ext(upstream_dir, fixtures_dir / "rem_ext_cases.tex"),
        "preamble": audit_preamble(upstream_dir, fixtures_dir / "preamble_case.tex"),
        "tarball_formats": audit_tarball_formats(upstream_dir),
        "extractor_undefined_globals": undefined_globals(upstream_dir / EXTRACTOR),
        "finder_undefined_globals": undefined_globals(upstream_dir / FINDER),
    }


def render_markdown(r: dict) -> str:
    L = ["# Upstream TikZilla dependency audit (generated)", "",
         "Generated by `python scripts/audit_upstream.py`. Inputs are SYNTHETIC fixtures from "
         "`tests/fixtures/synthetic/`; no arXiv data was used. Do not edit by hand.", "",
         f"- Upstream SHA: `{r['upstream_sha']}` (pinned `{r['pinned_sha']}`, match: {r['sha_matches_pin']})",
         f"- Finder flags: `{r['finder_flags']}`", "",
         "## 1. REM_EXT removal on synthetic TikZ snippets", "",
         "Upstream functions executed verbatim: `remove_external_dependencies`, `remove_empty_lines`.", "",
         "| case | upstream changed code? | figdeps refs (kind) | ref text survives upstream? |",
         "|---|---|---|---|"]
    for c in r["rem_ext_cases"]:
        refs = c["figdeps_references"]
        kinds = "; ".join(f"`{x['command']}` ({x['kind']})" for x in refs) or "none"
        surv = "; ".join("yes" if x["span_survives_upstream"] else "no" for x in refs) or "-"
        L.append(f"| `{c['id']}` | {'yes' if c['upstream_changed'] else 'no'} | {kinds} | {surv} |")
    L += ["", "### Upstream output per case", ""]
    for c in r["rem_ext_cases"]:
        L += [f"**{c['id']}**: {c['description']}", "", "```latex", c["code"], "```", "after REM_EXT:",
              "```latex", c["upstream_output"] or "(empty)", "```", ""]
    L += ["## 2. Preamble definitions (extract_preamble + clean_imports filter)", "",
          "Stubs: " + "; ".join(r["preamble"]["stubs"]), "", "| preamble line | fate |", "|---|---|"]
    for t in r["preamble"]["trace"]:
        L.append(f"| `{t['line']}` | {t['fate']} |")
    p = r["preamble"]
    L += ["", "`expand_macros(macros, body, expand=False)` returned:", "", "```latex",
          p["expand_macros_output"] or "(empty string)", "```", "",
          "Control, same call with the excluded `\\newcommand` lines appended to `macros`:", "",
          "```latex", p["control_expand_macros_with_newcommands_restored"] or "(empty string)", "```"]
    L += ["", "## 3. arXiv e-print formats vs `safe_extract_tarball`", "",
          "| input | returned | extracted files |", "|---|---|---|"]
    for t in r["tarball_formats"]:
        L.append(f"| {t['input']} | {t['safe_extract_tarball_returned']} | {t['extracted_files']} |")
    L += ["", "## 4. Names read but never bound (static check)", "",
          f"- `{EXTRACTOR}`: {r['extractor_undefined_globals']}",
          f"- `{FINDER}`: {r['finder_undefined_globals']}", ""]
    return "\n".join(L)
