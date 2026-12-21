"""S8 protocol v1: reference-only calibration. Touches ONLY reference artifacts (render, PDF, reference source). No candidate data.

    python scripts/s8_reference_calibration.py

Implements the measurement procedures defined in benchmark/pilot/protocols/synthetic_csv_S8_protocol_v1.md and applies them to the
reference figure to (a) prove they are feasible and (b) record the reference values the protocol quotes.
Output: benchmark/pilot/protocols/synthetic_csv_S8_reference_calibration_v1.json
"""

from __future__ import annotations

import json
import math
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import compile_clima as cc  # noqa: E402
import structured_synth as ss  # noqa: E402

ROOT = cc.ROOT
REFDIR = ROOT / "benchmark" / "pilot" / "reference" / "synthetic_csv"
OUT = ROOT / "benchmark" / "pilot" / "protocols" / "synthetic_csv_S8_reference_calibration_v1.json"
DPI = 150
PX_PER_PT = DPI / 72.0
PX_PER_CM = DPI / 2.54
TAU_PX = 1.5          # inherited from S5 (single edge / centroid / tick position)
SIZE_TOL_PX = 2 * TAU_PX  # derived: difference of two edges
DELTA_PT = 1.0        # Ghostscript txtwrite XML integer coordinates
PROBE_PX = math.ceil(TAU_PX)  # tick probe distance from the frame line centre (derived from TAU_PX)
EXPECTED = {"x_ticks": ss.X, "y_ticks": ss.YTICKS, "xlim": (0, 7), "ylim": (0, 100), "values": ss.ORIGINAL}
NUMERIC = re.compile(r"^-?\d+(\.\d+)?$")


# ---------------------------------------------------------------------------------------------- image primitives
def isred(c):  # established S5/Phase 4A detector predicate
    return c[0] > 200 and c[1] < 80 and c[2] < 80


class Img:
    def __init__(self, path: Path):
        self.w, self.h, self.rows = ss.read_png_rgb(path)

    def px(self, x, y):
        r = self.rows[y]
        return (r[3 * x], r[3 * x + 1], r[3 * x + 2])

    def ink(self, x, y):  # ink = any pixel that is not pure white
        return 0 <= x < self.w and 0 <= y < self.h and self.px(x, y) != (255, 255, 255)


def longest_run(flags):
    best = cur = 0
    for v in flags:
        cur = cur + 1 if v else 0
        best = max(best, cur)
    return best


def groups(idx):
    out, cur = [], []
    for i in idx:
        if cur and i != cur[-1] + 1:
            out.append(cur)
            cur = []
        cur.append(i)
    if cur:
        out.append(cur)
    return out


def find_frame(im: Img):
    ys = [y for y in range(im.h) if any(im.ink(x, y) for x in range(im.w))]
    y0, y1 = ys[0], ys[-1]
    hr = {y: longest_run([im.ink(x, y) for x in range(im.w)]) for y in range(y0, y1 + 1)}
    M = max(hr.values())
    rows = [y for y, v in hr.items() if v >= M - 1]  # M - 1: floor(TAU_PX)
    xs = [x for x in range(im.w) if any(im.ink(x, y) for y in range(y0, y1 + 1))]
    vr = {x: longest_run([im.ink(x, y) for y in range(y0, y1 + 1)]) for x in range(xs[0], xs[-1] + 1)}
    Mv = max(vr.values())
    cols = [x for x, v in vr.items() if v >= Mv - 1]
    gr, gc = groups(rows), groups(cols)
    res = {"ink_bbox_px": [xs[0], xs[-1], y0, y1], "row_groups": [[g[0], g[-1]] for g in gr], "col_groups": [[g[0], g[-1]] for g in gc]}
    if len(gr) == 2 and len(gc) == 2:
        c = lambda g: sum(g) / len(g)  # noqa: E731
        res.update({"found": True, "top": c(gr[0]), "bottom": c(gr[1]), "left": c(gc[0]), "right": c(gc[1])})
        res["width_px"], res["height_px"] = res["right"] - res["left"], res["bottom"] - res["top"]
    else:
        res["found"] = False
    return res


