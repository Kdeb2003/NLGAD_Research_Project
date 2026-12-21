"""Generate the S6/S7 report, the complete anonymous S1-S8 table and the final results hash record from the saved JSON results (no hand editing).

    python scripts/report_s1_s8.py

Reads (all anonymous): s1_s5_results.json, s8_results.json, s6_s7_results.json. Does NOT open the private mapping. The only candidate-source access is a mechanical
token COUNT (nothing is printed) to describe why the S7 renders contain no data. No aggregate score.
"""
import hashlib, json, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import structured_synth as ss  # noqa: E402
R = ROOT / "benchmark/pilot/evaluation_results/synthetic_csv"
P = ROOT / "benchmark/pilot/evaluation_private/synthetic_csv"
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()  # noqa: E731
s15 = json.loads((R / "s1_s5_results.json").read_text(encoding="utf-8"))
s8 = json.loads((R / "s8_results.json").read_text(encoding="utf-8"))
s67 = json.loads((R / "s6_s7_results.json").read_text(encoding="utf-8"))
V = {}
for L in "AB":
    V[L] = {c: s15["criteria"][c]["per_candidate"][f"candidate_{L}"]["verdict"] for c in ("S1", "S2", "S3", "S4", "S5")}
    V[L]["S6"], V[L]["S7"] = s67["candidates"][L]["S6"]["verdict"], s67["candidates"][L]["S7"]["verdict"]
    V[L]["S8"] = s8["candidates"][L]["S8"]
assert V["A"]["S3"] == V["B"]["S3"] == "UNRESOLVED"
# mechanical, non-printing diagnostics for S7
diag = {}
for L in "AB":
    src = (P / "evidence" / f"candidate_{L}" / "figure.tex").read_text(encoding="utf-8")
    nc = "\n".join(re.sub(r"(?<!\\)%.*", "", l) for l in src.splitlines())
    diag[L] = {"red_markers_in_S7_render": len(ss.red_markers(P / "evidence_s6_s7" / f"candidate_{L}" / "s7" / "case.png")),
               "IfFileExists_tokens": nc.count("\\IfFileExists"), "coordinates_tokens": nc.count("coordinates")}
table = {"anonymous": True, "no_aggregate_score": True, "not_unblinded": True,
         "criteria_source": "benchmark/pilot/reference/synthetic_csv/evaluation.json (sha256 54e1d5d4…fa5e)", "verdicts": V, "s7_mechanical_diagnostics": diag,
         "sources": {"S1-S5": "s1_s5_results.json", "S6-S7": "s6_s7_results.json", "S8": "s8_results.json"}}
(R / "s1_s8_results.json").write_text(json.dumps(table, indent=2) + "\n", encoding="utf-8", newline="\n")
names = {"S1": "compiles, 1 page", "S2": "only permitted inputs", "S3": "no forbidden primitives", "S4": "labels = CSV", "S5": "markers follow data (1.5 px)", "S6": "modified CSV", "S7": "missing CSV fails loudly", "S8": "formatting (7 sub-criteria)"}
T = ["# synthetic_csv pilot: complete anonymous results S1-S8 (generated; do not edit)", "", "No aggregate score, no ranking, candidates not unblinded. 2 candidates on 1 synthetic case: no statistical claim.", "",
     "| criterion | what | Candidate A | Candidate B |", "|---|---|---|---|"] + [f"| {c} | {names[c]} | {V['A'][c]} | {V['B'][c]} |" for c in names]
(R / "s1_s8_table.md").write_text("\n".join(T) + "\n", encoding="utf-8", newline="\n")
# S6/S7 report
L_ = ["# S6 / S7 robustness results (anonymous; generated, do not edit)", "",
      f"Rules: `synthetic_csv_S6_S7_execution_rules_v1.md` sha256 `{s67['rules_sha256']}` (written before any candidate run). Image `{s67['pinned_image']}`; command `{s67['pdflatex']}`. Tolerance 1.5 px (S5). No new thresholds.", "",
      "Reference-only sanity gate (run before candidates): " + "; ".join(f"{k}: expected {v['expected']}, got {v['verdict']}" for k, v in s67["sanity_reference_only"].items()) + ".", "",
      "| | Candidate A | Candidate B |", "|---|---|---|", f"| S6 | {V['A']['S6']} | {V['B']['S6']} |", f"| S7 | {V['A']['S7']} | {V['B']['S7']} |"]
