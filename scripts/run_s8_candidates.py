"""Run the FROZEN S8 evaluator on the blinded Candidate A / B packages (anonymous). Does not modify the evaluator.

    python scripts/run_s8_candidates.py

Inputs per candidate X: evaluation/synthetic_csv/candidates/candidate_X.{png,pdf}; evaluation_private/synthetic_csv/evidence/candidate_X/figure.tex
(read mechanically by the evaluator for S8.4 only, never printed). The private mapping.json is never opened. S1 = PASS for both (recorded S1-S5 result, hash-pinned elsewhere).
Outputs (new files) in benchmark/pilot/evaluation_results/synthetic_csv/: s8_results.json, s8_candidate_{A,B}.json, s8_report.md, s8_candidate_{A,B}.xml
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import evaluate_synthetic_s8 as ev  # noqa: E402  (verifies protocol + calibration hashes on import)

ROOT = ev.ROOT
PKG = ROOT / "benchmark/pilot/evaluation/synthetic_csv/candidates"
EVID = ROOT / "benchmark/pilot/evaluation_private/synthetic_csv/evidence"
OUT = ROOT / "benchmark/pilot/evaluation_results/synthetic_csv"
HASHES = ROOT / "benchmark/pilot/evaluator_validation/S8_EVALUATOR_HASHES.json"
ORIG = {"benchmark/pilot/evaluation_results/synthetic_csv/s1_s5_results.json": "c718b1d4a6fbd5d22dd457ff5d03befa8a725bad9399c339f6aa295333a90c04",
        "benchmark/pilot/evaluation/synthetic_csv/manifest.json": "7af32f045d5eac63e1c478bba0ca8ad7dd10adb3ec84db71d6731b6928f4bb24",
        "benchmark/pilot/reference/synthetic_csv/evaluation.json": "54e1d5d4f2a271344e836aaa0218d756a3bb93cf23e8ad466f8024e97bf1fa5e",
        "benchmark/pilot/cases/synthetic_csv/prompt.md": "bdb8149f4f82d9d0d41ae75a674ab2da45bd56da109ce9649ede867b1be7c5e2"}


def sha(p) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def candidate_files():
    f = {}
    for c in "AB":
        for p in (PKG / f"candidate_{c}.png", PKG / f"candidate_{c}.pdf", EVID / f"candidate_{c}" / "figure.tex"):
            f[p.relative_to(ROOT).as_posix()] = sha(p)
    return f


def integrity() -> dict:
    rec = json.loads(HASHES.read_text(encoding="utf-8"))
    bad = {k: sha(ROOT / k) for k, v in rec["files"].items() if sha(ROOT / k) != v}
    bad.update({k: sha(ROOT / k) for k, v in rec["protocol_inputs_verified"].items() if sha(ROOT / k) != v})
    bad.update({k: sha(ROOT / k) for k, v in ORIG.items() if sha(ROOT / k) != v})
    return {"evaluator_freeze_record_files_checked": len(rec["files"]), "mismatches": bad, "ok": not bad}


def main() -> int:
    pre_int, pre_cand = integrity(), candidate_files()
    if not pre_int["ok"]:
        raise SystemExit(f"ABORT: integrity mismatch before evaluation: {pre_int}")
    res = {}
    for c in "AB":
        xml, note = ev.extract_xml(PKG / f"candidate_{c}.pdf", f"candidate_{c}")
        if xml:
            (OUT / f"s8_candidate_{c}.xml").write_text(xml, encoding="utf-8", newline="\n")
        r = ev.evaluate(PKG / f"candidate_{c}.png", PKG / f"candidate_{c}.pdf", EVID / f"candidate_{c}" / "figure.tex", xml, f"candidate_{c}", "PASS", note)
        (OUT / f"s8_candidate_{c}.json").write_text(json.dumps(r, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        res[c] = r
        print(c, json.dumps({"S8": r["S8"]["verdict"], **{k: v["verdict"] for k, v in r["subcriteria"].items()}}))
    post_int, post_cand = integrity(), candidate_files()
    out = {"protocol": ev.PROTOCOL_ID, **ev.FROZEN, "evaluator_sha256": sha(ROOT / "scripts/evaluate_synthetic_s8.py"),
           "evaluator_freeze_record": "benchmark/pilot/evaluator_validation/S8_EVALUATOR_HASHES.json", "evaluator_freeze_record_sha256": sha(HASHES),
           "anonymous": True, "no_aggregate_score": True, "candidates": {c: {"S8": r["S8"]["verdict"], "subcriteria": {k: {"verdict": v["verdict"], "reason": v["reason"]} for k, v in r["subcriteria"].items()},
                                                                         "result_file": f"benchmark/pilot/evaluation_results/synthetic_csv/s8_candidate_{c}.json"} for c, r in res.items()},
           "integrity_before": pre_int, "integrity_after": post_int, "candidate_artifacts_unchanged": pre_cand == post_cand, "candidate_artifact_sha256": post_cand}
    (OUT / "s8_results.json").write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return 0 if post_int["ok"] and pre_cand == post_cand else 1


if __name__ == "__main__":
    sys.exit(main())