def red_components(im: Img):
    seen, comps = set(), []
    for y in range(im.h):
        for x in range(im.w):
            if (x, y) in seen or not isred(im.px(x, y)):
                continue
            st, pts = [(x, y)], []
            seen.add((x, y))
            while st:
                a, b = st.pop()
                pts.append((a, b))
                for da in (-1, 0, 1):
                    for db in (-1, 0, 1):
                        n = (a + da, b + db)
                        if n not in seen and 0 <= n[0] < im.w and 0 <= n[1] < im.h and isred(im.px(*n)):
                            seen.add(n)
                            st.append(n)
            comps.append(pts)
    comps.sort(key=lambda p: min(a for a, _ in p))
    out = []
    for p in comps:
        xs, ys = [a for a, _ in p], [b for _, b in p]
        cx, cy = sum(xs) / len(xs), sum(ys) / len(ys)
        out.append({"cx": cx, "cy": cy, "bbox": [min(xs), max(xs), min(ys), max(ys)], "n": len(p),
                    "radius": max(math.hypot(a - cx, b - cy) for a, b in p)})
    return out


def has_hole(im: Img, m, pad=PROBE_PX):
    x0, x1, y0, y1 = m["bbox"][0] - pad, m["bbox"][1] + pad, m["bbox"][2] - pad, m["bbox"][3] + pad
    seen = set()
    st = [(x, y) for x in range(x0, x1 + 1) for y in (y0, y1)] + [(x, y) for y in range(y0, y1 + 1) for x in (x0, x1)]
    while st:
        a, b = st.pop()
        if (a, b) in seen or not (x0 <= a <= x1 and y0 <= b <= y1) or isred(im.px(a, b)):
            continue
        seen.add((a, b))
        st += [(a + 1, b), (a - 1, b), (a, b + 1), (a, b - 1)]
    return sum(1 for a in range(x0, x1 + 1) for b in range(y0, y1 + 1) if not isred(im.px(a, b)) and (a, b) not in seen)


def fit_mapping(markers, values):
    n = len(values)
    out = {}
    for name, key, data in (("x", "cx", ss.X), ("y", "cy", values)):
        mp, md = sum(m[key] for m in markers) / n, sum(data) / n
        b = sum((d - md) * (m[key] - mp) for d, m in zip(data, markers)) / sum((d - md) ** 2 for d in data)
        a = mp - b * md
        out[name] = {"a": a, "b": b, "max_residual_px": max(abs(a + b * d - m[key]) for d, m in zip(data, markers))}
    return out


def tick_runs(im: Img, frame, edge: str):
    """Ink runs along a frame edge, probing PROBE_PX inside and outside the frame line centre. Returns sorted run centres."""
    centres = []
    if edge in ("left", "bottom"):
        for side in (-1, 1):
            if edge == "left":
                col = round(frame["left"]) + side * PROBE_PX
                flags = [(y, im.ink(col, y)) for y in range(round(frame["top"]) - 3, round(frame["bottom"]) + 4)]
            else:
                row = round(frame["bottom"]) + side * PROBE_PX
                flags = [(x, im.ink(x, row)) for x in range(round(frame["left"]) - 3, round(frame["right"]) + 4)]
            run = []
            for i, v in flags + [(None, False)]:
                if v:
                    run.append(i)
                elif run:
                    centres.append((side, (run[0] + run[-1]) / 2))
                    run = []
    return sorted(centres, key=lambda t: t[1])


# ---------------------------------------------------------------------------------------------- text (Ghostscript XML)
def gs_xml(pdf: Path, name: str) -> str:
    work = ROOT / "data" / "pilot_work" / "s8_calibration" / name
    cc.fresh_dir(work)
    work.mkdir(parents=True)
    shutil.copyfile(pdf, work / "case.pdf")
    calls: list = []
    cc.docker_run(f"s8-cal-{name}", work, ["gs", "-dSAFER", "-dBATCH", "-dNOPAUSE", "-sDEVICE=txtwrite", "-dTextFormat=0",
                                           "-sOutputFile=out.xml", "case.pdf"], calls)
    return (work / "out.xml").read_text(encoding="utf-8", errors="replace")


def parse_spans(xml: str):
    spans = []
    for m in re.finditer(r'<span bbox="(-?\d+) (-?\d+) (-?\d+) (-?\d+)" font="[^"]*" size="([\d.]+)">\s*((?:<char[^>]*/>\s*)+)</span>', xml):
        x0, y0, x1, y1, size = int(m[1]), int(m[2]), int(m[3]), int(m[4]), float(m[5])
        chars = re.findall(r'<char bbox="(-?\d+) (-?\d+) (-?\d+) (-?\d+)" c="([^"]*)"', m[6])
        text = "".join(c[4] for c in chars)
        vertical = x0 == x1 and y0 != y1
        spans.append({"text": text, "x0": x0, "x1": x1, "y0": y0, "y1": y1, "size": size, "vertical": vertical,
                      "upward": vertical and y1 < y0})
    return spans


