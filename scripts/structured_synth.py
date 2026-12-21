"""Phase 4A: SYNTHETIC structured-data feasibility experiment (not a real arXiv sample, not an LLM evaluation).

    python scripts/structured_synth.py

One original, hand-written PGFPlots figure reads an external CSV (`data/values.csv`). Three conditions, each in a
fresh work dir, same pinned image/sandbox as Phase 3A (helpers imported from compile_clima.py), identical case.tex:
  c1_original    : data/values.csv = ORIGINAL
  c2_missing_csv : data/values.csv absent
  c3_modified    : data/values.csv = MODIFIED (same rows/x, deliberately different y)
Verification of c3 (and c1) is two-fold: (a) the value labels printed by the figure are extracted from the PDF with
Ghostscript txtwrite and compared with the CSV; (b) red marker positions are measured in the rendered PNG and compared
with the vertical mapping calibrated on c1 (axis limits are fixed, so the mapping must be identical).
Output: results/case_studies/structured_data_synthetic/.
"""

from __future__ import annotations

import json
import re
import shutil
import struct
import sys
import zlib
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import compile_clima as cc  # noqa: E402

OUT = cc.CASE / "structured_data_synthetic"
WORK = cc.ROOT / "data" / "pilot_work" / "structured_synth"
X = [1, 2, 3, 4, 5, 6]
ORIGINAL = [12, 35, 28, 61, 47, 83]
MODIFIED = [74, 19, 56, 13, 91, 38]  # none is a multiple of 20 or in 0..6 (axis ticks), none equals an original value
YTICKS = [0, 20, 40, 60, 80, 100]
MAX_PASSES = 3
RERUN = re.compile(r"Label\(s\) may have changed|Rerun to get")

CASE_TEX = r"""% SYNTHETIC FIGURE for a structured-data feasibility test: original, not from arXiv. Reads data/values.csv.
\documentclass{article}
\usepackage{pgfplots}
\pgfplotsset{compat=1.18}
\pagestyle{empty}
\begin{document}
\noindent
\begin{tikzpicture}
  \begin{axis}[width=8cm, height=6cm, xmin=0, xmax=7, ymin=0, ymax=100,
      xtick={1,...,6}, ytick={0,20,...,100}, xlabel={Sample}, ylabel={Value},
      only marks, mark=*, mark options={fill=red, draw=red}, mark size=2.5pt,
      nodes near coords, every node near coord/.append style={font=\footnotesize, black}]
    \addplot[red] table[col sep=comma, x=x, y=y] {data/values.csv};
  \end{axis}
\end{tikzpicture}
\end{document}
"""


def csv_text(ys: list[int]) -> str:
    return "x,y\n" + "".join(f"{x},{y}\n" for x, y in zip(X, ys))


