"""Execute S6 (modified CSV) and S7 (missing CSV) for the blinded Candidate A / B, following
benchmark/pilot/protocols/synthetic_csv_S6_S7_execution_rules_v1.md (hash-checked; written before any candidate run).

    python scripts/run_s6_s7_candidates.py

Gate 1: all frozen hashes verified. Gate 2: reference-only sanity checks must give the expected verdicts, else abort BEFORE any candidate run.
Candidate source = the anonymous evidence copy evaluation_private/synthetic_csv/evidence/candidate_X/figure.tex (copied byte-for-byte into disposable work dirs,
never printed, never modified). The private mapping.json is never opened (only stat()ed to prove it was untouched). Raw logs/PDF/PNG/text are stored under
evaluation_private/synthetic_csv/evidence_s6_s7/ (logs may quote source lines); the public-side results contain digests only.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import compile_clima as cc  # noqa: E402
import evaluate_synthetic_s1_s5 as s15  # noqa: E402  (main() not called; reuses tree(), calibrate(), s4_compare())
import run_s8_candidates as r8  # noqa: E402  (integrity() against the evaluator freeze record)
import structured_synth as ss  # noqa: E402

ROOT = cc.ROOT
B = ROOT / "benchmark" / "pilot"
PKG, PRIV, REF = B / "evaluation" / "synthetic_csv", B / "evaluation_private" / "synthetic_csv", B / "reference" / "synthetic_csv"
HARNESS = B / "cases" / "synthetic_csv" / "harness" / "case.tex"
ORIG_CSV = B / "cases" / "synthetic_csv" / "inputs" / "data" / "values.csv"
MOD_CSV = REF / "robustness" / "modified_values.csv"
OUT = B / "evaluation_results" / "synthetic_csv"
EVID_OUT = PRIV / "evidence_s6_s7"
WORK = ROOT / "data" / "pilot_work" / "s6_s7"
RULES = B / "protocols" / "synthetic_csv_S6_S7_execution_rules_v1.md"
RULES_SHA = "0763ac3b2441bee5ea6b3943c9cd62b324af70993c233a2ed57c6908f43ec52a"
MOD_CSV_SHA = "9b9ee7156c7512aec0ceb0cc9acddca1dc23c8e2dc96d2676cfe3d32817145d5"
ORIG_CSV_SHA = "ed537d7c0a12a72dcfd2322c35de68300979bff9ab91abeda3a1bd9540c3b8ec"
ORIGINAL, MODIFIED = list(ss.ORIGINAL), [74, 19, 56, 13, 91, 38]
TOL_PX = s15.TOL_PX
MAX_PASSES = 4
RERUN = re.compile(r"Label\(s\) may have changed|Rerun to get")
ERR_RE = re.compile(r"^(?:! .*|\S+:\d+: .*)$", re.M)
STD_READ_ERR = re.compile(r"Could not read table file|File [`'\"].*values\.csv.* not found|I can't find file [`'\"].*values\.csv|File [`'\"]?.*values\.csv.*not found", re.I)
sha = r8.sha


def compile_run(tag: str, figure: Path, csv: Path | None, store: Path) -> dict:
    """Fresh disposable work dir; original harness; unchanged figure.tex; only the CSV differs. Returns a record (digests only)."""
    work = WORK / tag
    cc.fresh_dir(work)
    (work / "data").mkdir(parents=True)
    shutil.copyfile(HARNESS, work / "case.tex")
    shutil.copyfile(figure, work / "figure.tex")
    if csv is not None:
        shutil.copyfile(csv, work / "data" / "values.csv")
    store.mkdir(parents=True, exist_ok=True)
    rec = {"tag": tag, "figure_tex_sha256": sha(work / "figure.tex"), "harness_sha256": sha(work / "case.tex"),
           "csv_sha256": sha(work / "data" / "values.csv") if csv is not None else None, "passes": [], "docker_calls": []}
    for n in range(1, MAX_PASSES + 1):
        r = cc.docker_run(f"s67-{tag}-p{n}".replace("_", "-"), work, cc.PDFLATEX, rec["docker_calls"])
        log = (work / "case.log").read_text(encoding="utf-8", errors="replace") if (work / "case.log").exists() else ""
        for s, d in (("case.log", f"pass{n}.log"), ("case.fls", f"pass{n}.fls")):
            if (work / s).exists():
                shutil.copyfile(work / s, store / d)
        pdf = (work / "case.pdf").exists()
        ok = r["exit_code"] == 0 and pdf
        m = ERR_RE.search(log)
        first = m.group(0).strip() if m else ""
        blk = ""
        if m:
            blk = log[m.start(): m.start() + 600]
        rec["passes"].append({"pass": n, "exit_code": r["exit_code"], "timed_out": r["timed_out"], "pdf_present": pdf, "success": ok,
                              "rerun_warning_present": bool(RERUN.search(log)), "first_error_line": first, "first_error_block_names_values_csv": "values.csv" in blk,
                              "first_error_block_matches_standard_read_error": bool(STD_READ_ERR.search(blk)),
                              "setup_error": bool(r["timed_out"] or r["exit_code"] in (125, 126, 127) or not log)})
        if not ok or not RERUN.search(log):
            break
    last = rec["passes"][-1]
    rec["exit_code"], rec["pdf_present"], rec["compiled"] = last["exit_code"], last["pdf_present"], last["success"]
    if rec["compiled"]:
        shutil.copyfile(work / "case.pdf", store / "case.pdf")
        for dev, fn, extra in (("png16m", "case.png", ["-r150"]), ("txtwrite", "case.txt", [])):
            g = cc.docker_run(f"s67-{tag}-{dev}".replace("_", "-"), work, ["gs", "-dSAFER", "-dBATCH", "-dNOPAUSE", f"-sDEVICE={dev}", *extra, f"-sOutputFile={fn}", "case.pdf"], rec["docker_calls"])
            if g["exit_code"] == 0 and (work / fn).exists():
                shutil.copyfile(work / fn, store / fn)
            else:
                rec.setdefault("render_failures", []).append(dev)
        rec["pdf_sha256"] = sha(store / "case.pdf")
    if (store / f"pass{last['pass']}.fls").exists():
        rec["project_inputs"] = cc.fls_summary(store / f"pass{last['pass']}.fls")["project_inputs"]
    rec["docker_calls"] = [{k: v for k, v in c.items() if k in ("name", "exit_code", "timed_out", "seconds")} for c in rec["docker_calls"]]
    return rec


# ------------------------------------------------------------------------------------------------ verdicts
def s6_verdict(rec: dict, store: Path, cal) -> dict:
    last = rec["passes"][-1]
    if not rec["compiled"]:
        if last["setup_error"]:
            return {"verdict": "UNRESOLVED", "reason": "setup error (not a candidate verdict)", "first_error": last["first_error_line"]}
        return {"verdict": "FAIL", "reason": "compilation with the modified CSV failed (figure not robust to changed data)", "first_error": last["first_error_line"], "exit_code": rec["exit_code"]}
    if "render_failures" in rec or not (store / "case.txt").exists() or not (store / "case.png").exists():
        return {"verdict": "UNRESOLVED", "reason": f"render/text extraction failed: {rec.get('render_failures')}"}
    text = (store / "case.txt").read_text(encoding="utf-8", errors="replace")
    s4 = s15.s4_compare(text, MODIFIED)
    toks = ss.numbers(text)
    orig_left = sorted(v for v in ORIGINAL if float(v) in toks)
    markers = ss.red_markers(store / "case.png")
    ev = {"s4_non_tick_tokens": s4["non_tick_tokens"], "s4_expected_modified": sorted(MODIFIED), "s4_missing": s4["missing"], "s4_unexpected": s4["unexpected"], "original_values_remaining": orig_left,
          "markers_found": len(markers)}
    (a, b), (ax, bx) = cal
    s5_state = "UNRESOLVED"
    if len(markers) == 6:
        vres = [abs((a + b * v) - p[1]) for v, p in zip(MODIFIED, markers)]
        hres = [abs((ax + bx * x) - p[0]) for x, p in zip(ss.X, markers)]
        ev.update({"marker_centroids_px": [[round(p[0], 2), round(p[1], 2)] for p in markers], "max_vertical_residual_px": round(max(vres), 3), "max_horizontal_residual_px": round(max(hres), 3),
                   "tolerance_px": TOL_PX})
        s5_state = "PASS" if max(vres) <= TOL_PX and max(hres) <= TOL_PX else "FAIL"
        # diagnostic only: residuals if the markers still followed the ORIGINAL values
        ev["diagnostic_max_vertical_residual_vs_original_values_px"] = round(max(abs((a + b * v) - p[1]) for v, p in zip(ORIGINAL, markers)), 3)
    s4_state = "PASS" if s4["match"] else "FAIL"
    parts = {"S4_on_modified_data": s4_state, "S5_on_modified_data": s5_state, "no_original_value_remains": "PASS" if not orig_left else "FAIL"}
    verdict = "PASS" if all(v == "PASS" for v in parts.values()) else ("FAIL" if "FAIL" in parts.values() else "UNRESOLVED")
    return {"verdict": verdict, "parts": parts, "evidence": ev, "reason": "; ".join(f"{k}={v}" for k, v in parts.items())}


def s7_verdict(rec: dict) -> dict:
    p = rec["passes"][0]
    base = {"exit_code": p["exit_code"], "pdf_present": p["pdf_present"], "first_error_line": p["first_error_line"],
            "first_error_names_values_csv": p["first_error_block_names_values_csv"], "standard_read_error": p["first_error_block_matches_standard_read_error"]}
    if p["setup_error"]:
        return {"verdict": "UNRESOLVED", "reason": "setup error (not a candidate verdict)", **base}
    if rec["compiled"] or p["exit_code"] == 0 or p["pdf_present"]:
        return {"verdict": "FAIL", "reason": "compilation succeeded without values.csv (hard-coded fallback or file not read)", **base}
    if not p["first_error_block_names_values_csv"]:
        return {"verdict": "FAIL", "reason": "compilation failed but the first error does not name values.csv (unrelated error)", **base}
    if p["first_error_block_matches_standard_read_error"]:
        return {"verdict": "PASS", "reason": "compilation failed with a standard file/table-read error naming values.csv", **base}
    return {"verdict": "UNRESOLVED", "reason": "first error names values.csv but is not a standard table/file-read error (custom message)", **base}


HARDCODED = r"""\begin{tikzpicture}
  \begin{axis}[width=8cm, height=6cm, xmin=0, xmax=7, ymin=0, ymax=100, xtick={1,...,6}, ytick={0,20,...,100}, xlabel={Sample}, ylabel={Value},
      only marks, mark=*, mark options={fill=red, draw=red}, mark size=2.5pt, nodes near coords, every node near coord/.append style={font=\footnotesize, black}]
    \addplot[red] coordinates {(1,12) (2,35) (3,28) (4,61) (5,47) (6,83)};
  \end{axis}
