"""Dry-run of a proposed allowlist for a PRIVATE team repository. Read-only: it never runs `git add`, commit or push.

Rules: a file is proposed iff it matches an INCLUDE pattern and no EXCLUDE pattern (excludes always win). Patterns use '/'
paths; a trailing '/' means a directory prefix; otherwise fnmatch ('*' also crosses '/'). Files ignored by .gitignore are
reported separately. Every proposed text file is scanned for credential-like strings and for blinding-sensitive words.
Output: results/git_proposal/{allowlist_stage1.txt?, dryrun_report.md, proposed_files_stage1.txt, held_back.csv}
"""
import csv, fnmatch, hashlib, os, re, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
STAGE = int(sys.argv[1]) if len(sys.argv) > 1 else 1
assert STAGE in (1, 2)
OUT = "results/git_proposal/" + ("" if STAGE == 1 else "stage2/")
os.makedirs(OUT, exist_ok=True)

# ---- STAGE 1: safe to put in a private repository the independent reviewer can read BEFORE returning the sheet
INC = [
    ".gitignore", ".gitattributes", "NOTICE", "README.md", "CLAUDE.md", "pyproject.toml", "src/", "tests/", "data/README.md",
    "scripts/", "docs/",
    "results/upstream_audit.md", "results/upstream_audit.json", "results/inventory/", "results/stage0/candidates.csv",
    "results/stage0/selection_log.json", "results/stage1/", "results/stage1b/", "results/detector_ideas/", "results/deinline/",
    "results/phase6d/", "results/pilot/", "results/real_world/*/run.json", "results/real_world/virasoro_geometry_comparison.json",
    "results/case_studies/*.md", "results/case_studies/*.json", "results/case_studies/clima_ablation/comparison.*",
    "results/case_studies/clima_ablation/clima_manifest.json", "results/case_studies/clima_baseline/run.json",
    "results/case_studies/structured_data_synthetic/",
    "results/report_materials/fig1_*", "results/report_materials/fig2_*", "results/report_materials/table2_*",
    "results/report_materials/table3_*", "results/report_materials/table4_*", "results/report_materials/table5_*",
    "results/report_materials/licensing_flags.*",
    "benchmark/pilot/README.md", "benchmark/pilot/LIMITATIONS.md", "benchmark/pilot/benchmark_manifest.json", "benchmark/pilot/protocols/",
    "benchmark/pilot/cases/*/case.json", "benchmark/pilot/cases/*/prompt.md", "benchmark/pilot/cases/*/inputs_manifest.json",
    "benchmark/pilot/cases/synthetic_csv/", "benchmark/pilot/reference/synthetic_csv/",
    "benchmark/pilot/evaluator_validation/", "benchmark/pilot/evaluation_results/synthetic_csv/",
    "benchmark/real_world/maneage_v1/README.md", "benchmark/real_world/maneage_v1/PROMPT_V2_CHANGE_NOTE.md",
    "benchmark/real_world/maneage_v1/package_manifest*.json", "benchmark/real_world/maneage_v1/protocol/",
    "benchmark/real_world/maneage_v1/model_tasks/",
]
# ---- EXCLUDES (win over includes); reason is reported
EXC = [
    ("*/evaluation_private/*", "private evaluation material (mappings, seeds, raw copies, logs)"),
    ("*/raw_responses/*", "model-labelled raw responses"),
    ("*/evaluator_only/*", "held-out evaluator-only data"),
    ("benchmark/real_world/maneage_v1/evaluation/*", "Maneage evaluation package incl. judgments-adjacent evidence (stage 2)"),
    ("benchmark/real_world/maneage_v1/evaluation_results/*", "preliminary Maneage judgments (stage 2, after the independent review)"),
    ("benchmark/real_world/maneage_v1/evaluation_visual_review/*", "reviewer-only package (transfer separately; stage 2)"),
    ("benchmark/real_world/maneage_v1/generation_package/*", "v1 prompt (never sent) with a data excerpt of CC BY-SA data; low value"),
    ("benchmark/real_world/maneage_v1/model_tasks/*", "prompt package includes or describes licensed material; redistribution review unresolved"),
    ("results/reviewer_handoff/*", "reviewer-only ZIP, transferred by a separate channel"),
    ("docs/RESEARCH_HANDOFF_DEC19.md", "contains preliminary Maneage review content (stage 2)"),
    ("docs/RESEARCH_HANDOFF_PHASE_6.md", "contains identity-bearing candidate/provider metadata"),
    ("docs/research_log.md", "append-only log with preliminary Maneage review content (stage 2)"),
    ("benchmark/pilot/evaluation_results/synthetic_csv/synthetic_pilot_findings.md", "contains identity-bearing candidate/provider metadata"),
    ("benchmark/pilot/evaluation_results/synthetic_csv/unblinded_*", "contains unblinded identity-bearing metadata"),
    ("docs/report_prep/draft_sections_v0.md", "contains preliminary Maneage verdicts (stage 2)"),
    ("docs/report_prep/pre_draft_verification_and_outline.md", "contains preliminary Maneage verdicts (stage 2)"),
    ("docs/report_prep/git_stage1_vs_stage2.md", "describes preliminary Maneage verdict evidence (stage 2)"),
    ("scripts/prepare_maneage_evaluation_6h.py", "embeds preliminary Maneage judgments (stage 2)"),
    ("scripts/record_maneage_results_6h.py", "embeds preliminary Maneage judgments (stage 2)"),
    ("scripts/build_report_materials.py", "embeds preliminary Maneage judgments (stage 2)"),
    ("scripts/build_reviewer_package.py", "reviewer-package builder (stage 2)"),
    ("scripts/prepare_prompt_v2_6g.py", "embeds the v2 Maneage prompt whose redistribution review is unresolved"),
    ("benchmark/pilot/evaluation_results/synthetic_csv/extracted_text/*", "text extracted from model outputs (terms U5/U7 open)"),
    ("benchmark/pilot/cases/*/inputs/*", "third-party inputs (AutomaTikZ icons/style, Maneage data)"),
    ("benchmark/pilot/cases/clima/harness/*", "third-party style dependency; licence review pending"),
    ("benchmark/pilot/cases/maneage/harness/*", "harness lines derive from a GPL-3.0-or-later preamble; licence review pending"),
    ("benchmark/pilot/runs/*", "model outputs, provider terms U1-U7 undecided"),
    ("results/real_world/virasoro*", "authors' preamble, arXiv non-exclusive licence: DO NOT PUBLISH (run.json/JSON too, keep local)"),
    ("data/*", "raw archives and working data (only data/README.md is allowed)"),
    ("external/*", "pinned upstream clone"),
    ("*.zip", "archives of earlier review bundles"),
    ("*.pdf", "renders may embed third-party assets"), ("*.png", "renders may embed third-party assets"),
    ("*/__pycache__/*", "bytecode"), (".pytest_cache/*", "cache"), (".claude/*", "local agent settings"),
    (".env*", "credentials"), ("*.pem", "credentials"), ("*.key", "credentials"),
]
# synthetic-only figure outputs that ARE allowed (own data); re-included after the png/pdf exclusion
REINC = ["results/report_materials/fig1_*", "results/report_materials/fig2_*", "results/case_studies/structured_data_synthetic/*",
         "benchmark/pilot/evaluator_validation/*", "benchmark/pilot/reference/synthetic_csv/*", "benchmark/pilot/cases/synthetic_csv/*", "tests/fixtures/synthetic/*"]