def join_adjacent(spans):
    """Concatenate spans on the same baseline (horizontal) / same x (vertical) when the gap is <= DELTA_PT."""
    out = []
    horiz = sorted([s for s in spans if not s["vertical"]], key=lambda s: (s["y0"], s["x0"]))
    for s in horiz:
        if out and not out[-1]["vertical"] and out[-1]["y0"] == s["y0"] and s["x0"] - out[-1]["x1"] <= DELTA_PT:
            o = out[-1]
            o.update({"text": o["text"] + s["text"], "x1": s["x1"]})
        else:
            out.append(dict(s))
    vert = sorted([s for s in spans if s["vertical"]], key=lambda s: (s["x0"], -s["y0"] if s["upward"] else s["y0"]))
    cur = None
    for s in vert:
        if cur and cur["x0"] == s["x0"] and cur["upward"] == s["upward"] and abs(s["y0"] - cur["y1"]) <= DELTA_PT:
            cur.update({"text": cur["text"] + s["text"], "y1": s["y1"]})
        else:
            if cur:
                out.append(cur)
            cur = dict(s)
    if cur:
        out.append(cur)
    return out


def classify_text(strings, frame):
    L, R, T, B = (frame[k] / PX_PER_PT for k in ("left", "right", "top", "bottom"))
    res = {"x_tick_labels": [], "y_tick_labels": [], "x_label_candidates": [], "y_label_candidates": [], "interior_numeric": [], "other": []}
    for s in strings:
        xmin, xmax = min(s["x0"], s["x1"]), max(s["x0"], s["x1"])
        ymin, ymax = min(s["y0"], s["y1"]), max(s["y0"], s["y1"])
        numeric = bool(NUMERIC.match(s["text"]))
        if xmax <= L + DELTA_PT:  # entirely left of the frame
            (res["y_tick_labels"] if numeric and not s["vertical"] else res["y_label_candidates"]).append(s)
        elif ymin > B and not s["vertical"]:  # below the frame
            (res["x_tick_labels"] if numeric else res["x_label_candidates"]).append(s)
        elif L < xmin and xmax < R and T < ymin and ymax < B and numeric:
            res["interior_numeric"].append(s)
        else:
            res["other"].append(s)
    return res


def segment_coverage(im: Img, markers, spans):
    Rm = max(m["radius"] for m in markers) + TAU_PX
    res = []
    for i in range(len(markers) - 1):
        a, b = markers[i], markers[i + 1]
        n = int(math.hypot(b["cx"] - a["cx"], b["cy"] - a["cy"]))
        tot = ink = exc = 0
        for s in range(n + 1):
            x, y = a["cx"] + (b["cx"] - a["cx"]) * s / n, a["cy"] + (b["cy"] - a["cy"]) * s / n
            if math.hypot(x - a["cx"], y - a["cy"]) <= Rm or math.hypot(x - b["cx"], y - b["cy"]) <= Rm:
                continue
            if any((min(t["x0"], t["x1"]) - DELTA_PT) * PX_PER_PT <= x <= (max(t["x0"], t["x1"]) + DELTA_PT) * PX_PER_PT
                   and (max(t["y0"], t["y1"]) - t["size"] - DELTA_PT) * PX_PER_PT <= y <= (max(t["y0"], t["y1"]) + DELTA_PT) * PX_PER_PT
                   for t in spans if not t["vertical"]):
                exc += 1
                continue
            tot += 1
            if any(im.ink(round(x) + dx, round(y) + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)):
                ink += 1
        res.append({"segment": f"{i + 1}-{i + 2}", "eligible_samples": tot, "excluded_by_text_boxes": exc, "inked": ink})
    return res


