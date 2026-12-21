"""Record (or verify) the SHA-256 of the S8 evaluator, its validation artefacts and the preserved controls.

    python scripts/freeze_s8_evaluator.py            # write benchmark/pilot/evaluator_validation/S8_EVALUATOR_HASHES.json (refuses to overwrite)
    python scripts/freeze_s8_evaluator.py --verify   # recompute and compare; exit 1 on any difference

S8_PROTOCOL_HASHES.json (protocol freeze) is never touched. This is a NEW file for the evaluator freeze.
"""

from __future__ import annotations

import datetime
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VAL = ROOT / "benchmark" / "pilot" / "evaluator_validation"
OUT = VAL / "S8_EVALUATOR_HASHES.json"
CODE = ["scripts/evaluate_synthetic_s8.py", "scripts/build_s8_negative_controls.py", "scripts/validate_s8_evaluator.py",
        "scripts/freeze_s8_evaluator.py", "tests/test_s8_evaluator.py"]
PROTOCOL = {"benchmark/pilot/protocols/synthetic_csv_S8_protocol_v1.md": "7ba0f7748b80d2fe10c5ca4805b868251622e0d484d59c0bacba75f69906dc0f",
            "scripts/s8_reference_calibration.py": "2e51bb9b2225622fd070c6020589f5e1239c15ec37e9c9b443129fd748b3f045",
            "benchmark/pilot/protocols/synthetic_csv_S8_reference_calibration_v1.json": "1bce51102b59fa88fbf63e552e630d0aefaf7b10d348d4785b000e73c315c850"}


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def collect() -> dict:
    files = {}
    for rel in CODE:
        files[rel] = sha(ROOT / rel)
    for p in sorted(VAL.rglob("*")):
        if p.is_file() and p.name != OUT.name:
            files[p.relative_to(ROOT).as_posix()] = sha(p)
    return files


def main() -> int:
    files = collect()
    if "--verify" in sys.argv:
        rec = json.loads(OUT.read_text(encoding="utf-8"))
        bad = {k: (rec["files"].get(k), v) for k, v in files.items() if rec["files"].get(k) != v}
        bad.update({k: (v, None) for k, v in rec["files"].items() if k not in files})
        bad.update({k: (v, sha(ROOT / k)) for k, v in PROTOCOL.items() if sha(ROOT / k) != v})
        print("OK: all hashes match" if not bad else json.dumps(bad, indent=1))
        return 0 if not bad else 1
    if OUT.exists():
        raise SystemExit(f"refusing to overwrite {OUT}")
    val = json.loads((VAL / "validation_results.json").read_text(encoding="utf-8"))
    rec = {"status": "FROZEN", "frozen_at_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "evaluator": "scripts/evaluate_synthetic_s8.py", "evaluator_sha256": files["scripts/evaluate_synthetic_s8.py"],
           "protocol_id": "synthetic_csv_S8_protocol_v1", "protocol_inputs_verified": PROTOCOL,
           "frozen_before": "any candidate render, candidate source, private mapping or candidate-specific S8 measurement was opened; the candidates have NOT been scored",
           "validation": {"reference_all_pass": val["reference"]["all_pass"],
                          "reference_reproduces_calibration": f"{val['reference']['reproduces_calibration']['n_ok']}/{val['reference']['reproduces_calibration']['n_checks']}",
                          "deterministic": val["reference"]["deterministic_two_runs_identical"],
                          "controls_matching_preregistered": f"{val['summary']['n_match_preregistered']}/{val['summary']['n_controls']}",
                          "mismatches": val["summary"]["mismatched_controls"]},
           "note": "Any change to a file listed here requires a new evaluator version, a new hashes file and a research-log entry. Results must cite evaluator_sha256 and the protocol sha256.",
           "files": files}
    OUT.write_text(json.dumps(rec, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {OUT.relative_to(ROOT)} ({len(files)} files); evaluator sha256 {rec['evaluator_sha256']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