if STAGE == 2:
    # released only AFTER the independent review has been returned (and its sheet saved under independent_review/)
    INC += ["docs/", "scripts/", "results/report_materials/",
            "benchmark/real_world/maneage_v1/evaluation_results/",
            "benchmark/real_world/maneage_v1/evaluation/*.json", "benchmark/real_world/maneage_v1/evaluation/README.md",
            "benchmark/real_world/maneage_v1/evaluation_visual_review/*.json", "benchmark/real_world/maneage_v1/evaluation_visual_review/*.md",
            "benchmark/real_world/maneage_v1/evaluation_visual_review/candidate_A/*.txt"]
    RELEASED = {"docs/RESEARCH_HANDOFF_DEC19.md", "docs/research_log.md", "scripts/prepare_maneage_evaluation_6h.py",
                "scripts/record_maneage_results_6h.py", "scripts/build_report_materials.py", "scripts/build_reviewer_package.py"}
    EXC = [e for e in EXC if e[0] not in RELEASED and not e[0].startswith(
        ("benchmark/real_world/maneage_v1/evaluation_results/", "results/reviewer_handoff"))]
    EXC += [("benchmark/real_world/maneage_v1/independent_review/*", "Sidhartha's original review sheet: local only until BOTH researchers approve its inclusion"),
            ("results/reviewer_handoff/*", "reviewer ZIP contains Candidate B model-output renders (terms U5/U7 open)")]
    EXC = [e for e in EXC if e[0] not in ("benchmark/real_world/maneage_v1/evaluation/*", "benchmark/real_world/maneage_v1/evaluation_visual_review/*")]
    EXC += [("benchmark/real_world/maneage_v1/evaluation/*.txt", "model-output text (terms U5/U7 open)"),
            ("benchmark/real_world/maneage_v1/evaluation/*.pdf", "model-output render (terms U5/U7 open)"),
            ("benchmark/real_world/maneage_v1/evaluation_visual_review/candidate_B/*", "model-output renders (terms U5/U7 open)")]

