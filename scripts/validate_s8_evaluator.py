"""Validate the S8 evaluator (scripts/evaluate_synthetic_s8.py) BEFORE any candidate is scored.

    python scripts/validate_s8_evaluator.py

Inputs: the reference (render, PDF, source), the frozen reference calibration JSON, and the pre-registered synthetic negative controls built by
scripts/build_s8_negative_controls.py. No candidate artifact, run directory, evaluation package or private mapping is read.

Checks
  A. frozen inputs: protocol, calibration script, calibration JSON, pre-registered spec (hash == controls_spec.sha256).
  B. reference: all 7 subcriteria + S8 = PASS, and the evaluator's evidence reproduces the numbers frozen in the calibration JSON.
  C. determinism: two evaluations of the reference give identical output.
  D. every control: evaluator verdict (S8.1-S8.7 and S8) compared with the PRE-REGISTERED expectation; mismatches are reported, never adjusted.
  E. discrimination: reference S8 PASS vs control S8 (and the targeted subcriteria).
  F. coverage: which verdict values were observed for each subcriterion.
Outputs: benchmark/pilot/evaluator_validation/{validation_results.json, validation_report.md, controls/<id>/{case.xml,s8_result.json}, reference_result/}
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import evaluate_synthetic_s8 as ev  # noqa: E402  (verifies the frozen protocol hash on import)

ROOT = ev.ROOT
VAL = ROOT / "benchmark" / "pilot" / "evaluator_validation"
REF = ROOT / "benchmark" / "pilot" / "reference" / "synthetic_csv"
CAL_JSON = ROOT / "benchmark" / "pilot" / "protocols" / "synthetic_csv_S8_reference_calibration_v1.json"
CAL_JSON_SHA = "1bce51102b59fa88fbf63e552e630d0aefaf7b10d348d4785b000e73c315c850"
SUBS = ev.SUBS
KEYS = SUBS + ["S8"]


def sha(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def verdicts(res: dict) -> dict:
    return {**{s: res["subcriteria"][s]["verdict"] for s in SUBS}, "S8": res["S8"]["verdict"]}


def close(a, b, tol):
    return abs(a - b) <= tol


def reference_reproduction(res: dict, cal: dict) -> list:
    """Compare the evaluator's evidence with the numbers frozen in the calibration JSON (rounded there to 2-3 decimals)."""
    chk = []

    def add(name, ok, got, want):
        chk.append({"check": name, "ok": bool(ok), "evaluator": got, "calibration_json": want})
    sc, m = res["subcriteria"], res["measurements"]
    fr, cf = m["frame"], cal["frame"]
    for k in ("left", "right", "top", "bottom", "width_px", "height_px"):
        add(f"frame.{k}", close(fr[k], cf[k], 1e-9), fr[k], cf[k])
    for k, v in cal["range_edge_residuals_px"].items():
        add(f"S8.2 edge residual {k}", close(sc["S8.2"]["evidence"]["edge_residuals_px"][k], v, 0.0006), sc["S8.2"]["evidence"]["edge_residuals_px"][k], v)
    t = cal["tick_mark_runs_px"]
    x, y = sc["S8.3"]["evidence"]["x_marks"], sc["S8.3"]["evidence"]["y_marks"]
    add("S8.3 left-edge runs (kept + frame coincidences)", sorted(y["kept_run_centres"] + y["excluded_frame_coincidences"]) == sorted(t["left_edge_run_centres"]),
        sorted(y["kept_run_centres"] + y["excluded_frame_coincidences"]), t["left_edge_run_centres"])
    add("S8.3 bottom-edge runs (kept + frame coincidences)", sorted(x["kept_run_centres"] + x["excluded_frame_coincidences"]) == sorted(t["bottom_edge_run_centres"]),
        sorted(x["kept_run_centres"] + x["excluded_frame_coincidences"]), t["bottom_edge_run_centres"])
    add("S8.3 expected x positions", all(close(a, b, 0.006) for a, b in zip(x["expected_positions"], t["expected_x_positions"])), [round(v, 2) for v in x["expected_positions"]], t["expected_x_positions"])
    add("S8.3 expected y positions", all(close(a, b, 0.006) for a, b in zip(y["expected_positions"], sorted(t["expected_y_positions"])[1:-1])), [round(v, 2) for v in y["expected_positions"]], sorted(t["expected_y_positions"])[1:-1])
    add("S8.3 max tick deviation <= 0.54 px (protocol quote)", round(max(x["max_deviation_px"], y["max_deviation_px"]), 2) == 0.54, round(max(x["max_deviation_px"], y["max_deviation_px"]), 4), 0.54)
    segs = [(s["eligible_samples"], s["excluded_by_text_boxes"], s["inked"]) for s in sc["S8.5"]["evidence"]["segments"]]
    cseg = [(s["eligible_samples"], s["excluded_by_text_boxes"], s["inked"]) for s in cal["segment_coverage"]]
    add("S8.5 segment coverage (eligible, text-excluded, inked)", segs == cseg, segs, cseg)
    add("S8.6 hole pixels", sc["S8.6"]["evidence"]["hole_pixels"] == [mk["hole_pixels"] for mk in cal["markers"]], sc["S8.6"]["evidence"]["hole_pixels"], [mk["hole_pixels"] for mk in cal["markers"]])
    pts, cl = sc["S8.7"]["evidence"]["points"], cal["label_geometry"]
    add("S8.7 baselines", [p["matches"][0]["baseline_pt"] for p in pts] == [c["baseline_pt"] for c in cl], [p["matches"][0]["baseline_pt"] for p in pts], [c["baseline_pt"] for c in cl])
    add("S8.7 above margins (2 dp)", all(close(p["matches"][0]["above_margin_pt"], c["above_margin_pt"], 0.006) for p, c in zip(pts, cl)),
        [p["matches"][0]["above_margin_pt"] for p in pts], [c["above_margin_pt"] for c in cl])
    add("S8.7 horizontal margins (2 dp)", all(close(p["matches"][0]["horizontal_margin_pt"], c["horizontal_margin_pt"], 0.006) for p, c in zip(pts, cl)),
        [p["matches"][0]["horizontal_margin_pt"] for p in pts], [c["horizontal_margin_pt"] for c in cl])
    s4 = sc["S8.4"]["evidence"]
    add("S8.4 configured class", s4["configured"]["class"] == cal["configured_dimensions_reference_source"]["class"], s4["configured"]["class"], cal["configured_dimensions_reference_source"]["class"])
    add("S8.4 frame px", s4["frame_px"] == [cf["width_px"], cf["height_px"]], s4["frame_px"], [cf["width_px"], cf["height_px"]])
    add("S8.1 label strings", sc["S8.1"]["evidence"]["x_label_candidates"] == cal["strings"]["x_label_candidates"] and sc["S8.1"]["evidence"]["y_label_candidates"] == cal["strings"]["y_label_candidates"],
        [sc["S8.1"]["evidence"]["x_label_candidates"], sc["S8.1"]["evidence"]["y_label_candidates"]], [cal["strings"]["x_label_candidates"], cal["strings"]["y_label_candidates"]])
    add("S8.3 tick label sets", sc["S8.3"]["evidence"]["x_labels"] == sorted(float(v) for v in cal["strings"]["x_tick_labels"]) and sc["S8.3"]["evidence"]["y_labels"] == sorted(float(v) for v in cal["strings"]["y_tick_labels"]),
        [sc["S8.3"]["evidence"]["x_labels"], sc["S8.3"]["evidence"]["y_labels"]], [cal["strings"]["x_tick_labels"], cal["strings"]["y_tick_labels"]])
    add("markers (cx, cy)", all(close(a["cx"], b["cx"], 0.006) and close(a["cy"], b["cy"], 0.006) for a, b in zip(m["markers"], cal["markers"])), "6 markers", "6 markers")
    return chk


