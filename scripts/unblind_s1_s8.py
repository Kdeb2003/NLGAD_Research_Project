"""Unblind the finished anonymous synthetic_csv pilot (authorised by the researchers after Phase 5I).

    python scripts/unblind_s1_s8.py

Verifies final_results_hashes.json first, opens the private mapping, writes NEW files only (the anonymous results are never modified):
unblinded_s1_s8_results.json, unblinded_s1_s8_table.md, and the S7 log check used by the clarification addendum. No aggregate score, no ranking.
"""
import hashlib, json, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "benchmark/pilot/evaluation_results/synthetic_csv"
P = ROOT / "benchmark/pilot/evaluation_private/synthetic_csv"
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()  # noqa: E731
fin = json.loads((R / "final_results_hashes.json").read_text(encoding="utf-8"))
bad = [k for k, v in fin["files"].items() if sha(ROOT / k) != v]
if bad:
    raise SystemExit(f"ABORT: anonymous results changed: {bad}")
mp = json.loads((P / "mapping.json").read_text(encoding="utf-8"))
m_sha = sha(P / "mapping.json")
assign = mp["assignment"]
anon = json.loads((R / "s1_s8_results.json").read_text(encoding="utf-8"))
V = anon["verdicts"]
names = {"S1": "compiles, 1 page", "S2": "only permitted inputs", "S3": "no forbidden primitives", "S4": "labels = CSV", "S5": "markers follow data (1.5 px)",
         "S6": "modified CSV", "S7": "missing CSV must fail with table-read error", "S8": "formatting (7 sub-criteria)"}
# S7 log check: does the missing-CSV log contain any warning/error/message about the missing file?
pat = re.compile(r"warning|error|not found|values\.csv|could not|can.t find|\bmissing\b|no such", re.I)
logchk = {}
for L in "AB":
    d = P / "evidence_s6_s7" / f"candidate_{L}"
    lines7 = (d / "s7" / "pass1.log").read_text(encoding="utf-8", errors="replace").splitlines()
    lines6 = (d / "s6" / "pass1.log").read_text(encoding="utf-8", errors="replace").splitlines()
    h7 = [l.strip()[:100] for l in lines7 if pat.search(l) and "file:line:error style" not in l and "pgfplots.errorbars" not in l]
    logchk[L] = {"s7_log_lines": len(lines7), "s7_lines_matching_warning_error_missing_values_csv": h7,
                 "s7_count_of_word_Warning": sum("warning" in l.lower() for l in lines7),
                 "s7_has_pgfplots_reading_values_csv_line": any("PGFPlots: reading" in l for l in lines7),
                 "s6_has_pgfplots_reading_values_csv_line": any("PGFPlots: reading" in l and "values.csv" in l for l in lines6),
                 "s7_output_written_line": next((l for l in lines7 if l.startswith("Output written")), None),
                 "scope": "pass-1 TeX log only (stdout of the container was not stored separately; pdflatex writes the same messages to the log)"}
out = {"unblinded": True, "no_aggregate_score": True, "no_ranking": True, "mapping_sha256": m_sha, "mapping_seed": mp["seed"],
       "assignment": {"Candidate A": assign["A"], "Candidate B": assign["B"]}, "model_versions_recorded": False,
       "anonymous_results_verified_unchanged": True, "verdicts_by_model": {assign[L]: V[L] for L in "AB"},
       "verdicts_anonymous_copy": V, "s7_log_check": logchk}
(R / "unblinded_s1_s8_results.json").write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8", newline="\n")
T = ["# synthetic_csv pilot: unblinded S1-S8 results (generated; do not edit)", "",
     f"Mapping (private, sha256 `{m_sha}`): Candidate A = **{assign['A']}**, Candidate B = **{assign['B']}**. Model versions/settings were not recorded.",
     "Verdicts are identical to the frozen anonymous table (`s1_s8_table.md`). No aggregate score, no ranking, 1 synthetic case: no statistical claim.", "",
     f"| criterion | what | {assign['A']} (was A) | {assign['B']} (was B) |", "|---|---|---|---|"] + [f"| {c} | {names[c]} | {V['A'][c]} | {V['B'][c]} |" for c in names]
(R / "unblinded_s1_s8_table.md").write_text("\n".join(T) + "\n", encoding="utf-8", newline="\n")
assert sha(P / "mapping.json") == m_sha
print("\n".join(T)); print(json.dumps(logchk, indent=1))