def label_geometry(markers, strings, values):
    rows = []
    for k, (m, v) in enumerate(zip(markers, values)):
        cands = [s for s in strings if not s["vertical"] and NUMERIC.match(s["text"]) and float(s["text"]) == float(v)]
        cx_pt, cy_pt = m["cx"] / PX_PER_PT, m["cy"] / PX_PER_PT
        r = {"point": k + 1, "value": v, "n_matching_strings": len(cands)}
        if len(cands) == 1:
            s = cands[0]
            baseline = max(s["y0"], s["y1"])
            r.update({"baseline_pt": baseline, "marker_centre_y_pt": round(cy_pt, 2), "above_margin_pt": round(cy_pt - DELTA_PT - baseline, 2),
                      "label_x_pt": [s["x0"], s["x1"]], "marker_centre_x_pt": round(cx_pt, 2),
                      "horizontal_margin_pt": round(min(cx_pt - (s["x0"] - DELTA_PT), (s["x1"] + DELTA_PT) - cx_pt), 2)})
        rows.append(r)
    return rows


# ---------------------------------------------------------------------------------------------- configured dimensions (static)
UNITS_CM = {"cm": 1.0, "mm": 0.1, "in": 2.54, "pt": 2.54 / 72.27, "bp": 2.54 / 72.0}
SCALING_TOKENS = ["\\resizebox", "\\scalebox", "transform shape", "scale=", "unit vector ratio"]  # anywhere in the source (outside comments)
AXIS_SCALING_KEYS = ["x", "y", "xscale", "yscale", "scale", "unit vector ratio"]  # keys inside the \begin{axis}[...] list


def axis_options(src: str):
    src = "\n".join(re.sub(r"(?<!\\)%.*", "", l) for l in src.splitlines())
    m = re.search(r"\\begin\{axis\}\s*\[", src)
    if not m:
        return None, src
    i, depth, buf = m.end(), 0, []
    while i < len(src):
        c = src[i]
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
        elif c == "]" and depth == 0:
            break
        buf.append(c)
        i += 1
    parts, cur, d = [], [], 0
    for c in "".join(buf):
        d += (c == "{") - (c == "}")
        if c == "," and d == 0:
            parts.append("".join(cur).strip())
            cur = []
        else:
            cur.append(c)
    parts.append("".join(cur).strip())
    opts = {}
    for p in parts:
        if p:
            k, _, v = p.partition("=")
            opts[k.strip()] = v.strip()
    return opts, src


def to_cm(v: str):
    m = re.fullmatch(r"([0-9]*\.?[0-9]+)\s*(cm|mm|in|pt|bp)", v or "")
    return float(m[1]) * UNITS_CM[m[2]] if m else None


def config_class(src: str) -> dict:
    opts, text = axis_options(src)
    if opts is None:
        return {"class": "NOT_DETERMINABLE", "reason": "no \\begin{axis}[...] option list found"}
    w, h = to_cm(opts.get("width", "")), to_cm(opts.get("height", ""))
    scale_only = "scale only axis" in opts
    other_scaling = [k for k in AXIS_SCALING_KEYS if k in opts] + [t for t in SCALING_TOKENS if t in text]
    info = {"width_cm": w, "height_cm": h, "scale_only_axis": scale_only, "other_scaling": other_scaling}
    if "width" not in opts or "height" not in opts:
        return {**info, "class": "INCONSISTENT", "reason": "width and/or height not set (PGFPlots defaults differ from 8 x 6 cm)"}
    if w is None or h is None:
        return {**info, "class": "NOT_DETERMINABLE", "reason": "width/height not a plain dimension"}
    dims_ok = abs(w - 8.0) <= 1e-3 and abs(h - 6.0) <= 1e-3
    if dims_ok and not other_scaling:
        return {**info, "class": "CONSISTENT_B" if scale_only else "CONSISTENT_A"}
    return {**info, "class": "INCONSISTENT", "reason": "dimensions differ from 8 x 6 cm or a scaling construct is present"}