def write_report(out: dict) -> None:
    """Human-readable table generated from the machine-readable results (never edited by hand)."""
    ab = {"PASS": "P", "FAIL": "F", "UNRESOLVED": "U"}
    L = ["# S8 evaluator validation report (generated by scripts/validate_s8_evaluator.py; do not edit)", "",
         f"Protocol sha256 `{out['frozen_inputs']['protocol']['protocol_sha256']}`; evaluator sha256 `{out['frozen_inputs']['evaluator_script_sha256']}`; pre-registered spec sha256 `{out['frozen_inputs']['spec_sha256']}`.",
         "Scope: reference + SYNTHETIC negative controls derived from the reference source only. No candidate artifact was read.", "",
         "## Reference", "",
         "Verdicts: " + ", ".join(f"{k} {v}" for k, v in out["reference"]["verdicts"].items()),
         f"; evidence reproduces the frozen calibration numbers: {out['reference']['reproduces_calibration']['n_ok']}/{out['reference']['reproduces_calibration']['n_checks']}; deterministic (two runs identical): {out['reference']['deterministic_two_runs_identical']}.", "",
         "## Controls (P = PASS, F = FAIL, U = UNRESOLVED; observed / pre-registered; `*` = mismatch)", "",
         "| control | " + " | ".join(KEYS) + " | match |", "|---|" + "---|" * (len(KEYS) + 1)]
    for r in out["controls"]:
        if not r["compiled"]:
            L.append(f"| {r['id']} | " + " | ".join("n/a" for _ in KEYS) + " | NO |")
            continue
        cells = []
        for k in KEYS:
            o, e = ab[r["observed"][k]], ab[r["expected"][k]]
            cells.append(o if o == e else f"{o}/{e}*")
        L.append(f"| {r['id']} | " + " | ".join(cells) + f" | {'yes' if r['match'] else 'NO'} |")
    sm = out["summary"]
    L += ["", f"Controls matching the pre-registered verdicts: {sm['n_match_preregistered']}/{sm['n_controls']}. Mismatches: {sm['mismatched_controls'] or 'none'}.",
          f"S8 differs from the reference (PASS) for {len(sm['controls_distinguished_from_reference_at_S8'])}/{sm['n_controls']} controls; S8 = PASS for: {sm['controls_with_S8_PASS']} (ref_recompile is the unchanged reference; ylabel_rotated_down is a deliberate positive control).", "",
          "## Verdict values observed per criterion over all controls", ""]
    for k, v in sm["verdicts_observed_per_criterion_over_controls"].items():
        L.append(f"* {k}: " + ", ".join(f"{a}={b}" for a, b in sorted(v.items())))
    L += ["", "## Why each non-PASS verdict (observed reasons)", ""]
    for r in out["controls"]:
        if r["compiled"]:
            for k in SUBS:
                if r["observed"][k] != "PASS":
                    L.append(f"* `{r['id']}` {k} {r['observed'][k]}: {r['reasons'][k][:230]}")
    (VAL / "validation_report.md").write_text("\n".join(L) + "\n", encoding="utf-8", newline="\n")


