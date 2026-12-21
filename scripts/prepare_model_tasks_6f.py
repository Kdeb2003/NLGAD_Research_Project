"""Phase 6F Part 2: prepare IDENTICAL task packets for independent ChatGPT and Claude conversations (nothing is run, nothing is uploaded).
    python scripts/prepare_model_tasks_6f.py   -> benchmark/real_world/maneage_v1/model_tasks/
Reads benchmark/real_world/maneage_v1/{generation_package,package_manifest.json} and the frozen pilot files; writes only new files."""
import hashlib, json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
PK = ROOT / "benchmark" / "real_world" / "maneage_v1"
OUT = PK / "model_tasks"
PILOT = ROOT / "benchmark" / "pilot" / "cases" / "maneage"
sha = lambda b: hashlib.sha256(b).hexdigest()
OUT.mkdir(exist_ok=True)

prompt_bytes = (PK / "generation_package" / "model_prompt.txt").read_bytes()
(OUT / "task_prompt.txt").write_bytes(prompt_bytes)          # byte-identical copy; THE text to paste, for both providers
man = json.loads((PK / "package_manifest.json").read_text(encoding="utf-8"))
assert sha(prompt_bytes) == man["hashes_sha256"]["generation_package/model_prompt.txt"]
txt = prompt_bytes.decode("utf-8")
parts = {"pilot prompt.md (verbatim)": sha((PILOT / "prompt.md").read_bytes()), "pilot harness/case.tex (verbatim)": sha((PILOT / "harness/case.tex").read_bytes()),
         "format excerpt (first 3 data rows)": sha("\n".join([l for l in (PILOT / "inputs/tex/build/to-publish/tools-per-year.txt").read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")][:3]).encode()),
         "the two added sentences": sha("Use the data file at compile time; do not copy its numbers into figure.tex. Do not browse or retrieve external solutions.".encode())}
vis = {"generation_visible_text": {"path": "benchmark/real_world/maneage_v1/model_tasks/task_prompt.txt", "sha256": sha(prompt_bytes), "bytes": len(prompt_bytes),
                                   "lines": txt.count("\n"), "encoding": "UTF-8", "line_endings": "LF only" if "\r" not in txt else "contains CR", "ends_with_newline": txt.endswith("\n"),
                                   "identical_for_all_providers": True, "composition_hashes": parts,
                                   "contains_the_two_added_sentences": "Use the data file at compile time; do not copy its numbers into figure.tex. Do not browse or retrieve external solutions." in txt,
                                   "withheld": "comment header of the data file (names the paper, repository, DOIs, arXiv id); the reference solution; the modified data file"},
       "not_visible_but_used_by_the_evaluators_at_compile_time": {
           "harness (identical to the harness text inside the prompt)": {"path": "benchmark/pilot/cases/maneage/harness/case.tex", "sha256": sha((PILOT / "harness/case.tex").read_bytes())},
           "permitted input data file, original with header": {"path": "benchmark/pilot/cases/maneage/inputs/tex/build/to-publish/tools-per-year.txt", "sha256": sha((PILOT / "inputs/tex/build/to-publish/tools-per-year.txt").read_bytes())}},
       "evaluator_only": ["benchmark/pilot/reference/maneage/*", "benchmark/real_world/maneage_v1/evaluator_only/*", "benchmark/real_world/maneage_v1/protocol/*"],
       "protocol": {"path": "benchmark/real_world/maneage_v1/protocol/maneage_qualitative_protocol_v1.md", "sha256": man["hashes_sha256"]["protocol_v1"]}}
(OUT / "generation_visible_files.json").write_text(json.dumps(vis, indent=1) + "\n", encoding="utf-8")

tmpl = {"_instructions": "One file per run, filled by the researcher who ran it. Do not edit raw responses. Leave a field as 'unknown' rather than guessing.",
        "run_id": "e.g. chatgpt-r1 / claude-r1", "provider": "OpenAI | Anthropic", "product_and_plan": "e.g. ChatGPT Plus web / Claude.ai Pro web / API (state which)",
        "region_and_account_type": "", "model_name_exactly_as_displayed": "", "model_identifier_if_available": "",
        "settings": {"reasoning_or_thinking_mode": "", "temperature_or_other_sampling_if_visible": "default/unknown", "other_toggles_visible": ""},
        "conditions_confirmed_off": {"memory": None, "custom_instructions": None, "projects_or_system_prompt": None, "web_search_or_browsing": None, "code_execution_or_tools": None, "file_uploads": None},
        "training_setting": {"temporary_chat_or_incognito_used": None, "training_opt_out_set": None, "how_set": ""},
        "new_conversation": None, "conversation_turns": 1, "prompt_file": "task_prompt.txt", "prompt_sha256_expected": sha(prompt_bytes),
        "prompt_pasted_exactly_from_file": None, "sent_utc": "", "response_received_utc": "", "raw_response_path": "runs/<provider>/<run_id>/raw_response.txt",
        "raw_response_sha256": "", "response_complete_or_truncated": "", "model_asked_questions_or_refused": "", "notes": "", "researcher_initials": ""}
(OUT / "run_record_template.json").write_text(json.dumps(tmpl, indent=1) + "\n", encoding="utf-8")
print(json.dumps({"prompt_sha256": sha(prompt_bytes), "bytes": len(prompt_bytes), "lines": txt.count("\n")}))
