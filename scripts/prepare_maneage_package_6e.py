"""Phase 6E Part 2: build the Maneage generation package and manifest in the NEW directory benchmark/real_world/maneage_v1/.

    python scripts/prepare_maneage_package_6e.py

Reads (never writes) the frozen pilot files under benchmark/pilot/. Writes:
  generation_package/model_prompt.txt   = prompt.md (verbatim) + the harness (verbatim) + a 3-row format excerpt (header comments withheld)
                                          + two added sentences (stated in the manifest)
  evaluator_only/modified_tools_per_year_semisynthetic.txt  (supplementary condition S; labelled semi-synthetic)
  package_manifest.json                  hashes, labels, licences, fidelity notes, deviations from the pilot
No model is run; nothing is uploaded."""
import hashlib, json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
PILOT = ROOT / "benchmark" / "pilot"
OUT = ROOT / "benchmark" / "real_world" / "maneage_v1"
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()

prompt = (PILOT / "cases/maneage/prompt.md").read_text(encoding="utf-8")
harness = (PILOT / "cases/maneage/harness/case.tex").read_text(encoding="utf-8")
data_path = PILOT / "cases/maneage/inputs/tex/build/to-publish/tools-per-year.txt"
lines = data_path.read_text(encoding="utf-8").splitlines()
rows = [l for l in lines if l.strip() and not l.startswith("#")]
assert len(rows) == 31
excerpt = "\n".join(rows[:3])
added = ("Use the data file at compile time; do not copy its numbers into figure.tex. Do not browse or retrieve external solutions.")
text = (prompt.rstrip() + "\n\n---\n\n## Fixed compilation harness (harness/case.tex, used unchanged)\n```latex\n" + harness.rstrip() + "\n```\n\n"
        "## Format of the data file (only the first three data rows are shown; the file also begins with comment lines starting with '#')\n"
        f"Path: tex/build/to-publish/tools-per-year.txt (31 data rows in total)\n```\n{excerpt}\n```\n\n" + added + "\n")
(OUT / "generation_package").mkdir(parents=True, exist_ok=True)
(OUT / "generation_package/model_prompt.txt").write_text(text, encoding="utf-8", newline="\n")

# supplementary condition S (semi-synthetic): WITH_TOOLS' = 100 - WITH_TOOLS, same formatting, comment header kept and a note added
mod = []
for l in lines:
    if not l.strip() or l.startswith("#"):
        mod.append(l); continue
    y, w, n = l.split()
    mod.append(f"{y:<6} {100.0 - float(w):<9.3f} {n}")
mod.insert(0, "# SEMI-SYNTHETIC derived file (Phase 6E): WITH_TOOLS replaced by 100 - WITH_TOOLS; not the original data. Derived from CC BY-SA 4.0 data; see original header below.")
(OUT / "evaluator_only").mkdir(parents=True, exist_ok=True)
(OUT / "evaluator_only/modified_tools_per_year_semisynthetic.txt").write_text("\n".join(mod) + "\n", encoding="utf-8", newline="\n")

proto = OUT / "protocol/maneage_qualitative_protocol_v1.md"
man = {
    "package": "maneage_v1", "phase": "6E", "inference_run": False, "uploaded_anywhere": False,
    "case": {"paper": "arXiv:2006.03018v3 (Maneage)", "source_file": "tex/src/figure-tools-per-year.tex lines 31-65 (verbatim, inside a tikzpicture); this figure is the paper's fig:datalineage (left plot)",
             "provenance_class": "natural_external (real publication, real data file)"},
    "hashes_sha256": {"protocol_v1": sha(proto), "generation_package/model_prompt.txt": sha(OUT / "generation_package/model_prompt.txt"),
                      "pilot prompt.md (frozen, verbatim in the package)": sha(PILOT / "cases/maneage/prompt.md"),
                      "pilot harness/case.tex (frozen, verbatim)": sha(PILOT / "cases/maneage/harness/case.tex"),
                      "permitted input tools-per-year.txt": sha(data_path),
                      "evaluator_only reference figure.tex (not shown to models)": sha(PILOT / "reference/maneage/figure.tex"),
                      "evaluator_only reference.png": sha(PILOT / "reference/maneage/reference.png"),
                      "evaluator_only modified data (semi-synthetic, condition S)": sha(OUT / "evaluator_only/modified_tools_per_year_semisynthetic.txt")},
    "deviations_from_pilot_text": ["the package adds a 3-row format excerpt of the data file and two sentences (stated in the file); the comment header of the data file (it names the paper, the repository, DOIs and the arXiv id) is NOT shown, to avoid pointing to the source",
                                   "the pilot files under benchmark/pilot/ are unchanged (hash-verified in the research log)"],
    "generation_visible": ["generation_package/model_prompt.txt only (prompt + harness + format excerpt + two sentences)"],
    "evaluator_only": ["benchmark/pilot/reference/maneage/*", "evaluator_only/*", "protocol/*"],
    "labels": {"natural_external": ["the data file and the figure (this case)"], "semi_synthetic": ["evaluator_only/modified_tools_per_year_semisynthetic.txt (condition S only)"], "synthetic": []},
    "reference_fidelity": {"statement": "reference.png is the left plot compiled from the author's own source lines in the pinned sandbox; a visual comparison (Phase 6E) with the left part of the paper's own full-figure render (results/case_studies/maneage_real/reference_eps.png) shows the same data line, bars, axes, ticks and labels; no pixel-level comparison was made and the crop was not compared numerically",
                           "status": "visually consistent, not numerically verified"},
    "permissions": {"paper": "CC BY-SA 4.0 (arXiv abstract page of v3, 2026-12-18)", "data_file": "CC BY-SA 4.0 (stated in the file header; copyright holder named there)",
                    "code": "GPL (archive COPYING, not part of the package)",
                    "obligations": "attribution; share-alike for adapted material (condition S file and any redistribution of the data)",
                    "unknown": ["whether sending the data file to a model provider counts as sharing under the terms of use of a given provider (provider terms not reviewed)"]},
}
(OUT / "package_manifest.json").write_text(json.dumps(man, indent=1) + "\n", encoding="utf-8")
print(json.dumps(man["hashes_sha256"], indent=1))
