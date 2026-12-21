"""Phase 6E Part 3: measure the picture block (the three panels plus overlay, i.e. everything above the caption) in the 150 dpi
renders of the original wrapper, the geometry harness and the minimal wrapper; compares sizes/positions in pixels.
    python scripts/measure_virasoro_geometry.py   -> results/real_world/virasoro_geometry_comparison.json
The picture block = the first group of non-white rows (rows separated by >= 25 white rows from the next group, which is the caption).
Reports geometry only: it does NOT test fidelity to the published figure."""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import structured_synth as ss  # noqa: E402

def block(png: Path):
    w, h, rows_px = ss.read_png_rgb(png)
    nonwhite = lambda row: [x for x in range(w) if row[3 * x] != 255 or row[3 * x + 1] != 255 or row[3 * x + 2] != 255]
    rows = [y for y in range(h) if nonwhite(rows_px[y])]
    groups, cur = [], [rows[0]]
    for y in rows[1:]:
        if y - cur[-1] > 25:
            groups.append(cur); cur = [y]
        else:
            cur.append(y)
    groups.append(cur)
    g = groups[0]
    xs = [x for y in range(g[0], g[-1] + 1) for x in nonwhite(rows_px[y])]
    return {"page_px": [w, h], "picture_rows": [g[0], g[-1]], "picture_cols": [min(xs), max(xs)],
            "picture_size_px": [max(xs) - min(xs) + 1, g[-1] - g[0] + 1], "n_row_groups": len(groups)}

out = {m: block(ROOT / "results" / "real_world" / m / "case.png") for m in ("virasoro_fig10", "virasoro_fig10_harness", "virasoro_fig10_minimal")}
ref = out["virasoro_fig10"]["picture_size_px"]
for m, v in out.items():
    v["size_difference_vs_original_px"] = [v["picture_size_px"][0] - ref[0], v["picture_size_px"][1] - ref[1]]
    v["offset_vs_original_px"] = [v["picture_cols"][0] - out["virasoro_fig10"]["picture_cols"][0], v["picture_rows"][0] - out["virasoro_fig10"]["picture_rows"][0]]
out["_note"] = "geometry of the rendered picture block only; 150 dpi PNG; not a fidelity test against the published figure"
(ROOT / "results" / "real_world" / "virasoro_geometry_comparison.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
print(json.dumps({k: v for k, v in out.items() if k != "_note"}, indent=1))