def main() -> int:
    for p in (REFDIR / "reference.png", REFDIR / "reference.pdf", REFDIR / "figure.tex"):
        assert p.is_file()
    im = Img(REFDIR / "reference.png")
    frame = find_frame(im)
    assert frame["found"], frame
    markers = red_components(im)
    assert len(markers) == len(ss.X), len(markers)
    fit = fit_mapping(markers, EXPECTED["values"])
    xml = gs_xml(REFDIR / "reference.pdf", "reference")
    spans = parse_spans(xml)
    strings = join_adjacent(spans)
    zones = classify_text(strings, frame)
    ticks_left, ticks_bottom = tick_runs(im, frame, "left"), tick_runs(im, frame, "bottom")
    ypos = lambda v: fit["y"]["a"] + fit["y"]["b"] * v  # noqa: E731
    xpos = lambda v: fit["x"]["a"] + fit["x"]["b"] * v  # noqa: E731
    edges_data = {"left": (frame["left"] - fit["x"]["a"]) / fit["x"]["b"], "right": (frame["right"] - fit["x"]["a"]) / fit["x"]["b"],
                  "top": (frame["top"] - fit["y"]["a"]) / fit["y"]["b"], "bottom": (frame["bottom"] - fit["y"]["a"]) / fit["y"]["b"]}
    out = {
        "protocol": "synthetic_csv_S8_protocol_v1", "reference_only": True,
        "inputs": {"png": "benchmark/pilot/reference/synthetic_csv/reference.png", "pdf": "benchmark/pilot/reference/synthetic_csv/reference.pdf",
                   "source": "benchmark/pilot/reference/synthetic_csv/figure.tex"},
        "constants": {"dpi": DPI, "px_per_pt": PX_PER_PT, "px_per_cm": PX_PER_CM, "tau_px": TAU_PX, "size_tol_px": SIZE_TOL_PX,
                      "size_tol_cm": SIZE_TOL_PX / PX_PER_CM, "delta_pt": DELTA_PT, "probe_px": PROBE_PX},
        "frame": {**frame, "width_cm": frame["width_px"] / PX_PER_CM, "height_cm": frame["height_px"] / PX_PER_CM},
        "hypotheses_frame_px": {"A_reference_pgfplots_default": [frame["width_px"], frame["height_px"]],
                                "B_literal_frame_8x6cm": [8 * PX_PER_CM, 6 * PX_PER_CM]},
        "ink_bbox_cm_informational": [(frame["ink_bbox_px"][1] - frame["ink_bbox_px"][0] + 1) / PX_PER_CM,
                                      (frame["ink_bbox_px"][3] - frame["ink_bbox_px"][2] + 1) / PX_PER_CM],
        "markers": [{"cx": round(m["cx"], 2), "cy": round(m["cy"], 2), "radius_px": round(m["radius"], 2), "hole_pixels": has_hole(im, m)} for m in markers],
        "mapping_fit": {k: {kk: round(vv, 4) for kk, vv in v.items()} for k, v in fit.items()},
        "frame_edges_in_data_units": {k: round(v, 3) for k, v in edges_data.items()}, "expected_limits": {"xlim": [0, 7], "ylim": [0, 100]},
        "range_edge_residuals_px": {"left": round(abs(frame["left"] - xpos(0)), 3), "right": round(abs(frame["right"] - xpos(7)), 3),
                                    "top": round(abs(frame["top"] - ypos(100)), 3), "bottom": round(abs(frame["bottom"] - ypos(0)), 3)},
        "strings": {"x_tick_labels": [s["text"] for s in zones["x_tick_labels"]], "y_tick_labels": [s["text"] for s in zones["y_tick_labels"]],
                    "x_label_candidates": [s["text"] for s in zones["x_label_candidates"]], "y_label_candidates": [s["text"] for s in zones["y_label_candidates"]],
                    "interior_numeric": [s["text"] for s in zones["interior_numeric"]], "other": [s["text"] for s in zones["other"]]},
        "tick_mark_runs_px": {"left_edge_run_centres": [c for _, c in ticks_left], "left_edge_sides": [s for s, _ in ticks_left],
                              "bottom_edge_run_centres": [c for _, c in ticks_bottom], "bottom_edge_sides": [s for s, _ in ticks_bottom],
                              "expected_y_positions": [round(ypos(v), 2) for v in ss.YTICKS], "expected_x_positions": [round(xpos(v), 2) for v in ss.X],
                              "frame_side_columns": [frame["left"], frame["right"]]},
        "segment_coverage": segment_coverage(im, markers, spans),
        "label_geometry": label_geometry(markers, [s for s in strings], EXPECTED["values"]),
        "configured_dimensions_reference_source": config_class((REFDIR / "figure.tex").read_text(encoding="utf-8")),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({k: out[k] for k in ("frame", "hypotheses_frame_px", "range_edge_residuals_px", "strings", "segment_coverage", "configured_dimensions_reference_source")}, indent=1)[:3500])
    return 0


if __name__ == "__main__":
    sys.exit(main())
