"""S8 (formatting) evaluator for the synthetic_csv pilot: implements `synthetic_csv_S8_protocol_v1` literally.

    python scripts/evaluate_synthetic_s8.py --png P.png --pdf P.pdf --source figure.tex --out result.json [--label L] [--xml out.xml]

What it does
  * verifies the SHA-256 of the frozen protocol (and of scripts/s8_reference_calibration.py, whose measurement primitives it
    reuses read-only) and ABORTS on any mismatch; the hashes are written into the output;
  * measures a render (PNG), its text (Ghostscript txtwrite XML, extracted in the pinned Docker sandbox from the PDF) and, for S8.4 only,
    the figure source (static, mechanical);
  * produces PASS / FAIL / UNRESOLVED for S8.1-S8.7 and the S8 verdict (all PASS -> PASS; any FAIL -> FAIL; else UNRESOLVED). No aggregate score.

Rules for this file
  * Tolerances are NOT defined here: tau, size tolerance, delta, probe distance are taken from the (hash-checked) calibration module.
  * Verdict functions are pure (evidence in, verdict out) so they can be unit-tested (tests/test_s8_evaluator.py).
  * Anything the protocol does not decide is UNRESOLVED with a reason; implementation choices that go beyond the protocol text are listed in
    IMPLEMENTATION_NOTES and echoed into every output file.
  * The evaluator never reads candidate data by itself: it only opens the paths given on the command line.

Provenance of reused code: measurement primitives (Img, find_frame, red_components, has_hole, fit_mapping, tick_runs, parse_spans, join_adjacent,
classify_text, segment_coverage, config_class) are imported unchanged from scripts/s8_reference_calibration.py (sha256 below). Nothing is copied.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import math
import re
import shutil
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
ROOT = SCRIPTS.parent
PROTOCOL_PATH = ROOT / "benchmark" / "pilot" / "protocols" / "synthetic_csv_S8_protocol_v1.md"
PROTOCOL_SHA256 = "7ba0f7748b80d2fe10c5ca4805b868251622e0d484d59c0bacba75f69906dc0f"
CALIBRATION_PATH = SCRIPTS / "s8_reference_calibration.py"
CALIBRATION_SHA256 = "2e51bb9b2225622fd070c6020589f5e1239c15ec37e9c9b443129fd748b3f045"
HASHES_JSON = ROOT / "benchmark" / "pilot" / "protocols" / "S8_PROTOCOL_HASHES.json"
PROTOCOL_ID = "synthetic_csv_S8_protocol_v1"


def _sha256(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def verify_frozen_inputs() -> dict:
    """Abort (SystemExit) unless the protocol and the calibration module have exactly the frozen hashes."""
    got = _sha256(PROTOCOL_PATH)
    if got != PROTOCOL_SHA256:
        raise SystemExit(f"ABORT: protocol hash mismatch: {got} != {PROTOCOL_SHA256}")
    gotc = _sha256(CALIBRATION_PATH)
    if gotc != CALIBRATION_SHA256:
        raise SystemExit(f"ABORT: calibration script hash mismatch: {gotc} != {CALIBRATION_SHA256}")
    rec = json.loads(HASHES_JSON.read_text(encoding="utf-8"))
    if rec["files"]["benchmark/pilot/protocols/synthetic_csv_S8_protocol_v1.md"] != PROTOCOL_SHA256:
        raise SystemExit("ABORT: S8_PROTOCOL_HASHES.json disagrees with the hard-coded protocol hash")
    return {"protocol_path": "benchmark/pilot/protocols/synthetic_csv_S8_protocol_v1.md", "protocol_sha256": got,
            "calibration_script_sha256": gotc, "hashes_file_agrees": True}


FROZEN = verify_frozen_inputs()  # runs at import time on purpose: nothing below is usable with a modified protocol

sys.path.insert(0, str(SCRIPTS))
cal = importlib.import_module("s8_reference_calibration")  # read-only reuse (hash verified above)
cc, ss = cal.cc, cal.ss

TAU, SIZE_TOL, DELTA, PROBE = cal.TAU_PX, cal.SIZE_TOL_PX, cal.DELTA_PT, cal.PROBE_PX
PX_PER_PT, PX_PER_CM = cal.PX_PER_PT, cal.PX_PER_CM
X_VALUES = list(ss.X)                # 1..6
Y_VALUES = list(ss.ORIGINAL)         # 12, 35, 28, 61, 47, 83 (CSV)
X_TICKS = [float(v) for v in range(1, 7)]
Y_TICKS = [float(v) for v in range(0, 101, 20)]
Y_TICK_MARK_VALUES = [20.0, 40.0, 60.0, 80.0]   # 0 and 100 coincide with the frame (protocol Section 5)
PNG_SIZE = (1275, 1650)
# H_A: frame of the reference (protocol Section 6: 379 x 261 px); H_B: literal 8 x 6 cm.
H_A = (379.0, 261.0)
H_B = (8 * PX_PER_CM, 6 * PX_PER_CM)
EXPECTED_LABELS = {"x": "Sample", "y": "Value"}
NUMERIC = cal.NUMERIC
SUBS = ["S8.1", "S8.2", "S8.3", "S8.4", "S8.5", "S8.6", "S8.7"]

IMPLEMENTATION_NOTES = [
    "N1 precedence: where the protocol lists FAIL and UNRESOLVED conditions that can hold together (e.g. one zone FAIL, another ambiguous), FAIL wins (same direction as the S8 aggregation rule).",
    "N2 'tick labels were recovered' (S8.1) is implemented as: at least one numeric tick-label string in the x or y zone.",
    "N3 S8.1/S8.3 zone classification needs the frame; if the frame is not found S8.1 is UNRESOLVED (protocol silent).",
    "N4 S8.3 tick marks seen on both sides of the frame line at the same position (centre within tau) are merged into one mark (the 'union of both sides').",
    "N5 S8.3 'frame-line coincidence': a run whose centre is within tau of a frame line that crosses the probe is not counted (left edge: top/bottom lines; bottom edge: left/right lines).",
    "N6 S8.4 with no source file given is UNRESOLVED (the protocol defines the configured class from the source only).",
    "N7 S8.5 text-box exclusion uses every XML span exactly as the frozen calibration code does (horizontal spans only) and the skip radius is the largest of the six marker radii + tau (as in the calibration code that produced the quoted counts).",
    "N8 S8.7 considers every extracted string whose text is numeric and equal to the value as a number, in any orientation (protocol: 'the strings equal to y_k'); margins are unrounded.",
    "N9 S8.5 needs extracted text (text boxes are part of its procedure); no text -> UNRESOLVED.",
    "N10 PNG must be 1275 x 1650 px (150 dpi letter, protocol Section 2); otherwise every subcriterion is UNRESOLVED (pixel/point conversions would be invalid).",
]


# ------------------------------------------------------------------------------------------------ pure helpers
def numeric_value(text: str):
    return float(text) if NUMERIC.match(text) else None


def merge_runs(runs, tol=TAU):
    """N4: merge tick-run centres (from both sides of the frame line) that lie within `tol` of each other."""
    cs = sorted(c for _, c in runs)
    out = []
    for c in cs:
        if out and c - out[-1][-1] <= tol:
            out[-1].append(c)
        else:
            out.append([c])
    return [sum(g) / len(g) for g in out]


def match_ticks(centres, expected, frame_lines, tol=TAU):
    """N5 + one-to-one matching. centres: merged run centres; expected: positions of the expected tick marks;
    frame_lines: frame line positions that cross the probe (coincidences, excluded). Returns a dict with kept/excluded/missing/extra."""
    excluded = [c for c in centres if any(abs(c - f) <= tol for f in frame_lines)]
    kept = [c for c in centres if c not in excluded]
    unmatched_runs = list(kept)
    missing, deviations = [], []
    for e in sorted(expected):
        near = [c for c in unmatched_runs if abs(c - e) <= tol]
        if near:
            c = min(near, key=lambda v: abs(v - e))
            unmatched_runs.remove(c)
            deviations.append(abs(c - e))
        else:
            missing.append(e)
    ok = not missing and not unmatched_runs
    return {"kept_run_centres": kept, "excluded_frame_coincidences": excluded, "expected_positions": sorted(expected),
            "missing_expected": missing, "extra_runs": unmatched_runs, "max_deviation_px": max(deviations) if deviations else None,
            "n_kept": len(kept), "match": ok}


def fit_valid(fit) -> bool:
    return fit is not None and fit["x"]["max_residual_px"] <= TAU and fit["y"]["max_residual_px"] <= TAU


def r(x, n=3):
    return None if x is None else round(float(x), n)


# ------------------------------------------------------------------------------------------------ verdict functions (pure)
def V(verdict, reason, **evidence):
    return {"verdict": verdict, "reason": reason, "evidence": evidence}


def verdict_s81(frame_found, have_text, x_tick_labels, y_tick_labels, x_cands, y_cands):
    if not have_text:
        return V("UNRESOLVED", "text extraction failed or returned no text")
    if not frame_found:
        return V("UNRESOLVED", "frame not found, label zones cannot be defined (N3)")
    ev = {"x_label_candidates": list(x_cands), "y_label_candidates": list(y_cands), "n_x_tick_labels": len(x_tick_labels), "n_y_tick_labels": len(y_tick_labels)}
    if len(x_tick_labels) + len(y_tick_labels) == 0:
        return V("UNRESOLVED", "no tick labels recovered, extraction cannot be shown to work (N2)", **ev)

    def zone_fail(c, want):
        return len(c) == 0 or (len(c) == 1 and c[0] != want)
    fx, fy = zone_fail(x_cands, EXPECTED_LABELS["x"]), zone_fail(y_cands, EXPECTED_LABELS["y"])
    if fx or fy:
        why = []
        if fx:
            why.append(f"x label {'missing' if not x_cands else repr(x_cands[0])} != 'Sample'")
        if fy:
            why.append(f"y label {'missing' if not y_cands else repr(y_cands[0])} != 'Value'")
        return V("FAIL", "; ".join(why), **ev)
    if len(x_cands) >= 2 or len(y_cands) >= 2:
        return V("UNRESOLVED", "a label zone has two or more candidates (ambiguous)", **ev)
    return V("PASS", "x label 'Sample' and y label 'Value' found", **ev)


def verdict_s82(frame, n_markers, fit):
    if not frame.get("found"):
        return V("UNRESOLVED", "frame not found")
    if n_markers != 6:
        return V("UNRESOLVED", f"{n_markers} red markers found, 6 required")
    if not fit_valid(fit):
        return V("UNRESOLVED", "marker mapping invalid (max residual > tau)", mapping=fit)
    xp = lambda v: fit["x"]["a"] + fit["x"]["b"] * v  # noqa: E731
    yp = lambda v: fit["y"]["a"] + fit["y"]["b"] * v  # noqa: E731
    res = {"left": abs(frame["left"] - xp(0)), "right": abs(frame["right"] - xp(7)), "top": abs(frame["top"] - yp(100)), "bottom": abs(frame["bottom"] - yp(0))}
    bad = [k for k, v in res.items() if v > TAU]
    ev = {"edge_residuals_px": {k: r(v) for k, v in res.items()}, "tau_px": TAU}
    if bad:
        return V("FAIL", f"frame edge(s) {bad} farther than tau from the expected range limit", **ev)
    return V("PASS", "all four frame edges within tau of x=0, x=7, y=100, y=0", **ev)


def verdict_s83(frame, n_markers, fit, have_text, x_labels, y_labels, left_runs, bottom_runs):
    """x_labels / y_labels: lists of numeric tick-label values (floats); *_runs: [(side, centre)] from cal.tick_runs."""
    if not frame.get("found"):
        return V("UNRESOLVED", "frame not found")
    if n_markers != 6:
        return V("UNRESOLVED", f"{n_markers} red markers found, 6 required")
    if not fit_valid(fit):
        return V("UNRESOLVED", "marker mapping invalid (max residual > tau)")
    if not have_text:
        return V("UNRESOLVED", "text extraction failed or returned no text")
    xp = lambda v: fit["x"]["a"] + fit["x"]["b"] * v  # noqa: E731
    yp = lambda v: fit["y"]["a"] + fit["y"]["b"] * v  # noqa: E731
    lab_x_ok, lab_y_ok = sorted(x_labels) == X_TICKS, sorted(y_labels) == Y_TICKS
    mx = match_ticks(merge_runs(bottom_runs), [xp(v) for v in X_TICKS], [frame["left"], frame["right"]])
    my = match_ticks(merge_runs(left_runs), [yp(v) for v in Y_TICK_MARK_VALUES], [frame["top"], frame["bottom"]])
    ev = {"x_labels": sorted(x_labels), "y_labels": sorted(y_labels), "x_labels_ok": lab_x_ok, "y_labels_ok": lab_y_ok,
          "x_marks": mx, "y_marks": my}
    fails = []
    if not lab_x_ok:
        fails.append("x tick label set != {1..6}")
    if not lab_y_ok:
        fails.append("y tick label set != {0,20,...,100}")
    for name, m in (("x", mx), ("y", my)):
        if m["n_kept"] > 0 and not m["match"]:
            fails.append(f"{name} tick marks: missing {[r(v, 2) for v in m['missing_expected']]} extra {[r(v, 2) for v in m['extra_runs']]}")
    if fails:
        return V("FAIL", "; ".join(fails), **ev)
    nomarks = [n for n, m in (("x", mx), ("y", my)) if m["n_kept"] == 0]
    if nomarks:
        return V("UNRESOLVED", f"labels correct but no tick marks detected on axis {nomarks}: positions rest on labels alone", **ev)
    return V("PASS", "tick labels and tick-mark positions match the expected sets", **ev)


def verdict_s84(frame, config, source_given):
    if not frame.get("found"):
        return V("UNRESOLVED", "frame not found")
    if not source_given:
        return V("UNRESOLVED", "no source file given, configured class undetermined (N6)")
    w, h = frame["width_px"], frame["height_px"]
    dA = (w - H_A[0], h - H_A[1])
    dB = (w - H_B[0], h - H_B[1])
    mA = abs(dA[0]) <= SIZE_TOL and abs(dA[1]) <= SIZE_TOL
    mB = abs(dB[0]) <= SIZE_TOL and abs(dB[1]) <= SIZE_TOL
    cls = config["class"]
    ev = {"configured": config, "frame_px": [w, h], "frame_cm": [r(w / PX_PER_CM), r(h / PX_PER_CM)], "diff_to_H_A_px": [r(dA[0]), r(dA[1])],
          "diff_to_H_B_px": [r(dB[0]), r(dB[1])], "matches_H_A": mA, "matches_H_B": mB, "size_tol_px": SIZE_TOL,
          "ink_extent_cm_informational": [r((frame["ink_bbox_px"][1] - frame["ink_bbox_px"][0] + 1) / PX_PER_CM), r((frame["ink_bbox_px"][3] - frame["ink_bbox_px"][2] + 1) / PX_PER_CM)]}
    if mA and cls in ("CONSISTENT_A", "NOT_DETERMINABLE"):
        return V("PASS", f"frame matches H_A (reference reading); configured class {cls}", **ev)
    if cls == "INCONSISTENT" and not mA and not mB:
        return V("FAIL", "configured dimensions inconsistent with 8 x 6 cm and the frame matches neither hypothesis", **ev)
    if mB and not mA:
        return V("UNRESOLVED", f"frame matches H_B only (reading B); configured class {cls}", **ev)
    if not mA and not mB:
        return V("UNRESOLVED", f"configured class {cls} but the frame matches neither H_A nor H_B (labels/tick labels can change the frame)", **ev)
    if cls == "INCONSISTENT":
        return V("UNRESOLVED", "frame matches H_A while the configuration is INCONSISTENT (contradictory evidence)", **ev)
    return V("UNRESOLVED", f"no PASS/FAIL condition holds (configured class {cls}, matches_H_A={mA}, matches_H_B={mB})", **ev)


def verdict_s85(n_markers, have_text, segments):
    if n_markers != 6:
        return V("UNRESOLVED", f"{n_markers} red markers found, 6 required (markers merged by a red line, missing or extra red objects)")
    if not have_text:
        return V("UNRESOLVED", "text extraction failed or returned no text (text boxes are part of the procedure) (N9)")
    ev = {"segments": segments}
    full = [s["segment"] for s in segments if s["eligible_samples"] >= 3 and s["inked"] == s["eligible_samples"]]
    if full:
        return V("FAIL", f"segment(s) {full}: every eligible sample inked (solid connecting line)", **ev)
    if all(s["eligible_samples"] >= 1 and s["inked"] == 0 for s in segments):
        return V("PASS", "no inked sample on any of the 5 segments", **ev)
    why = []
    part = [s["segment"] for s in segments if 0 < s["inked"] < s["eligible_samples"] or (s["inked"] == s["eligible_samples"] and s["eligible_samples"] > 0)]
    none = [s["segment"] for s in segments if s["eligible_samples"] < 1]
    if part:
        why.append(f"segment(s) {part} partially inked or too short to decide (dashed/dotted line or other object)")
    if none:
        why.append(f"segment(s) {none} have no eligible sample")
    return V("UNRESOLVED", "; ".join(why), **ev)


def verdict_s86(n_red, hole_pixels):
    if n_red == 0:
        return V("FAIL", "no red component (no marker satisfies the red predicate)", n_red=0)
    if n_red != 6:
        return V("UNRESOLVED", f"{n_red} red components (occlusion, merging or extra red objects), 6 required", n_red=n_red)
    ev = {"n_red": n_red, "hole_pixels": hole_pixels}
    hollow = [i + 1 for i, h in enumerate(hole_pixels) if h > 0]
    if hollow:
        return V("FAIL", f"marker(s) {hollow} have a hole (hollow)", **ev)
    return V("PASS", "6 red components, none has a hole", **ev)


def label_rows(markers, strings, values):
    """N8: per point, the strings equal (as numbers) to the value; unrounded margins in pt (positive = condition satisfied)."""
    rows = []
    for k, (m, v) in enumerate(zip(markers, values)):
        cx, cy = m["cx"] / PX_PER_PT, m["cy"] / PX_PER_PT
        cands = []
        for s in strings:
            val = numeric_value(s["text"])
            if val is not None and val == float(v):
                baseline = max(s["y0"], s["y1"])
                x0, x1 = min(s["x0"], s["x1"]), max(s["x0"], s["x1"])
                cands.append({"text": s["text"], "baseline_pt": baseline, "x_pt": [x0, x1], "above_margin_pt": cy - DELTA - baseline,
                              "horizontal_margin_pt": min(cx - (x0 - DELTA), (x1 + DELTA) - cx)})
        rows.append({"point": k + 1, "value": v, "marker_centre_pt": [r(cx), r(cy)], "matches": cands})
    return rows


def verdict_s87(n_markers, have_text, rows):
    if n_markers != 6:
        return V("UNRESOLVED", f"{n_markers} red markers found, 6 required")
    if not have_text:
        return V("UNRESOLVED", "text extraction failed or returned no text")
    ev = {"points": [{**row, "matches": [{k: (r(v) if isinstance(v, float) else v) for k, v in c.items()} for c in row["matches"]]} for row in rows]}
    fails, amb = [], []
    for row in rows:
        c = row["matches"]
        if len(c) == 0:
            fails.append(f"point {row['point']}: no label with value {row['value']}")
        elif len(c) == 1:
            if c[0]["above_margin_pt"] < 0:
                fails.append(f"point {row['point']}: label not above the point (margin {c[0]['above_margin_pt']:.2f} pt)")
            elif c[0]["horizontal_margin_pt"] < 0:
                fails.append(f"point {row['point']}: label not horizontally over the point (margin {c[0]['horizontal_margin_pt']:.2f} pt)")
        else:
            amb.append(row["point"])
    if fails:
        return V("FAIL", "; ".join(fails), **ev)
    if amb:
        return V("UNRESOLVED", f"point(s) {amb}: two or more strings equal the value (ambiguous association)", **ev)
    return V("PASS", "every point has exactly one matching label above it", **ev)


def aggregate(subs: dict) -> str:
    vs = [subs[s]["verdict"] for s in SUBS]
    if all(v == "PASS" for v in vs):
        return "PASS"
    if any(v == "FAIL" for v in vs):
        return "FAIL"
    return "UNRESOLVED"


# ------------------------------------------------------------------------------------------------ text extraction (sandbox)
def extract_xml(pdf: Path, label: str):
    """Ghostscript txtwrite XML from the PDF, inside the pinned sandbox (same command as the calibration). Returns (xml_text|None, note)."""
    work = ROOT / "data" / "pilot_work" / "s8_eval" / re.sub(r"[^A-Za-z0-9_.-]", "_", label)
    cc.fresh_dir(work)
    work.mkdir(parents=True)
    shutil.copyfile(pdf, work / "case.pdf")
    calls: list = []
    rec = cc.docker_run(f"s8-eval-{re.sub('[^A-Za-z0-9_.-]', '-', label)}", work,
                        ["gs", "-dSAFER", "-dBATCH", "-dNOPAUSE", "-sDEVICE=txtwrite", "-dTextFormat=0", "-sOutputFile=out.xml", "case.pdf"], calls)
    out = work / "out.xml"
    if rec["exit_code"] != 0 or not out.exists():
        return None, f"gs exit {rec['exit_code']}: {rec['stderr'][:200]}"
    return out.read_text(encoding="utf-8", errors="replace"), "ok"


# ------------------------------------------------------------------------------------------------ evaluation
def evaluate(png: Path, pdf: Path | None, source: Path | None, xml_text: str | None = None, label: str = "eval", s1: str = "PASS",
             xml_note: str = "") -> dict:
    out = {"protocol": PROTOCOL_ID, **FROZEN, "evaluator_script": "scripts/evaluate_synthetic_s8.py", "implementation_notes": IMPLEMENTATION_NOTES,
           "label": label, "constants": {"tau_px": TAU, "size_tol_px": SIZE_TOL, "delta_pt": DELTA, "probe_px": PROBE, "px_per_pt": PX_PER_PT, "px_per_cm": PX_PER_CM,
                                         "H_A_px": list(H_A), "H_B_px": list(H_B), "png_size_required": list(PNG_SIZE)},
           "inputs": {"png_sha256": _sha256(png) if png and Path(png).is_file() else None,
                      "pdf_sha256": _sha256(pdf) if pdf and Path(pdf).is_file() else None,
                      "source_sha256": _sha256(source) if source and Path(source).is_file() else None, "s1": s1}}
    subs: dict = {}

    def all_unresolved(reason):
        for s in SUBS:
            subs[s] = V("UNRESOLVED", reason)

    if s1 != "PASS":
        all_unresolved(f"S1 is {s1}: no render (S1 carries the failure)")
    elif not png or not Path(png).is_file():
        all_unresolved("no render: PNG missing")
    else:
        im = cal.Img(Path(png))
        out["render"] = {"png_size": [im.w, im.h]}
        if (im.w, im.h) != PNG_SIZE:
            all_unresolved(f"PNG is {im.w}x{im.h}, protocol requires {PNG_SIZE[0]}x{PNG_SIZE[1]} at 150 dpi (N10)")
        else:
            try:
                frame = cal.find_frame(im)
            except Exception as e:  # blank page etc.
                frame = {"found": False, "error": f"{type(e).__name__}: {e}"}
            markers = cal.red_components(im)
            n = len(markers)
            fit = cal.fit_mapping(markers, Y_VALUES) if n == 6 else None
            spans = cal.parse_spans(xml_text) if xml_text else []
            have_text = len(spans) > 0
            strings = cal.join_adjacent(spans) if have_text else []
            zones = cal.classify_text(strings, frame) if (have_text and frame.get("found")) else None
            out["measurements"] = {
                "frame": {k: (r(v) if isinstance(v, float) else v) for k, v in frame.items()},
                "n_red_components": n,
                "markers": [{"cx": r(m["cx"]), "cy": r(m["cy"]), "radius_px": r(m["radius"]), "n_pixels": m["n"]} for m in markers],
                "mapping_fit": None if fit is None else {k: {kk: r(vv, 4) for kk, vv in v.items()} for k, v in fit.items()},
                "mapping_valid": fit_valid(fit), "n_xml_spans": len(spans), "text_note": xml_note,
                "strings": None if not have_text else [{"text": s["text"], "x": [s["x0"], s["x1"]], "y": [s["y0"], s["y1"]], "vertical": s["vertical"]} for s in strings]}

            def guarded(name, fn):
                try:
                    subs[name] = fn()
                except Exception as e:  # never silent: becomes UNRESOLVED with the error
                    subs[name] = V("UNRESOLVED", f"evaluator error: {type(e).__name__}: {e}")

            guarded("S8.1", lambda: verdict_s81(
                bool(frame.get("found")), have_text,
                [] if not zones else zones["x_tick_labels"], [] if not zones else zones["y_tick_labels"],
                [] if not zones else [s["text"] for s in zones["x_label_candidates"]], [] if not zones else [s["text"] for s in zones["y_label_candidates"]]))
            guarded("S8.2", lambda: verdict_s82(frame, n, fit))

            def s83():
                if not (frame.get("found") and n == 6 and fit_valid(fit) and have_text):
                    return verdict_s83(frame, n, fit, have_text, [], [], [], [])
                xl = [numeric_value(s["text"]) for s in zones["x_tick_labels"]]
                yl = [numeric_value(s["text"]) for s in zones["y_tick_labels"]]
                return verdict_s83(frame, n, fit, have_text, xl, yl, cal.tick_runs(im, frame, "left"), cal.tick_runs(im, frame, "bottom"))
            guarded("S8.3", s83)
            if source and Path(source).is_file():
                cfg = cal.config_class(Path(source).read_text(encoding="utf-8", errors="replace"))
                guarded("S8.4", lambda: verdict_s84(frame, cfg, True))
            else:
                guarded("S8.4", lambda: verdict_s84(frame, {"class": "NOT_DETERMINABLE", "reason": "no source"}, False))
            guarded("S8.5", lambda: verdict_s85(n, have_text, cal.segment_coverage(im, markers, spans) if (n == 6 and have_text) else []))
            guarded("S8.6", lambda: verdict_s86(n, [cal.has_hole(im, m) for m in markers] if n == 6 else []))
            guarded("S8.7", lambda: verdict_s87(n, have_text, label_rows(markers, strings, Y_VALUES) if (n == 6 and have_text) else []))
    out["subcriteria"] = subs
    out["S8"] = {"verdict": aggregate(subs), "rule": "PASS only if S8.1-S8.7 all PASS; any FAIL -> FAIL; otherwise UNRESOLVED; no aggregate score"}
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--png", required=True)
    ap.add_argument("--pdf", help="PDF to extract text from (sandboxed Ghostscript); not needed with --xml")
    ap.add_argument("--xml", help="precomputed txtwrite XML (alternative to --pdf)")
    ap.add_argument("--save-xml", help="where to save the extracted XML")
    ap.add_argument("--source", help="figure.tex (S8.4 only, read mechanically)")
    ap.add_argument("--label", default="eval")
    ap.add_argument("--s1", default="PASS", choices=["PASS", "FAIL", "UNRESOLVED"])
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    xml_text, note = None, "no PDF/XML given"
    if a.xml:
        xml_text, note = Path(a.xml).read_text(encoding="utf-8", errors="replace"), f"precomputed xml sha256 {_sha256(Path(a.xml))}"
    elif a.pdf:
        xml_text, note = extract_xml(Path(a.pdf), a.label)
        if xml_text and a.save_xml:
            Path(a.save_xml).write_text(xml_text, encoding="utf-8", newline="\n")
    res = evaluate(Path(a.png), Path(a.pdf) if a.pdf else None, Path(a.source) if a.source else None, xml_text, a.label, a.s1, note)
    Path(a.out).write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"label": a.label, "S8": res["S8"]["verdict"], **{s: v["verdict"] for s, v in res["subcriteria"].items()}}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
