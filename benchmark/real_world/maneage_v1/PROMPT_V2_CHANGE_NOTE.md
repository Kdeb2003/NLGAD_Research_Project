# Prompt v2: change note (read-only record)
Requested by the researchers after the preflight review. v1 files are preserved unchanged (hashes in `package_manifest_v2.json`, `preserved_v1`); v1 was never sent to any model.

| | v1 | v2 |
|---|---|---|
| file | `generation_package/model_prompt.txt` (copy `model_tasks/task_prompt.txt`) | `generation_package/model_prompt_v2.txt` (copy `model_tasks/task_prompt_v2.txt`) |
| sha256 | `3b28602b62b41d6b794e0b5df461289c0032848805e01355961d0ac125a5fd55` | `2f87551c3eb008c737c65af5fc31ed39b3be88810d8128c25c2e0b62c0c91662` |
| data rows in the provider-visible text | 3 (1986-1988) | none |
| harness | verbatim block (author-derived configuration lines) | prose description: class `IEEEtran[journal]`, packages `inconsolata`, `tikz`, `pgfplots`, `compat=newest`, `groupplots`, the six global settings, `\noindent\input{figure.tex}` |
| references to files the model cannot see | `inputs_manifest.json`, `case.json`, `harness/case.tex` | none; the one permitted file is named and stated to exist locally at compilation time |
| plot description, compile command, prohibitions, two added sentences | - | unchanged (the plot block is character-identical, hash `b005ce9605554a9bb665b47a70eede315f78a0c56315492eb27b89d0b8400199`) |
| protocol | `protocol/maneage_qualitative_protocol_v1.md` `adf938803894634a...` | `protocol/maneage_qualitative_protocol_v1_1.md` `5d72531e0499bebe...`: header-only change that names the v2 prompt; sections 0-8 byte-identical, **no criterion changed** |
**Reason:** reduce the licensed (CC BY-SA data) and author-derived (GPL preamble lines) material sent to providers, and remove references to files the models cannot see, without weakening the task.
**Unchanged:** the actual compilation harness, the original data file, the semi-synthetic file, the reference solution/render, every evaluation criterion.
**Attribution:** the original attribution and the licensed assets remain in the local evaluation package (`ATTRIBUTION_v2.md`, `benchmark/pilot/...`).
**Not decided:** whether prose-only information about a licensed file's format or about GPL-licensed configuration lines needs attribution; the researchers decide. U1-U7 of the preflight review are unchanged (U4 is reduced in scope because no data row is sent, not resolved).
