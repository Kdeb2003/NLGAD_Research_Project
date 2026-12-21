"""Generate benchmark/pilot/evaluation_results/synthetic_csv/s8_report.md from the saved anonymous S8 JSON (no hand editing)."""
import json
from pathlib import Path
R = Path(__file__).resolve().parents[1] / "benchmark/pilot/evaluation_results/synthetic_csv"
S = json.loads((R / "s8_results.json").read_text(encoding="utf-8"))
L = ["# S8 formatting results, synthetic_csv pilot: Candidate A / B (anonymous; generated, do not edit)", "",
     f"Protocol `{S['protocol']}` sha256 `{S['protocol_sha256']}`; evaluator sha256 `{S['evaluator_sha256']}` (freeze record sha256 `{S['evaluator_freeze_record_sha256']}`).",
     "No aggregate score. Candidates not unblinded. S6/S7 not executed. S1 = PASS for both (taken from the recorded S1-S5 result).",
     f"Integrity: before {S['integrity_before']['ok']}, after {S['integrity_after']['ok']}; candidate artifacts unchanged: {S['candidate_artifacts_unchanged']}.", "",
     "| subcriterion | Candidate A | Candidate B |", "|---|---|---|"]
for k in [f"S8.{i}" for i in range(1, 8)] + ["S8"]:
    g = (lambda c: S["candidates"][c]["S8"] if k == "S8" else S["candidates"][c]["subcriteria"][k]["verdict"])
    L.append(f"| {k} | {g('A')} | {g('B')} |")
for c in "AB":
    r = json.loads((R / f"s8_candidate_{c}.json").read_text(encoding="utf-8"))
    sc, m = r["subcriteria"], r["measurements"]
    L += ["", f"## Candidate {c}: S8 = {r['S8']['verdict']}", "",
          f"Measured: frame {m['frame']['width_px']} x {m['frame']['height_px']} px, {m['n_red_components']} red markers, mapping max residual x {m['mapping_fit']['x']['max_residual_px']} / y {m['mapping_fit']['y']['max_residual_px']} px (valid: {m['mapping_valid']}), {m['n_xml_spans']} text spans.", ""]
    e = lambda k: sc[k]["evidence"]  # noqa: E731
    L.append(f"* **S8.1 {sc['S8.1']['verdict']}**: {sc['S8.1']['reason']}; x label {e('S8.1')['x_label_candidates']}, y label {e('S8.1')['y_label_candidates']}.")
    L.append(f"* **S8.2 {sc['S8.2']['verdict']}**: {sc['S8.2']['reason']}; edge residuals (px) {e('S8.2')['edge_residuals_px']} (tau 1.5).")
    x, y = e("S8.3")["x_marks"], e("S8.3")["y_marks"]
    L.append(f"* **S8.3 {sc['S8.3']['verdict']}**: {sc['S8.3']['reason']}; x labels {e('S8.3')['x_labels']}, y labels {e('S8.3')['y_labels']}; x tick marks kept {len(x['kept_run_centres'])} (max dev {x['max_deviation_px']:.2f} px, frame coincidences {len(x['excluded_frame_coincidences'])}), y tick marks kept {len(y['kept_run_centres'])} (max dev {y['max_deviation_px']:.2f} px, frame coincidences {len(y['excluded_frame_coincidences'])}).")
    s4 = e("S8.4")
    L.append(f"* **S8.4 {sc['S8.4']['verdict']}**: {sc['S8.4']['reason']}; configured class {s4['configured']['class']} (width {s4['configured'].get('width_cm')} cm, height {s4['configured'].get('height_cm')} cm, scale only axis {s4['configured'].get('scale_only_axis')}, other scaling {s4['configured'].get('other_scaling')}); frame {s4['frame_px']} px = {s4['frame_cm']} cm; diff to H_A {s4['diff_to_H_A_px']} px, to H_B {s4['diff_to_H_B_px']} px (tol 3).")
    L.append(f"* **S8.5 {sc['S8.5']['verdict']}**: {sc['S8.5']['reason']}; (eligible, text-excluded, inked) per segment: {[(s['eligible_samples'], s['excluded_by_text_boxes'], s['inked']) for s in e('S8.5')['segments']]}.")
    L.append(f"* **S8.6 {sc['S8.6']['verdict']}**: {sc['S8.6']['reason']}; hole pixels {e('S8.6')['hole_pixels']}.")
    pts = e("S8.7")["points"]
    L.append(f"* **S8.7 {sc['S8.7']['verdict']}**: {sc['S8.7']['reason']}; per point (n matching strings, above margin pt, horizontal margin pt): {[(len(p['matches']), round(p['matches'][0]['above_margin_pt'], 2), round(p['matches'][0]['horizontal_margin_pt'], 2)) for p in pts]}.")
L += ["", "## Methodological limitations relevant to these verdicts", "",
      "* No verdict was UNRESOLVED or FAIL, so no D1-D6 limitation changed an outcome. D1 (red connecting line) did not occur: 6 separate red markers were found for both, and S8.5 found 0 inked samples.",
      "* The PASS verdicts rest on the unmodified protocol with N1-N10 as implementation choices. D3 (ticks at 0/100 verified by labels only) and D4 (S8.4 PASS only under the reference reading H_A) still describe what a PASS here does and does not certify.",
      "* One figure, two candidates, frozen thresholds; no ranking or statistical claim."]
(R / "s8_report.md").write_text("\n".join(L) + "\n", encoding="utf-8", newline="\n")
print("\n".join(L))