def main() -> int:
    spec_path = VAL / "controls_spec.json"
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    spec_sha, want = sha(spec_path), (VAL / "controls_spec.sha256").read_text().split()[0]
    frozen = {"protocol": ev.FROZEN, "calibration_json_sha256": sha(CAL_JSON), "calibration_json_ok": sha(CAL_JSON) == CAL_JSON_SHA,
              "spec_sha256": spec_sha, "spec_preregistered_sha256": want, "spec_ok": spec_sha == want, "evaluator_script_sha256": sha(ROOT / "scripts" / "evaluate_synthetic_s8.py")}
    if not (frozen["calibration_json_ok"] and frozen["spec_ok"]):
        raise SystemExit(f"ABORT: frozen input mismatch {frozen}")
    cal = json.loads(CAL_JSON.read_text(encoding="utf-8"))
    out = {"validation_of": "scripts/evaluate_synthetic_s8.py", "protocol": ev.PROTOCOL_ID, "frozen_inputs": frozen,
           "scope": "reference + synthetic negative controls only; NO candidate artifact was read", "implementation_notes": ev.IMPLEMENTATION_NOTES}

    # --- B. reference
    rdir = VAL / "reference_result"
    rdir.mkdir(exist_ok=True)
    xml, note = ev.extract_xml(REF / "reference.pdf", "validate_reference")
    assert xml, note
    (rdir / "reference.xml").write_text(xml, encoding="utf-8", newline="\n")
    r1 = ev.evaluate(REF / "reference.png", REF / "reference.pdf", REF / "figure.tex", xml, "reference", "PASS", note)
    (rdir / "s8_result.json").write_text(json.dumps(r1, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    r2 = ev.evaluate(REF / "reference.png", REF / "reference.pdf", REF / "figure.tex", xml, "reference", "PASS", note)
    repro = reference_reproduction(r1, cal)
    out["reference"] = {"verdicts": verdicts(r1), "all_pass": all(v == "PASS" for v in verdicts(r1).values()),
                        "reproduces_calibration": {"n_checks": len(repro), "n_ok": sum(c["ok"] for c in repro), "checks": repro},
                        "deterministic_two_runs_identical": json.dumps(r1, sort_keys=True) == json.dumps(r2, sort_keys=True),
                        "result_file": "benchmark/pilot/evaluator_validation/reference_result/s8_result.json"}

    # --- D/E. controls
    rows, observed = [], {s: {} for s in KEYS}
    for c in spec["controls"]:
        d = VAL / "controls" / c["id"]
        b = json.loads((d / "build.json").read_text(encoding="utf-8"))
        if not b["compiled"]:
            rows.append({"id": c["id"], "compiled": False, "match": False, "note": "control failed to compile"})
            continue
        xml, note = ev.extract_xml(d / "case.pdf", "validate_" + c["id"])
        if xml:
            (d / "case.xml").write_text(xml, encoding="utf-8", newline="\n")
        res = ev.evaluate(d / "case.png", d / "case.pdf", d / "figure.tex", xml, c["id"], "PASS", note)
        (d / "s8_result.json").write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        got, want_ = verdicts(res), c["expected"]
        diffs = {k: {"expected": want_[k], "observed": got[k], "reason": (res["subcriteria"][k]["reason"] if k in res["subcriteria"] else None)} for k in KEYS if got[k] != want_[k]}
        for k in KEYS:
            observed[k][got[k]] = observed[k].get(got[k], 0) + 1
        rows.append({"id": c["id"], "title": c["title"], "targets": c["targets"], "compiled": True, "png_sha256": b["png_sha256"], "expected": want_, "observed": got,
                     "match": not diffs, "mismatches": diffs, "differs_from_reference_png": b["png_sha256"] != sha(REF / "reference.png"),
                     "reasons": {s: res["subcriteria"][s]["reason"] for s in SUBS}})
        print(f"[validate] {c['id']:26s} S8={got['S8']:10s} {'MATCH' if not diffs else 'MISMATCH ' + str(list(diffs))}", file=sys.stderr)
    out["controls"] = rows
    n_match = sum(1 for r in rows if r["match"])
    out["summary"] = {"n_controls": len(rows), "n_match_preregistered": n_match, "n_mismatch": len(rows) - n_match,
                      "mismatched_controls": [r["id"] for r in rows if not r["match"]],
                      "controls_distinguished_from_reference_at_S8": [r["id"] for r in rows if r["compiled"] and r["observed"]["S8"] != "PASS"],
                      "controls_with_S8_PASS": [r["id"] for r in rows if r["compiled"] and r["observed"]["S8"] == "PASS"],
                      "verdicts_observed_per_criterion_over_controls": observed}
    write_report(out)
    (VAL / "validation_results.json").write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"reference": out["reference"]["verdicts"], "reference_reproduction": f"{out['reference']['reproduces_calibration']['n_ok']}/{out['reference']['reproduces_calibration']['n_checks']}",
                      "deterministic": out["reference"]["deterministic_two_runs_identical"], **out["summary"]}, indent=1)[:3000])
    return 0 if (out["reference"]["all_pass"] and not out["summary"]["n_mismatch"]) else 2


if __name__ == "__main__":
    sys.exit(main())