def m(path, pat):
    return path.startswith(pat) if pat.endswith("/") else fnmatch.fnmatch(path, pat)

files = []
for dp, dn, fn in os.walk("."):
    dn[:] = [d for d in dn if d not in (".git",)]
    for f in fn:
        files.append(os.path.join(dp, f)[2:].replace("\\", "/"))
ign = set(subprocess.run(["git", "ls-files", "--others", "-i", "--exclude-standard"], capture_output=True, text=True).stdout.split("\n"))

prop, held = [], []
for p in sorted(files):
    if p in ign:
        held.append((p, "git-ignored by .gitignore")); continue
    inc = any(m(p, x) for x in INC)
    if not inc:
        held.append((p, "not on the include list")); continue
    why = next((r for pat, r in EXC if m(p, pat)), None)
    HARD = ("evaluation_private", "raw_responses", "evaluator_only", "virasoro", "/runs/")
    if why and any(m(p, x) for x in REINC) and not any(h in p for h in HARD) and not p.startswith(("data/", "external/")):
        why = None
    if why:
        held.append((p, why))
    else:
        prop.append(p)

SECRET = re.compile(r"(api[_-]?key|secret|token|passwd|password)\s*[:=]\s*['\"][A-Za-z0-9_\-]{12,}|sk-[A-Za-z0-9]{20,}|gh[pousr]_[A-Za-z0-9]{20,}|-----BEGIN [A-Z ]*PRIVATE KEY", re.I)
SENS = re.compile(
    r"ChatGPT-assisted|researcher-confirmed observation|Candidate A.{0,120}(fails? to compile|capture-formatting)|"
    r"Candidate B.{0,120}compiles?|Maneage.{0,160}(preliminary labels|prior judgments|Candidate [AB])|"
    r"approximately match",
    re.I,
)
sec, sens, big = [], [], []
for p in prop:
    sz = os.path.getsize(p)
    if sz > 2_000_000: big.append((p, sz))
    try: t = open(p, encoding="utf-8").read()
    except Exception: continue
    if SECRET.search(t): sec.append(p)
    for line in t.splitlines():
        if not SENS.search(line):
            continue
        # These exact lines describe the already-unblinded synthetic pilot or a generic anonymous-package heading,
        # not a Maneage verdict. Do not exempt any other line in either file.
        if p == "docs/RESEARCH_HANDOFF_PHASE_6.md" and "Candidate A = chatgpt, Candidate B = claude" in line:
            continue
        if p == "scripts/run_condition_s_6h.py" and "Anonymous visual review package (Maneage, Candidate A / Candidate B)" in line:
            continue
        if p != "scripts/propose_git_allowlist.py":
            sens.append(p)
        break


