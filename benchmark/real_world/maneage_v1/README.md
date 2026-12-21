# maneage_v1: preparation package for model generation (Phase 6E; NO model has been run, nothing uploaded)

Natural real-world structured-data case (Maneage, arXiv:2006.03018v3): a two-axis PGFPlots figure that must read `tex/build/to-publish/tools-per-year.txt`.

| path | audience | content |
|---|---|---|
| `generation_package/model_prompt.txt` | **generation-visible** | frozen pilot `prompt.md` verbatim + harness verbatim + 3-row format excerpt + two added sentences |
| `protocol/maneage_qualitative_protocol_v1.md` | evaluators | fixed qualitative protocol (no scores, no ranking); hash in `package_manifest.json` |
| `evaluator_only/modified_tools_per_year_semisynthetic.txt` | evaluators | held-out derived file for supplementary condition S (**semi-synthetic**, label kept separate) |
| `package_manifest.json` | all | hashes, provenance classes, licences, fidelity note, deviations from the pilot text |

Frozen pilot material stays under `benchmark/pilot/` (unchanged). Reference sources/renders stay evaluator-only there.
Licences: data and paper CC BY-SA 4.0 (attribution and share-alike apply, also to the condition S file); code GPL, not part of the package.
Do not publish this folder before the licence review of the researchers.
