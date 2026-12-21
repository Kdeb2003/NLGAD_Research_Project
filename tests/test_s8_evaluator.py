"""Unit tests for the pure functions of scripts/evaluate_synthetic_s8.py (S8 protocol v1).

No Docker, no PNG, no candidate data: synthetic evidence dictionaries and synthetic text spans only. Skipped if the frozen protocol file is missing.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
PROTOCOL = ROOT / "benchmark" / "pilot" / "protocols" / "synthetic_csv_S8_protocol_v1.md"
pytestmark = pytest.mark.skipif(not PROTOCOL.is_file(), reason="frozen S8 protocol not present")

if PROTOCOL.is_file():
    import evaluate_synthetic_s8 as ev  # noqa: E402  (verifies the protocol hash on import)
    cal = ev.cal


# ---------------------------------------------------------------------------- frozen inputs
def test_protocol_hash_is_enforced():
    assert ev.FROZEN["protocol_sha256"] == "7ba0f7748b80d2fe10c5ca4805b868251622e0d484d59c0bacba75f69906dc0f"
    assert ev.FROZEN["hashes_file_agrees"] is True


def test_abort_on_modified_protocol(monkeypatch, tmp_path):
    fake = tmp_path / "p.md"
    fake.write_text("changed", encoding="utf-8")
    monkeypatch.setattr(ev, "PROTOCOL_PATH", fake)
    with pytest.raises(SystemExit, match="protocol hash mismatch"):
        ev.verify_frozen_inputs()


def test_tolerances_come_from_the_calibration_module():
    assert (ev.TAU, ev.SIZE_TOL, ev.DELTA, ev.PROBE) == (1.5, 3.0, 1.0, 2)


# ---------------------------------------------------------------------------- axis-option parser / configured class
def cfg(src):
    return cal.config_class(src)["class"]


def test_axis_options_split_at_top_level_commas_only():
    opts, _ = cal.axis_options(r"\begin{axis}[width=8cm, height=6cm, xtick={1,...,6}, ylabel={A, B}]")
    assert opts["width"] == "8cm" and opts["xtick"] == "{1,...,6}" and opts["ylabel"] == "{A, B}"


def test_axis_options_ignore_comments_and_multiline():
    opts, _ = cal.axis_options("\\begin{axis}[width=8cm, % height=1cm,\n height=6cm\n ]")
    assert opts == {"width": "8cm", "height": "6cm"}


@pytest.mark.parametrize("src,want", [
    (r"\begin{axis}[width=8cm,height=6cm]", "CONSISTENT_A"),
    (r"\begin{axis}[width=80mm,height=6.0cm]", "CONSISTENT_A"),
    (r"\begin{axis}[width=8cm,height=6cm,scale only axis]", "CONSISTENT_B"),
    (r"\begin{axis}[height=6cm]", "INCONSISTENT"),                         # key missing
    (r"\begin{axis}[width=8cm]", "INCONSISTENT"),
    (r"\begin{axis}[width=6cm,height=4cm]", "INCONSISTENT"),               # other value
    (r"\begin{axis}[width=8cm,height=6cm,x=1cm]", "INCONSISTENT"),         # axis key x=
    (r"\begin{axis}[width=8cm,height=6cm,xscale=0.5]", "INCONSISTENT"),
    (r"\begin{axis}[width=8cm,height=6cm,unit vector ratio=1 1]", "INCONSISTENT"),
    (r"\resizebox{8cm}{!}{\begin{axis}[width=8cm,height=6cm]\end{axis}}", "INCONSISTENT"),
    (r"\scalebox{1}{\begin{axis}[width=8cm,height=6cm]\end{axis}}", "INCONSISTENT"),
    (r"\begin{tikzpicture}[transform shape]\begin{axis}[width=8cm,height=6cm]", "INCONSISTENT"),
    (r"\begin{axis}[width=8cm,height=6cm,scale only axis,scale=1.2]", "INCONSISTENT"),
    (r"\begin{axis}[width=\textwidth,height=6cm]", "NOT_DETERMINABLE"),    # not a plain dimension
    (r"\begin{tikzpicture}\draw (0,0);", "NOT_DETERMINABLE"),              # no axis list
])
def test_config_class(src, want):
    assert cfg(src) == want


def test_scaling_constructs_in_comments_are_ignored():
    assert cfg("% \\scalebox{2}\n\\begin{axis}[width=8cm,height=6cm% ,scale=2\n]") == "CONSISTENT_A"


def test_units_to_cm():
    assert cal.to_cm("8cm") == pytest.approx(8.0)
    assert cal.to_cm("80mm") == pytest.approx(8.0)
    assert cal.to_cm("1in") == pytest.approx(2.54)
    assert cal.to_cm("72bp") == pytest.approx(2.54)
    assert cal.to_cm("\\textwidth") is None


# ---------------------------------------------------------------------------- span joiner
def span(text, x0, y0, x1, y1, size=10.0):
    vertical = x0 == x1 and y0 != y1
    return {"text": text, "x0": x0, "x1": x1, "y0": y0, "y1": y1, "size": size, "vertical": vertical, "upward": vertical and y1 < y0}


def test_join_horizontal_within_delta_and_not_beyond():
    s = cal.join_adjacent([span("Sam", 10, 50, 25, 50), span("ple", 26, 50, 40, 50)])   # gap 1 pt = delta -> joined
    assert [t["text"] for t in s] == ["Sample"]
    s = cal.join_adjacent([span("Sam", 10, 50, 25, 50), span("ple", 28, 50, 40, 50)])   # gap 3 pt -> separate
    assert [t["text"] for t in s] == ["Sam", "ple"]


def test_join_horizontal_requires_same_baseline():
    s = cal.join_adjacent([span("a", 10, 50, 15, 50), span("b", 15, 60, 20, 60)])
    assert len(s) == 2


def test_join_vertical_upward_as_in_reference():
    # reference: 'V' then 'alue', drawn bottom to top (y decreasing in top-origin coordinates)
    s = cal.join_adjacent([span("V", 144, 206, 144, 199), span("alue", 144, 199, 144, 182)])
    assert [t["text"] for t in s] == ["Value"]


def test_join_vertical_downward_reads_in_drawing_direction():
    s = cal.join_adjacent([span("V", 144, 182, 144, 189), span("alue", 144, 189, 144, 206)])
    assert [t["text"] for t in s] == ["Value"]


# ---------------------------------------------------------------------------- zone classifier
FRAME = {"found": True, "left": 352.0, "right": 731.0, "top": 273.0, "bottom": 534.0}   # px; frame in pt = px / 2.0833


def zones(strings):
    return cal.classify_text(strings, FRAME)


def test_zone_classifier():
    L, R, T, B = (FRAME[k] / ev.PX_PER_PT for k in ("left", "right", "top", "bottom"))
    z = zones([
        span("100", L - 20, T + 3, L - 6, T + 3),             # y tick label (numeric, horizontal, left)
        span("Value", L - 40, B - 20, L - 40, T + 20),        # y label (vertical, left)
        span("3", 220, B + 12, 225, B + 12),                  # x tick label (numeric, below)
        span("Sample", 200, B + 30, 240, B + 30),             # x label (non-numeric, below)
        span("42", 200, T + 40, 210, T + 40),                 # interior numeric -> point label
        span("Title", 200, T - 10, 230, T - 10),              # other
    ])
    assert [s["text"] for s in z["y_tick_labels"]] == ["100"]
    assert [s["text"] for s in z["y_label_candidates"]] == ["Value"]
    assert [s["text"] for s in z["x_tick_labels"]] == ["3"]
    assert [s["text"] for s in z["x_label_candidates"]] == ["Sample"]
    assert [s["text"] for s in z["interior_numeric"]] == ["42"]
    assert [s["text"] for s in z["other"]] == ["Title"]


def test_horizontal_non_numeric_left_of_frame_is_a_y_label_candidate():
    L = FRAME["left"] / ev.PX_PER_PT
    z = zones([span("Value", L - 50, 150, L - 20, 150)])
    assert [s["text"] for s in z["y_label_candidates"]] == ["Value"]


def test_numeric_vertical_left_of_frame_is_not_a_tick_label():
    L = FRAME["left"] / ev.PX_PER_PT
    z = zones([span("12", L - 40, 100, L - 40, 112)])
    assert z["y_tick_labels"] == [] and len(z["y_label_candidates"]) == 1


# ---------------------------------------------------------------------------- S8.1
def test_s81_branches():
    ok = dict(frame_found=True, have_text=True, x_tick_labels=[1], y_tick_labels=[1])
    assert ev.verdict_s81(x_cands=["Sample"], y_cands=["Value"], **ok)["verdict"] == "PASS"
    assert ev.verdict_s81(x_cands=["sample"], y_cands=["Value"], **ok)["verdict"] == "FAIL"        # case-sensitive
    assert ev.verdict_s81(x_cands=[], y_cands=["Value"], **ok)["verdict"] == "FAIL"
    assert ev.verdict_s81(x_cands=["Sample"], y_cands=[], **ok)["verdict"] == "FAIL"
    assert ev.verdict_s81(x_cands=["Sample", "Extra"], y_cands=["Value"], **ok)["verdict"] == "UNRESOLVED"
    assert ev.verdict_s81(x_cands=["Time"], y_cands=["Value", "Other"], **ok)["verdict"] == "FAIL"   # N1: FAIL wins
    assert ev.verdict_s81(frame_found=True, have_text=False, x_tick_labels=[], y_tick_labels=[], x_cands=[], y_cands=[])["verdict"] == "UNRESOLVED"
    assert ev.verdict_s81(frame_found=True, have_text=True, x_tick_labels=[], y_tick_labels=[], x_cands=[], y_cands=[])["verdict"] == "UNRESOLVED"  # extraction not shown to work
    assert ev.verdict_s81(frame_found=False, have_text=True, x_tick_labels=[1], y_tick_labels=[1], x_cands=["Sample"], y_cands=["Value"])["verdict"] == "UNRESOLVED"


# ---------------------------------------------------------------------------- S8.2 / mapping
def mk(cx0=406.0, dx=54.14, cy0=500.0, dy=-2.6, n=6):
    return [{"cx": cx0 + dx * i, "cy": cy0 + dy * v, "radius": 5.8, "bbox": [0, 0, 0, 0], "n": 50} for i, v in enumerate(ev.Y_VALUES[:n])]


def perfect_fit():
    return cal.fit_mapping(mk(), ev.Y_VALUES)


def frame_for(fit, xmin=0, xmax=7, ymin=0, ymax=100):
    xp = lambda v: fit["x"]["a"] + fit["x"]["b"] * v  # noqa: E731
    yp = lambda v: fit["y"]["a"] + fit["y"]["b"] * v  # noqa: E731
    f = {"found": True, "left": xp(xmin), "right": xp(xmax), "top": yp(ymax), "bottom": yp(ymin), "ink_bbox_px": [0, 1, 0, 1]}
    f["width_px"], f["height_px"] = f["right"] - f["left"], f["bottom"] - f["top"]
    return f


def test_s82_branches():
    fit = perfect_fit()
    assert ev.verdict_s82(frame_for(fit), 6, fit)["verdict"] == "PASS"
    assert ev.verdict_s82(frame_for(fit, xmax=8), 6, fit)["verdict"] == "FAIL"
    assert ev.verdict_s82(frame_for(fit, ymax=120), 6, fit)["verdict"] == "FAIL"
    f = frame_for(fit)
    f["left"] += 1.4                                                    # within tau
    assert ev.verdict_s82(f, 6, fit)["verdict"] == "PASS"
    f["left"] += 0.2                                                    # 1.6 px > tau
    assert ev.verdict_s82(f, 6, fit)["verdict"] == "FAIL"
    assert ev.verdict_s82(frame_for(fit), 5, None)["verdict"] == "UNRESOLVED"
    assert ev.verdict_s82({"found": False}, 6, fit)["verdict"] == "UNRESOLVED"
    bad = {k: {**v, "max_residual_px": 2.0} for k, v in fit.items()}
    assert ev.verdict_s82(frame_for(fit), 6, bad)["verdict"] == "UNRESOLVED"       # mapping invalid


# ---------------------------------------------------------------------------- S8.3 helpers
def test_merge_runs_unites_both_sides_of_the_frame_line():
    assert ev.merge_runs([(1, 325.0), (-1, 325.5), (1, 377.0)]) == [325.25, 377.0]
    assert ev.merge_runs([(1, 100.0), (1, 102.0)]) == [100.0, 102.0]          # 2 px apart > tau: two marks


def test_match_ticks_branches():
    exp_ = [100.0, 150.0, 200.0]
    m = ev.match_ticks([50.0, 100.4, 149.7, 200.0, 300.0], exp_, [50.0, 300.0])
    assert m["match"] and m["excluded_frame_coincidences"] == [50.0, 300.0] and m["n_kept"] == 3
    assert not ev.match_ticks([100.0, 150.0], exp_, [])["match"] and ev.match_ticks([100.0, 150.0], exp_, [])["missing_expected"] == [200.0]
    m = ev.match_ticks([100.0, 125.0, 150.0, 200.0], exp_, [])
    assert not m["match"] and m["extra_runs"] == [125.0]
    m = ev.match_ticks([100.0, 150.0, 201.6], exp_, [])                        # 1.6 px > tau
    assert not m["match"] and m["missing_expected"] == [200.0]
    assert ev.match_ticks([], exp_, [])["n_kept"] == 0


def s83(x_labels=None, y_labels=None, left=None, bottom=None, **kw):
    fit = perfect_fit()
    fr = frame_for(fit)
    xp = lambda v: fit["x"]["a"] + fit["x"]["b"] * v  # noqa: E731
    yp = lambda v: fit["y"]["a"] + fit["y"]["b"] * v  # noqa: E731
    left = left if left is not None else [(1, fr["top"]), (1, fr["bottom"])] + [(1, yp(v)) for v in (20, 40, 60, 80)]
    bottom = bottom if bottom is not None else [(-1, fr["left"]), (-1, fr["right"])] + [(-1, xp(v)) for v in range(1, 7)]
    return ev.verdict_s83(kw.get("frame", fr), 6, fit, kw.get("have_text", True), x_labels if x_labels is not None else ev.X_TICKS,
                          y_labels if y_labels is not None else ev.Y_TICKS, left, bottom), fit, fr


def test_s83_pass_fail_unresolved():
    assert s83()[0]["verdict"] == "PASS"
    assert s83(x_labels=[1.0, 2, 3, 4, 5])[0]["verdict"] == "FAIL"
    assert s83(y_labels=[0.0, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100])[0]["verdict"] == "FAIL"
    v, fit, fr = s83()
    xp = lambda t: fit["x"]["a"] + fit["x"]["b"] * t  # noqa: E731
    yp = lambda t: fit["y"]["a"] + fit["y"]["b"] * t  # noqa: E731
    assert s83(left=[(1, fr["top"]), (1, fr["bottom"]), (1, yp(20)), (1, yp(40)), (1, yp(60))])[0]["verdict"] == "FAIL"        # missing 80
    fr120 = frame_for(fit, ymax=120)                                    # range wrong: the tick at 100 is no longer on the frame
    assert s83(frame=fr120, left=[(1, fr120["bottom"]), (1, yp(20)), (1, yp(40)), (1, yp(60)), (1, yp(80)), (1, yp(100))])[0]["verdict"] == "FAIL"  # extra run at 100
    assert s83(left=[(1, fr["bottom"]), (1, yp(20)), (1, yp(40)), (1, yp(60)), (1, yp(80)), (1, yp(100))])[0]["verdict"] == "PASS"  # at the frame top: a coincidence, excluded
    assert s83(left=[(1, fr["top"]), (1, fr["bottom"])])[0]["verdict"] == "UNRESOLVED"                                          # labels fine, no marks
    assert s83(left=[(1, fr["top"]), (1, fr["bottom"])], x_labels=[1.0])[0]["verdict"] == "FAIL"                              # label FAIL wins over no marks
    assert s83(have_text=False)[0]["verdict"] == "UNRESOLVED"
    assert s83(frame={"found": False})[0]["verdict"] == "UNRESOLVED"
    assert ev.verdict_s83(fr, 5, None, True, [], [], [], [])["verdict"] == "UNRESOLVED"


# ---------------------------------------------------------------------------- S8.4
CONS_A = {"class": "CONSISTENT_A"}


def fr_px(w, h):
    return {"found": True, "width_px": w, "height_px": h, "ink_bbox_px": [0, 10, 0, 10]}


@pytest.mark.parametrize("frame,config,want", [
    (fr_px(379, 261), CONS_A, "PASS"),
    (fr_px(381.9, 258.1), CONS_A, "PASS"),                                  # inside +-3 px
    (fr_px(382.1, 261), CONS_A, "UNRESOLVED"),                              # neither hypothesis, labels may legitimately change the frame
    (fr_px(379, 261), {"class": "NOT_DETERMINABLE"}, "PASS"),
    (fr_px(472.4, 354.3), {"class": "CONSISTENT_B"}, "UNRESOLVED"),         # reading B only
    (fr_px(472.4, 354.3), CONS_A, "UNRESOLVED"),
    (fr_px(260, 140), {"class": "INCONSISTENT"}, "FAIL"),                   # neither
    (fr_px(379, 261), {"class": "INCONSISTENT"}, "UNRESOLVED"),             # contradictory
    (fr_px(472.4, 354.3), {"class": "INCONSISTENT"}, "UNRESOLVED"),         # H_B only
    (fr_px(300, 261), CONS_A, "UNRESOLVED"),
    ({"found": False}, CONS_A, "UNRESOLVED"),
])
def test_s84_branches(frame, config, want):
    assert ev.verdict_s84(frame, config, True)["verdict"] == want


def test_s84_without_source_is_unresolved():
    assert ev.verdict_s84(fr_px(379, 261), {"class": "NOT_DETERMINABLE"}, False)["verdict"] == "UNRESOLVED"


# ---------------------------------------------------------------------------- S8.5
def seg(e, i, x=0):
    return {"segment": "s", "eligible_samples": e, "excluded_by_text_boxes": x, "inked": i}


def test_s85_branches():
    assert ev.verdict_s85(6, True, [seg(50, 0)] * 5)["verdict"] == "PASS"
    assert ev.verdict_s85(6, True, [seg(50, 0)] * 4 + [seg(50, 50)])["verdict"] == "FAIL"           # solid line on one segment
    assert ev.verdict_s85(6, True, [seg(50, 20)] * 5)["verdict"] == "UNRESOLVED"                     # dashed
    assert ev.verdict_s85(6, True, [seg(50, 0)] * 4 + [seg(0, 0)])["verdict"] == "UNRESOLVED"        # a segment without eligible samples
    assert ev.verdict_s85(6, True, [seg(2, 2)] * 5)["verdict"] == "UNRESOLVED"                       # fully inked but < 3 samples
    assert ev.verdict_s85(6, True, [seg(50, 50)] + [seg(50, 10)] * 4)["verdict"] == "FAIL"           # N1: FAIL wins over partial
    assert ev.verdict_s85(1, True, [])["verdict"] == "UNRESOLVED"                                    # merged markers
    assert ev.verdict_s85(6, False, [])["verdict"] == "UNRESOLVED"


# ---------------------------------------------------------------------------- S8.6
def test_s86_branches():
    assert ev.verdict_s86(6, [0] * 6)["verdict"] == "PASS"
    assert ev.verdict_s86(6, [0, 0, 0, 0, 0, 71])["verdict"] == "FAIL"
    assert ev.verdict_s86(0, [])["verdict"] == "FAIL"
    assert ev.verdict_s86(5, [0] * 5)["verdict"] == "UNRESOLVED"
    assert ev.verdict_s86(7, [0] * 7)["verdict"] == "UNRESOLVED"
    assert ev.verdict_s86(1, [0])["verdict"] == "UNRESOLVED"


# ---------------------------------------------------------------------------- S8.7
def label_for(markers, texts):
    """texts: per value -> list of (text, x0, x1, baseline) strings."""
    strings = []
    for t in texts:
        for text, x0, x1, base in t:
            strings.append(span(text, x0, base, x1, base - 8))
    return ev.label_rows(markers, strings, ev.Y_VALUES)


def good_labels(markers):
    out = []
    for m, v in zip(markers, ev.Y_VALUES):
        cx, cy = m["cx"] / ev.PX_PER_PT, m["cy"] / ev.PX_PER_PT
        out.append([(str(v), cx - 4, cx + 4, cy - 4)])
    return out


def test_s87_branches():
    markers = mk()
    texts = good_labels(markers)
    assert ev.verdict_s87(6, True, label_for(markers, texts))["verdict"] == "PASS"
    below = [[(t, x0, x1, b + 12)] for [(t, x0, x1, b)] in texts]                                    # baseline below the centre
    assert ev.verdict_s87(6, True, label_for(markers, below))["verdict"] == "FAIL"
    cy = markers[0]["cy"] / ev.PX_PER_PT
    boundary_ok = [[(texts[0][0][0], texts[0][0][1], texts[0][0][2], cy - 1)]] + texts[1:]           # baseline == centre - delta: allowed
    assert ev.verdict_s87(6, True, label_for(markers, boundary_ok))["verdict"] == "PASS"
    boundary_bad = [[(texts[0][0][0], texts[0][0][1], texts[0][0][2], cy - 0.99)]] + texts[1:]
    assert ev.verdict_s87(6, True, label_for(markers, boundary_bad))["verdict"] == "FAIL"
    shifted = [[(t, x0 + 20, x1 + 20, b)] for [(t, x0, x1, b)] in texts[:1]] + texts[1:]             # not over the point
    assert ev.verdict_s87(6, True, label_for(markers, shifted))["verdict"] == "FAIL"
    assert ev.verdict_s87(6, True, label_for(markers, texts[:5] + [[]]))["verdict"] == "FAIL"        # missing label
    dup = texts[:5] + [texts[5] + texts[5]]
    assert ev.verdict_s87(6, True, label_for(markers, dup))["verdict"] == "UNRESOLVED"               # ambiguous
    assert ev.verdict_s87(6, True, label_for(markers, texts[:4] + [[], dup[5]]))["verdict"] == "FAIL"  # N1
    assert ev.verdict_s87(5, True, [])["verdict"] == "UNRESOLVED"
    assert ev.verdict_s87(6, False, [])["verdict"] == "UNRESOLVED"


def test_s87_numeric_equality_not_formatting():
    markers = mk()
    texts = good_labels(markers)
    texts[0][0] = ("12.0",) + texts[0][0][1:]
    assert ev.verdict_s87(6, True, label_for(markers, texts))["verdict"] == "PASS"


# ---------------------------------------------------------------------------- aggregation
def subs(*vs):
    return {s: {"verdict": v} for s, v in zip(ev.SUBS, vs)}


def test_aggregate():
    assert ev.aggregate(subs(*["PASS"] * 7)) == "PASS"
    assert ev.aggregate(subs(*["PASS"] * 6 + ["UNRESOLVED"])) == "UNRESOLVED"
    assert ev.aggregate(subs("PASS", "FAIL", "UNRESOLVED", "PASS", "PASS", "PASS", "PASS")) == "FAIL"
    assert ev.aggregate(subs(*["UNRESOLVED"] * 7)) == "UNRESOLVED"


def test_precondition_no_render_makes_everything_unresolved(tmp_path):
    res = ev.evaluate(tmp_path / "missing.png", None, None, None, "t", "PASS")
    assert res["S8"]["verdict"] == "UNRESOLVED" and all(v["verdict"] == "UNRESOLVED" for v in res["subcriteria"].values())
    res = ev.evaluate(tmp_path / "missing.png", None, None, None, "t", "FAIL")
    assert "S1 is FAIL" in res["subcriteria"]["S8.1"]["reason"]