# ----------------------------------------------------------------------------- minimal PNG reader (8-bit RGB)
def read_png_rgb(path: Path) -> tuple[int, int, list[bytearray]]:
    b = path.read_bytes()
    assert b[:8] == b"\x89PNG\r\n\x1a\n"
    pos, idat, w = 8, b"", 0
    while pos < len(b):
        n, typ = struct.unpack(">I4s", b[pos:pos + 8])
        data = b[pos + 8:pos + 8 + n]
        if typ == b"IHDR":
            w, h, depth, ctype, _, _, interlace = struct.unpack(">IIBBBBB", data)
            assert (depth, ctype, interlace) == (8, 2, 0), "unsupported PNG variant"
        elif typ == b"IDAT":
            idat += data
        pos += 12 + n
    raw, stride, rows, prev = zlib.decompress(idat), w * 3, [], bytearray(w * 3)
    for y in range(h):
        f, line = raw[y * (stride + 1)], bytearray(raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        if f == 1:
            for i in range(3, stride):
                line[i] = (line[i] + line[i - 3]) & 255
        elif f == 2:
            line = bytearray((a + p) & 255 for a, p in zip(line, prev))
        elif f == 3:
            for i in range(stride):
                line[i] = (line[i] + (((line[i - 3] if i >= 3 else 0) + prev[i]) >> 1)) & 255
        elif f == 4:
            for i in range(stride):
                a, c = (line[i - 3] if i >= 3 else 0), (prev[i - 3] if i >= 3 else 0)
                bb = prev[i]
                pa, pb, pc = abs(bb - c), abs(a - c), abs(a + bb - 2 * c)
                line[i] = (line[i] + (a if pa <= pb and pa <= pc else bb if pb <= pc else c)) & 255
        else:
            assert f == 0
        rows.append(line)
        prev = line
    return w, h, rows


def red_markers(png: Path) -> list[tuple[float, float]]:
    """Centroids (x, y) in pixels of groups of pure-red pixels, grouped by horizontal gaps."""
    _, _, rows = read_png_rgb(png)
    pts = [(x, y) for y, r in enumerate(rows)
           for x, (R, G, B) in enumerate(zip(r[0::3], r[1::3], r[2::3])) if R > 200 and G < 80 and B < 80]
    pts.sort()
    groups: list[list[tuple[int, int]]] = []
    for p in pts:
        if groups and p[0] - groups[-1][-1][0] <= 3:
            groups[-1].append(p)
        else:
            groups.append([p])
    return [(sum(x for x, _ in g) / len(g), sum(y for _, y in g) / len(g)) for g in groups]


def numbers(text: str) -> Counter:
    return Counter(float(t) for t in re.findall(r"-?\d+(?:\.\d+)?", text))


# ----------------------------------------------------------------------------- conditions
def run_condition(name: str, csv: str | None, wrapper: str) -> dict:
    work, out = WORK / name, OUT / name
    cc.fresh_dir(work), cc.fresh_dir(out)
    (work / "data").mkdir(parents=True)
    out.mkdir(parents=True)
    (work / "case.tex").write_text(wrapper, encoding="utf-8", newline="\n")
    if csv is not None:
        (work / "data" / "values.csv").write_text(csv, encoding="utf-8", newline="\n")
    shutil.copyfile(work / "case.tex", out / "case.tex")
    rec = {"condition": name, "csv_present": csv is not None, "case_tex_sha256": cc.sha(work / "case.tex"),
           "csv_sha256": cc.sha(work / "data" / "values.csv") if csv is not None else None, "passes": [], "docker_calls": []}
    for n in range(1, MAX_PASSES + 1):
        r = cc.docker_run(f"synth-{name}-pass{n}".replace("_", "-"), work, cc.PDFLATEX, rec["docker_calls"])
        (out / f"pass{n}.stdout.txt").write_text(r["stdout"] + ("\n--- stderr ---\n" + r["stderr"] if r["stderr"] else ""), encoding="utf-8")
        log = ""
        for src, dst in (("case.log", f"pass{n}.log"), ("case.fls", f"pass{n}.fls")):
            if (work / src).exists():
                shutil.copyfile(work / src, out / dst)
        if (work / "case.log").exists():
            log = (work / "case.log").read_text(encoding="utf-8", errors="replace")
        ok = r["exit_code"] == 0 and (work / "case.pdf").exists()
        ps = {"pass": n, "exit_code": r["exit_code"], "timed_out": r["timed_out"], "seconds": r["seconds"], "success": ok,
              "rerun_warning_present": bool(RERUN.search(log))}
        if log:
            ps["log_counts"] = cc.log_counts(out / f"pass{n}.log")
        if not ok:
            m = re.search(r"^(?:! .*|\S+:\d+: .*Error.*)$", log, re.M)
            ps["first_error"] = m.group(0).strip() if m else ""
            bad_setup = r["timed_out"] or r["exit_code"] in (125, 126, 127) or not log
            ps["classification"] = ("unrelated_setup_error" if bad_setup else
                                    "expected_missing_csv_failure" if re.search(r"values\.csv", log) and "Error" in log
                                    else "unrelated_tex_error")
        rec["passes"].append(ps)
        print(f"[synth] {name} pass {n}: exit={r['exit_code']}{' ' + ps.get('classification', '') if not ok else ''}", file=sys.stderr)
        if not ok or not ps["rerun_warning_present"]:
            break
    last = rec["passes"][-1]
    rec["compiled"] = last["success"]
    rec["failure_classification"] = last.get("classification")
    rec["total_seconds"] = round(sum(p["seconds"] for p in rec["passes"]), 2)
    if rec["compiled"]:
        shutil.copyfile(work / "case.pdf", out / "case.pdf")
        rec["pdf_sha256"] = cc.sha(out / "case.pdf")
        for dev, fname, extra in (("png16m", "case.png", ["-r150"]), ("txtwrite", "case.txt", [])):
            g = cc.docker_run(f"synth-{name}-{dev}".replace("_", "-"), work,
                              ["gs", "-dSAFER", "-dBATCH", "-dNOPAUSE", f"-sDEVICE={dev}", *extra, f"-sOutputFile={fname}", "case.pdf"],
                              rec["docker_calls"])
            if g["exit_code"] == 0 and (work / fname).exists():
                shutil.copyfile(work / fname, out / fname)
            else:
                rec.setdefault("render_failures", []).append(f"{dev}: {g['stderr'][:200]}")
        if (out / "case.png").exists():
            rec["png_sha256"] = cc.sha(out / "case.png")
    fls = out / f"pass{last['pass']}.fls"
    if fls.exists():
        s = cc.fls_summary(fls)
        rec["recorder"] = {"file": fls.name, "project_inputs": s["project_inputs"],
                           "csv_in_recorder": any(i.endswith("values.csv") for i in s["project_inputs"]),
                           "distribution_inputs_outside_texlive": s["distribution_inputs_outside_texlive"]}
    return rec


def check_values(rec: dict, expected: list[int], other: list[int]) -> dict:
    """(a) labels printed in the PDF vs the CSV."""
    txt = (OUT / rec["condition"] / "case.txt").read_text(encoding="utf-8", errors="replace")
    toks = numbers(txt)
    rest = toks - Counter(float(t) for t in X + YTICKS)  # remove axis tick labels
    exp = Counter(float(v) for v in expected)
    return {"tokens_found": sorted(toks.elements()), "non_tick_tokens": sorted(rest.elements()),
            "labels_match_csv": rest == exp,
            "no_values_from_other_dataset": all(float(v) not in rest for v in other)}


def main() -> int:
    wrapper = CASE_TEX
    cc.fresh_dir(OUT), cc.fresh_dir(WORK)
    OUT.mkdir(parents=True), (OUT / "data").mkdir()
    (OUT / "data" / "original_values.csv").write_text(csv_text(ORIGINAL), encoding="utf-8", newline="\n")
    (OUT / "data" / "modified_values.csv").write_text(csv_text(MODIFIED), encoding="utf-8", newline="\n")
    (OUT / "case.tex").write_text(wrapper, encoding="utf-8", newline="\n")
    insp = cc.subprocess.run(["docker", "image", "inspect", cc.IMAGE], capture_output=True, text=True)
    if insp.returncode != 0:
        print("[synth] pinned image not available locally; not pulling", file=sys.stderr)
        return 2

    c1 = run_condition("c1_original", csv_text(ORIGINAL), wrapper)
    c2 = run_condition("c2_missing_csv", None, wrapper)
    c3 = run_condition("c3_modified", csv_text(MODIFIED), wrapper)
    rows = [c1, c2, c3]

    # (a) printed labels
    if c1["compiled"]:
        c1["value_check"] = check_values(c1, ORIGINAL, MODIFIED)
    if c3["compiled"]:
        c3["value_check"] = check_values(c3, MODIFIED, ORIGINAL)

    # (b) marker geometry, calibrated on c1 (fixed axis limits => same mapping)
    geo: dict = {"method": "red marker centroids in the 150 dpi PNG; linear fit y_px = a + b*value on c1; c3 residuals vs that fit"}
    if c1.get("png_sha256") and c3.get("png_sha256"):
        m1, m3 = red_markers(OUT / "c1_original" / "case.png"), red_markers(OUT / "c3_modified" / "case.png")
        geo["markers_found"] = {"c1": len(m1), "c3": len(m3)}
        if len(m1) == len(m3) == len(X):
            n = len(X)
            mx, my = sum(ORIGINAL) / n, sum(p[1] for p in m1) / n
            b = sum((v - mx) * (p[1] - my) for v, p in zip(ORIGINAL, m1)) / sum((v - mx) ** 2 for v in ORIGINAL)
            a = my - b * mx
            fit1 = [abs(a + b * v - p[1]) for v, p in zip(ORIGINAL, m1)]
            pred3 = [a + b * v for v in MODIFIED]
            res3 = [abs(q - p[1]) for q, p in zip(pred3, m3)]
            geo.update({"slope_px_per_unit": round(b, 4), "intercept_px": round(a, 3),
                        "c1_fit_max_residual_px": round(max(fit1), 3), "c3_max_residual_px": round(max(res3), 3),
                        "c3_vs_original_prediction_max_px": round(max(abs((a + b * v) - p[1]) for v, p in zip(ORIGINAL, m3)), 3),
                        "x_positions_equal_px": all(abs(p[0] - q[0]) <= 1.0 for p, q in zip(m1, m3)),
                        "c3_marker_y_px": [round(p[1], 2) for p in m3], "c3_predicted_y_px": [round(q, 2) for q in pred3],
                        "tolerance_px": 1.5, "c3_matches_modified_values": max(res3) <= 1.5 and max(fit1) <= 1.5,
                        "c3_would_NOT_match_original_values": max(abs((a + b * v) - p[1]) for v, p in zip(ORIGINAL, m3)) > 5})
    summary = {
        "SYNTHETIC": True,
        "label": "Synthetic experiment: original hand-written figure and invented numbers. NOT a real arXiv sample and NOT an LLM evaluation.",
        "phase": "4A", "image": cc.IMAGE, "pdflatex": " ".join(cc.PDFLATEX), "max_passes": MAX_PASSES,
        "case_tex_sha256": cc.sha(OUT / "case.tex"), "identical_source_in_all_conditions": len({r["case_tex_sha256"] for r in rows}) == 1,
        "datasets": {"original": {"y": ORIGINAL, "sha256": cc.sha(OUT / "data" / "original_values.csv")},
                     "modified": {"y": MODIFIED, "sha256": cc.sha(OUT / "data" / "modified_values.csv")}},
        "conditions": rows, "geometry_check": geo,
        "png_differs_c1_vs_c3": bool(c1.get("png_sha256") and c3.get("png_sha256") and c1["png_sha256"] != c3["png_sha256"]),
    }
    summary["hypothesis_observed"] = bool(
        c1["compiled"] and c3["compiled"] and not c2["compiled"]
        and c2.get("failure_classification") == "expected_missing_csv_failure"
        and c1.get("value_check", {}).get("labels_match_csv") and c3.get("value_check", {}).get("labels_match_csv")
        and c3.get("value_check", {}).get("no_values_from_other_dataset")
        and geo.get("c3_matches_modified_values") and geo.get("c3_would_NOT_match_original_values")
        and summary["png_differs_c1_vs_c3"] and summary["identical_source_in_all_conditions"])
    (OUT / "comparison.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    def cellf(r, k, d="-"):
        return str(r.get(k, d))
    md = ["# Structured-data feasibility (Phase 4A): SYNTHETIC", "", f"**{summary['label']}**", "",
          f"Image `{cc.IMAGE}`; `{summary['pdflatex']}`. Source `case.tex` sha256 `{summary['case_tex_sha256'][:12]}` is identical in all "
          f"conditions: `{summary['identical_source_in_all_conditions']}`.", "",
          f"- original y = {ORIGINAL}", f"- modified y = {MODIFIED}", "",
          "| | c1_original | c2_missing_csv | c3_modified |", "|---|---|---|---|",
          "| CSV present | " + " | ".join("yes" if r["csv_present"] else "**no**" for r in rows) + " |",
          "| passes (exit) | " + " | ".join(f"{len(r['passes'])} ({', '.join(str(p['exit_code']) for p in r['passes'])})" for r in rows) + " |",
          "| compiled | " + " | ".join("yes" if r["compiled"] else "**no**" for r in rows) + " |",
          "| outcome class | " + " | ".join(r.get("failure_classification") or "success" for r in rows) + " |",
          "| first error | " + " | ".join(f"`{r['passes'][-1].get('first_error', '')}`" if not r["compiled"] else "-" for r in rows) + " |",
          "| runtime (s) | " + " | ".join(str(r["total_seconds"]) for r in rows) + " |",
          "| CSV opened (recorder) | " + " | ".join(str(r.get("recorder", {}).get("csv_in_recorder", "n/a")) for r in rows) + " |",
          "| labels in PDF == CSV | " + " | ".join(str(r.get("value_check", {}).get("labels_match_csv", "n/a")) for r in rows) + " |",
          "| PNG sha256 (12) | " + " | ".join(cellf(r, "png_sha256")[:12] for r in rows) + " |", "",
          "Geometry check (marker pixels vs mapping calibrated on c1):", "", "```json", json.dumps(geo, indent=2), "```", "",
          f"- PNG c1 != c3: `{summary['png_differs_c1_vs_c3']}`",
          f"- hypothesis (c1 ok, c2 fails on values.csv, c3 ok with labels AND marker positions following the modified data): "
          f"`{summary['hypothesis_observed']}`", ""]
    (OUT / "comparison.md").write_text("\n".join(md), encoding="utf-8")
    (OUT / "README.md").write_text(
        "# SYNTHETIC structured-data experiment\n\nEverything here is synthetic: an original hand-written PGFPlots figure and invented "
        "numbers. It is not a real arXiv sample and not an LLM evaluation. Regenerate with `python scripts/structured_synth.py`.\n\n"
        "- `case.tex`: the single source, identical in all conditions (reads `data/values.csv`)\n"
        "- `data/original_values.csv`, `data/modified_values.csv`: the two datasets (staged as `data/values.csv`)\n"
        "- `c1_original/`, `c2_missing_csv/`, `c3_modified/`: logs, recorder files, PDF/PNG/text, `condition.json`\n"
        "- `comparison.md/json`: results\n", encoding="utf-8")
    print(f"[synth] wrote {OUT}; hypothesis_observed={summary['hypothesis_observed']}", file=sys.stderr)
    return 0 if summary["hypothesis_observed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