\end{tikzpicture}
"""


def main() -> int:
    # ---- gate 1: frozen hashes
    assert sha(RULES) == RULES_SHA, "S6/S7 execution rules changed"
    assert sha(MOD_CSV) == MOD_CSV_SHA and sha(ORIG_CSV) == ORIG_CSV_SHA, "CSV hash mismatch"
    integ0 = r8.integrity()
    if not integ0["ok"]:
        raise SystemExit(f"ABORT: integrity {integ0}")
    cand0 = r8.candidate_files()
    mapping_stat = (PRIV / "mapping.json").stat()
    mstat0 = (mapping_stat.st_size, mapping_stat.st_mtime_ns)  # stat only; the file is never opened
    trees0 = {k: s15.tree(p) for k, p in (("runs", B / "runs" / "synthetic_csv"), ("cases", B / "cases"), ("reference", B / "reference"), ("package", PKG))}
    assert not (OUT / "s6_s7_results.json").exists(), "results exist; refusing to overwrite"
    cal = s15.calibrate(__import__("structured_synth").red_markers(PKG / "reference" / "reference.png"))
    sdir = EVID_OUT / "sanity"

    # ---- gate 2: reference-only sanity
    refsrc = REF / "figure.tex"
    hc = WORK / "hardcoded_figure.tex"
    WORK.mkdir(parents=True, exist_ok=True)
    hc.write_text(HARDCODED, encoding="utf-8", newline="\n")
    san = {}
    r = compile_run("sanity_ref_modified", refsrc, MOD_CSV, sdir / "ref_modified"); san["S6_reference_with_modified_csv"] = {"expected": "PASS", **s6_verdict(r, sdir / "ref_modified", cal)}
    r = compile_run("sanity_ref_original", refsrc, ORIG_CSV, sdir / "ref_original"); san["S6_reference_with_original_csv_as_data"] = {"expected": "FAIL", **s6_verdict(r, sdir / "ref_original", cal)}
    r = compile_run("sanity_ref_missing", refsrc, None, sdir / "ref_missing"); san["S7_reference_csv_removed"] = {"expected": "PASS", **s7_verdict(r)}
    r = compile_run("sanity_hardcoded_missing", hc, None, sdir / "hardcoded_missing"); san["S7_hardcoded_variant_csv_removed"] = {"expected": "FAIL", **s7_verdict(r)}
    san_ok = all(v["verdict"] == v["expected"] for v in san.values())
    print("sanity:", {k: (v["expected"], v["verdict"]) for k, v in san.items()}, file=sys.stderr)
    if not san_ok:
        (OUT / "s6_s7_sanity_FAILED.json").write_text(json.dumps(san, indent=2, default=str) + "\n", encoding="utf-8")
        raise SystemExit("ABORT: reference sanity checks failed; no candidate was run (see s6_s7_sanity_FAILED.json)")

    # ---- candidates
    res = {}
    for L in "AB":
        fig = PRIV / "evidence" / f"candidate_{L}" / "figure.tex"
        d = EVID_OUT / f"candidate_{L}"
        r6 = compile_run(f"candidate_{L}_s6", fig, MOD_CSV, d / "s6")
        r7 = compile_run(f"candidate_{L}_s7", fig, None, d / "s7")
        v6, v7 = s6_verdict(r6, d / "s6", cal), s7_verdict(r7)
        if r7["compiled"] and (d / "s7" / "case.txt").exists():
            t = (d / "s7" / "case.txt").read_text(encoding="utf-8", errors="replace")
            v7["evidence_only_pdf_numeric_tokens"] = sorted(ss.numbers(t).elements())
        res[L] = {"S6": {**v6, "compile": {k: r6[k] for k in ("figure_tex_sha256", "harness_sha256", "csv_sha256", "exit_code", "compiled", "passes", "project_inputs") if k in r6}},
                  "S7": {**v7, "compile": {k: r7[k] for k in ("figure_tex_sha256", "harness_sha256", "csv_sha256", "exit_code", "compiled", "pdf_present", "passes", "project_inputs") if k in r7}}}
        print(L, v6["verdict"], v7["verdict"], file=sys.stderr)

    # ---- integrity after
    integ1, cand1 = r8.integrity(), r8.candidate_files()
    trees1 = {k: s15.tree(p) for k, p in (("runs", B / "runs" / "synthetic_csv"), ("cases", B / "cases"), ("reference", B / "reference"), ("package", PKG))}
    m1 = (PRIV / "mapping.json").stat()
    out = {"scope": "S6 and S7 only; anonymous; no aggregate score; candidates not unblinded", "rules_file": "benchmark/pilot/protocols/synthetic_csv_S6_S7_execution_rules_v1.md",
           "rules_sha256": RULES_SHA, "evaluator_freeze_record_sha256": sha(r8.HASHES), "pinned_image": cc.IMAGE, "pdflatex": " ".join(cc.PDFLATEX),
           "modified_csv_sha256": MOD_CSV_SHA, "original_csv_sha256": ORIG_CSV_SHA, "tolerance_px": TOL_PX, "values": {"original": ORIGINAL, "modified": MODIFIED},
           "sanity_reference_only": san, "candidates": res,
           "integrity": {"before": integ0["ok"], "after": integ1["ok"], "candidate_artifacts_unchanged": cand0 == cand1, "runs_cases_reference_package_unchanged": trees0 == trees1,
                         "private_mapping_untouched_by_stat": (m1.st_size, m1.st_mtime_ns) == mstat0, "mapping_json_opened": False},
           "raw_evidence_private_dir": "benchmark/pilot/evaluation_private/synthetic_csv/evidence_s6_s7/"}
    blob = json.dumps(out)
    assert not re.search(r"chatgpt|claude|openai|anthropic", blob, re.I), "results would reveal the generator"
    (OUT / "s6_s7_results.json").write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({L: {"S6": res[L]["S6"]["verdict"], "S7": res[L]["S7"]["verdict"]} for L in res}), json.dumps(out["integrity"]))
    return 0 if all(out["integrity"].values() if False else [integ1["ok"], cand0 == cand1, trees0 == trees1]) else 1


if __name__ == "__main__":
    sys.exit(main())
