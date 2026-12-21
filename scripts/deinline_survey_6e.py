"""Phase 6E Part 4: static survey of DE-INLINING potential in the locally extracted archives (no implementation, no compilation).
    python scripts/deinline_survey_6e.py -> results/deinline/survey.json
De-inlining = turning content that is written INSIDE a figure into an external file plus a reference: (a) inline pgfplots data
(`\\addplot ... coordinates {...}` or an inline `table{...}`) -> CSV + `table{file}`; (b) prose-like node text or tabular content -> a typeset
file read by the figure; (c) definitions made inside the figure or its own file (/.style, \\definecolor, \\tikzset, \\newcommand) -> a separate
.sty/.tex file. Counts distinct figures (whitespace/comment-normalised) per source group; every count is heuristic."""
import hashlib, json, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from figdeps.detector import _read_group, _Unclosed, mask_non_code  # noqa: E402
from figdeps.manifest import _find_figures  # noqa: E402

GROUPS = {"phase6a_archives (4 TikZ-ML papers + Maneage)": "inventory_work", "stage1 (random strata, 20 archives)": "stage1_work", "stage1b (known-TikZ pool, 20 archives)": "stage1b_work"}
COORD = re.compile(r"\\addplot\+?\s*(?:\[[^\]]*\])?[^;{]*?coordinates\s*\{")
TABLE = re.compile(r"\btable\s*(?:\[[^\]]*\])?\s*\{")
NODE = re.compile(r"\\node\b[^;{]*\{")
DEFN = re.compile(r"/\.style|/\.append style|\\definecolor|\\tikzset|\\tikzstyle|\\newcommand|\\def\\|\\colorlet")
AXIS = re.compile(r"\\begin\s*\{(?:axis|semilogyaxis|semilogxaxis|loglogaxis|groupplot)\}")


def analyse(code: str) -> dict:
    inline_table = False
    for m in TABLE.finditer(code):
        try:
            body, _ = _read_group(code, m.end() - 1, "{")
        except _Unclosed:
            continue
        if ("\n" in body.strip() or "\\\\" in body) and re.search(r"[-\d.]+\s+[-\d.]+", body):
            inline_table = True
    prose = tab = False
    for m in NODE.finditer(code):
        try:
            body, _ = _read_group(code, m.end() - 1, "{")
        except _Unclosed:
            continue
        words = re.findall(r"[A-Za-z]{3,}", re.sub(r"\$[^$]*\$", " ", body))
        if len(body) >= 100 and len(words) >= 15:
            prose = True
        if re.search(r"\\begin\s*\{tabular", body):
            tab = True
    return {"axis": bool(AXIS.search(code)), "inline_coordinates": bool(COORD.search(code)), "inline_table": inline_table, "prose_node": prose,
            "tabular_in_node": tab, "local_definitions": bool(DEFN.search(code))}


out, tot = {}, {}
for label, d in GROUPS.items():
    seen, cnt = set(), {k: 0 for k in ("distinct_figures", "with_axis", "inline_coordinates", "inline_table", "inline_data_any", "prose_node", "tabular_in_node", "local_definitions")}
    for arch in sorted((ROOT / "data" / d).iterdir()):
        for p in arch.rglob("*"):
            if not (p.is_file() and p.suffix.lower() in (".tex", ".tikz", ".pgf")):
                continue
            t = p.read_bytes().decode("utf-8", "replace")
            m = mask_non_code(t)
            for env, a, b, st in _find_figures(m):
                h = hashlib.sha256(re.sub(r"\s+", "", m[a:b]).encode()).hexdigest()
                if h in seen or st != "ok":
                    continue
                seen.add(h)
                r = analyse(m[a:b])
                cnt["distinct_figures"] += 1
                cnt["with_axis"] += r["axis"]
                cnt["inline_coordinates"] += r["inline_coordinates"]
                cnt["inline_table"] += r["inline_table"]
                cnt["inline_data_any"] += r["inline_coordinates"] or r["inline_table"]
                cnt["prose_node"] += r["prose_node"]
                cnt["tabular_in_node"] += r["tabular_in_node"]
                cnt["local_definitions"] += r["local_definitions"]
    out[label] = cnt
out["_note"] = "heuristic counts of distinct TikZ environments (including those inside macros/math/examples); no implementation, no compilation; groups overlap in no archive"
(ROOT / "results" / "deinline").mkdir(parents=True, exist_ok=True)
(ROOT / "results" / "deinline" / "survey.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
print(json.dumps(out, indent=1))