MAPHASH = {"79d2bf34a50764b861a6f3fc165eafea7334dc71bbc6b1e8d289ff4789138d72", "982a310d867ceb3a96c6afc7710a26d53a3171be9b9f20861b2842592053091b"}
maphits = [p for p in prop if hashlib.sha256(open(p, "rb").read()).hexdigest() in MAPHASH]      # hash compare only
pathhits = [p for p in prop if re.search(r"evaluation_private|raw_responses|evaluator_only|mapping\.json|/runs/|virasoro|/inputs/(?!data/values)", p)]
LETTER = re.compile(r"Candidate\s+[AB]\b[^\n]{0,60}\b(chatgpt|claude|openai|anthropic|gpt)\b|\b(chatgpt|claude)\b[^\n]{0,60}Candidate\s+[AB]\b", re.I)
letterhits = []
for p in prop:
    try: t = open(p, encoding="utf-8").read()
    except Exception: continue
    for ln in t.split("\n"):
        if LETTER.search(ln) and not re.search(r"synthetic|S1-S8|S1\b|pilot|unblinded|Phase 5|5J", ln, re.I) and p != "scripts/propose_git_allowlist.py":
            letterhits.append((p, ln[:140]))
texthits = [p for p in prop if p.endswith((".tex", ".sty", ".cls")) and not p.startswith(("tests/fixtures/synthetic/", "benchmark/pilot/cases/synthetic_csv/", "benchmark/pilot/reference/synthetic_csv/", "benchmark/pilot/evaluator_validation/", "results/case_studies/structured_data_synthetic/"))]

open(OUT + "proposed_files_stage%d.txt" % STAGE, "w").write("\n".join(prop) + "\n")
with open(OUT + "held_back.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["path", "reason"]); w.writerows(held)
import collections
reasons = collections.Counter(r for _, r in held)
tot = sum(os.path.getsize(p) for p in prop)
rep = ["# Dry-run of the proposed team-repository allowlist (stage %d)" % STAGE, "",
       "Generated by `python -B scripts/propose_git_allowlist.py`; nothing was staged, committed or pushed. Excludes win over includes.", "",
       "* files on disk (outside `.git`): %d; proposed now: **%d** (%.2f MB); held back: %d" % (len(files), len(prop), tot / 1e6, len(held)),
       "* credential-pattern matches in proposed text files: **%d** %s" % (len(sec), sec),
       "* proposed files containing blinding-sensitive Maneage review phrases: **%d** %s" % (len(sens), sens),
       "* proposed files over 2 MB: %s" % (big or "none"),
       "* proposed files whose sha256 equals a recorded private-mapping hash: **%d** %s" % (len(maphits), maphits),
       "* proposed paths in private/raw/model-output/third-party-input locations: **%d** %s" % (len(pathhits), pathhits),
       "* lines tying a Maneage-style candidate letter to a provider (outside the already-unblinded synthetic pilot): **%d** %s" % (len(letterhits), letterhits[:5]),
       "* third-party-looking TeX sources outside synthetic/own directories: **%d** %s" % (len(texthits), texthits), "",
       "## Held back, by reason (file counts)", ""] + ["* %d: %s" % (n, r) for r, n in reasons.most_common()] + [
       "", "Full lists: `proposed_files_stage%d.txt`, `held_back.csv` (same folder)." % STAGE]
open(OUT + "dryrun_report.md", "w").write("\n".join(rep) + "\n")
print("\n".join(rep))
