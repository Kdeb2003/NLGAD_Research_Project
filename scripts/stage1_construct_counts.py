"""Phase 6C: per-archive counts of asset-related constructs in the Stage 1 archives (comments/verbatim masked), to see what the
TikZ-only detector cannot see. Writes results/stage1/archive_construct_counts.json. Counts only; no source text is stored."""
import json, re, sys
from collections import Counter
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from figdeps.detector import mask_non_code  # noqa: E402
W = ROOT / "data" / (sys.argv[1] if len(sys.argv) > 1 else "stage1_work")   # Phase 6E: optional work dir and output file
OUTF = ROOT / "results" / (sys.argv[2] if len(sys.argv) > 2 else "stage1/archive_construct_counts.json")
out = {}
for d in sorted(W.iterdir()):
    c = Counter()
    for p in d.rglob("*"):
        if p.is_file() and p.suffix.lower() in (".tex", ".sty", ".tikz", ".pgf"):
            m = mask_non_code(p.read_bytes().decode("utf-8", "replace"))
            c["tikz_environments"] += len(re.findall(r"\\begin\s*\{(?:tikzpicture|tikzcd|circuitikz)\}", m))
            c["inline_tikz_command"] += len(re.findall(r"\\tikz(?![A-Za-z@])", m))
            c["includegraphics_calls"] += len(re.findall(r"\\includegraphics", m))
            c["pgfplots_axis_environments"] += len(re.findall(r"\\begin\s*\{(?:axis|semilogyaxis|semilogxaxis|loglogaxis|groupplot)\}", m))
            c["table_reading_commands"] += len(re.findall(r"\\pgfplotstableread|\\addplot[^;]*\btable\b|\\csvreader", m))
            c["input_of_tikz_or_pgf_file"] += len(re.findall(r"\\(?:input|include|includestandalone)\s*\{[^}]*(?:tikz|pgf)[^}]*\}", m))
    out[d.name] = dict(c)
tot = Counter()
for v in out.values():
    for k, n in v.items():
        tot[k] += n
summary = {"archives": len(out), "archives_with_includegraphics": sum(1 for v in out.values() if v.get("includegraphics_calls")),
           "archives_with_tikz_environment": sum(1 for v in out.values() if v.get("tikz_environments")),
           "archives_with_pgfplots_or_table_reading": sum(1 for v in out.values() if v.get("pgfplots_axis_environments") or v.get("table_reading_commands")),
           "totals": dict(tot)}
OUTF.write_text(json.dumps({"summary": summary, "per_archive": out}, indent=1) + "\n", encoding="utf-8")
print(json.dumps(summary))
