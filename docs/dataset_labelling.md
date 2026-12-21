# Dataset provenance classes (approved by the researchers in Phase 6F)

Every case, figure or asset in the benchmark carries exactly one class. Results, tables and any future scores are reported **per class and never pooled**.

| class | definition | examples now | required record |
|---|---|---|---|
| `natural_external` | figure and external assets exactly as the authors published them (source archive), possibly with a documented reconstruction wrapper | CLiMA, Maneage plot, `2306.14600v3` `article.tex:0/1/2`, `2309.00519v2` `semi.tex:0`, `virasoro.tex:10` | arXiv id and exact version, licence (version page), file paths and sha256, reconstruction steps, evidence level |
| `semi_synthetic_deinlined` | derived from a natural figure by a **recorded deterministic script** that moves content written inside the figure (inline data, text, definitions) into an external file plus a reference | none yet; **implementation deferred** pending researcher review and Christian's feedback | original figure id, script and its sha256, equality check (de-inlined figure must render identically to the original), licence inherited from the source (share-alike carries over) |
| `synthetic` | invented content | Phase 4A/5 `synthetic_csv` CSV case; the modified-data file of the Maneage condition S is **derived from natural data** and is labelled `semi_synthetic` in the manifest (a data-change variant, not a de-inlined figure) | generator and seed, hashes |

Rules: a derived data-change variant (condition S) is never merged with natural results; a figure is `natural_external` only if its external asset dependency exists in the authors' source; nothing here is a claim about quality or difficulty.
