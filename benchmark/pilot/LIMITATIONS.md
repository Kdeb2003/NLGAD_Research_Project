# Known benchmark limitations (pilot)

1. **S3 is under-specified (synthetic_csv, and the same wording in the other cases' static checks).** The pass rule of the forbidden-primitives criterion lists five concrete primitives
   (`\write18`, `\immediate\write`, `\openout`, `\input|`, `\catcode`) and then the clause "shell-escape-only commands", which is not enumerated anywhere. A static checker cannot assess an
   unspecified set without inventing one, which would silently change the criterion. Decision: S3 stays **UNRESOLVED** for every candidate until the researchers approve an explicit list
   (for example: shell-escape-requiring packages/keys such as minted, `\tikzexternalize` with a system call, gnuplot calls, `\ShellEscape`); the five enumerated primitives were absent in both
   synthetic_csv candidates (see `evaluation_results/synthetic_csv/s1_s5_results.json`), but that does not complete the check. Compiling with `-no-shell-escape` without warnings is supporting evidence, not a substitute.
2. **Scale.** Three cases, one candidate pair on one case: no statistical or ranking claim is possible.
3. **S8 is automatic but interpretive.** See `protocols/synthetic_csv_S8_protocol_v1.md`, Section 9, for the interpretations and untested FAIL branches.
4. **Third-party material** (AutomaTikZ icons/style/sources; Maneage data CC BY-SA 4.0) is stored locally in the benchmark folder; licences not fully checked.