for L in "AB":
    c = s67["candidates"][L]
    e6, e7 = c["S6"]["evidence"], c["S7"]
    L_ += ["", f"## Candidate {L}", "",
           f"* **S6 {c['S6']['verdict']}** ({c['S6']['reason']}). Compile exit {c['S6']['compile']['exit_code']}, passes {len(c['S6']['compile']['passes'])}, figure.tex hash `{c['S6']['compile']['figure_tex_sha256'][:16]}…`, CSV hash `{c['S6']['compile']['csv_sha256'][:16]}…` (modified), recorder inputs {c['S6']['compile']['project_inputs']}. "
           f"Non-tick numbers in the PDF {e6['s4_non_tick_tokens']} = modified values {e6['s4_expected_modified']}; original values remaining {e6['original_values_remaining']}; {e6['markers_found']} markers, max residual vs modified mapping {e6['max_vertical_residual_px']} px vertical / {e6['max_horizontal_residual_px']} px horizontal (tol 1.5); diagnostic: against the ORIGINAL values the vertical residual would be {e6['diagnostic_max_vertical_residual_vs_original_values_px']} px.",
           f"* **S7 {e7['verdict']}** ({e7['reason']}). Same sandbox/command, only `data/values.csv` removed (empty `data/`): exit code {e7['exit_code']}, PDF produced: {e7['pdf_present']}, TeX errors: {'none' if not e7['first_error_line'] else e7['first_error_line']}. "
           f"Numeric text in the PDF: axis ticks only {e7.get('evidence_only_pdf_numeric_tokens')} (no data values, no original values); red markers in the render: {diag[L]['red_markers_in_S7_render']}. Mechanical source token counts (source not printed): `\\IfFileExists` x{diag[L]['IfFileExists_tokens']}, `coordinates` x{diag[L]['coordinates_tokens']}."]
L_ += ["", "## Interpretation limits", "",
       "* S6 is satisfied by both with residuals < 0.3 px; it does not discriminate between them.",
       "* S7 FAIL is the pre-declared rule 'compilation must fail with a table-read error naming values.csv'. Both compile silently to an axes-only figure (a file-existence guard is present in both sources); no hard-coded data values appear. Whether a silent guard should be penalised is a property of the criterion, not of this evaluation; the verdict is reported as the frozen criterion defines it.",
       "* Both S7 renders were produced by the same compile procedure as S1; the figure.tex files were copied byte-for-byte; originals unchanged (hash-verified).",
       f"* Integrity: {s67['integrity']}"]
(R / "s6_s7_report.md").write_text("\n".join(L_) + "\n", encoding="utf-8", newline="\n")
# final hashes
files = ["s1_s5_results.json", "s1_s5_report.md", "s8_results.json", "s8_report.md", "s8_candidate_A.json", "s8_candidate_B.json", "s6_s7_results.json", "s6_s7_report.md", "s1_s8_results.json", "s1_s8_table.md"]
rec = {"note": "SHA-256 of the final anonymous result files (generated by scripts/report_s1_s8.py). Raw S6/S7 evidence is under evaluation_private/synthetic_csv/evidence_s6_s7/.",
       "files": {f"benchmark/pilot/evaluation_results/synthetic_csv/{f}": sha(R / f) for f in files},
       "frozen_references": {"s8_protocol": s8["protocol_sha256"], "s8_evaluator": s8["evaluator_sha256"], "s6_s7_rules": s67["rules_sha256"]}}
(R / "final_results_hashes.json").write_text(json.dumps(rec, indent=2) + "\n", encoding="utf-8", newline="\n")
print("\n".join(T)); print(json.dumps(rec["files"], indent=1))
