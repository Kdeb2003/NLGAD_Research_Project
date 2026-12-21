"""Phase 6C: apply figdeps.enhance.classify_files / container_kind to the five Phase 6A archives (data/inventory_work), to
show the effect of the author/sample rule where examples are known to dominate. Writes results/stage1/classifier_on_phase6a_archives.json."""
import csv, json, sys
from collections import Counter
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from figdeps.enhance import classify_files, container_kind  # noqa: E402

figs = list(csv.DictReader(open(ROOT / "results" / "inventory" / "figures.csv", encoding="utf-8")))
out = {}
for aid in sorted({f["archive_id"] for f in figs}):
    root = ROOT / "data" / "inventory_work" / aid
    texts = {p.relative_to(root).as_posix(): p.read_bytes().decode("utf-8", "replace") for p in root.rglob("*")
             if p.is_file() and p.suffix.lower() in (".tex", ".sty", ".cls", ".pgf", ".tikz")}
    k = classify_files(texts)
    fs = [f for f in figs if f["archive_id"] == aid]
    out[aid] = {"figures": len(fs), "by_kind": dict(Counter(k[f["source_path"]]["kind"] for f in fs)),
                "by_container": dict(Counter(container_kind(texts[f["source_path"]], int(f["line_start"]), int(f["line_end"])) for f in fs))}
tot = Counter()
for v in out.values():
    tot.update(v["by_kind"])
out["_total_by_kind"] = dict(tot)
(ROOT / "results" / "stage1" / "classifier_on_phase6a_archives.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
print(json.dumps(out, indent=1))
