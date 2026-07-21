# Design — Phase 4: Cross-Validation Selection view

_Date: 2026-07-21_

## Goal

A fourth HTML output that, unlike the full flow scheme, uses domain judgment to pick **two
orthogonal (mutually-validating) assays per validation domain** and to **recommend species for
each in-vivo arm**, as a flow chart, with an explanation for every choice and every exclusion.

Locked with the user:
- In-vivo species recommendations are backed by **real cross-species % identity** (fetched + aligned).
- Domains follow the user's list plus a Structure/binding-mode domain (SLC15A4–TASL is a PPI).
- Species set: human vs mouse / rat / dog / cynomolgus.

## Domains

**In vitro — pick 2 orthogonal methods each:**
1. Biophysics — e.g. one solution-phase + one solid-phase/kinetic (cross-check artifacts).
2. Biochemistry / functional activity — transporter context: transport (SSME) + competition binding.
3. Cellular / functional — intracellular target engagement (CETSA/NanoBRET) + pathway function (IFN reporter/ELISA).
4. Structure / binding-mode (MOA) — cryo-EM + one orthogonal (HDX-MS / mutagenesis).

Each domain records: the 2 `selected` (principle / why / cost / done), a `cross_validation`
statement (why the pair is orthogonal), and `excluded` items with reasons — this is where the
target-specific reasoning lives (e.g. "flat PPI interface → little thermal shift → TSA/nanoDSF
insensitive"; "membrane protein / oligomer → SPR solid-phase immobilization distorts → use
solution-phase MST").

**In vivo — recommend a species each:** PK, Efficacy, Toxicity. Basis = real % identity (human vs
mouse/rat/dog/cyno) + disease-model availability + cost.

## Architecture (house style)

- `fetch_orthologs.py` — from UniProt fetch SLC15A4 sequences for human + 4 species (by gene +
  organism_id, reviewed preferred), compute pairwise % identity to human with Biopython
  `PairwiseAligner` (global, BLOSUM62). Writes `species.json` = `{human_acc, identity:{mouse:..,rat:..,dog:..,cyno:..}, accessions, lengths}`.
- `build_validation.py` — aggregate a candidate pool per domain from `plan.json` + `assay_db`
  (method / category / wet_dry / difficulty / done); merge `species.json`. Deterministic. Writes
  `validation_candidates.json`.
- **Claude selection (core LLM step)** — read candidates + landscape (target biophysical nature) +
  identities → choose 2 per domain with rationale/exclusions, choose a species per in-vivo arm with
  rationale → write `validation.json`.
- `render_validation.py` + `assets/validation_template.html` — self-contained flow-chart HTML
  (target-first title; 4 in-vitro domain panels each with two side-by-side cards + cross-validation
  note + greyed exclusions; 3 in-vivo panels with an identity bar), no CDN.

## validation.json schema

```json
{"target":"SLC15A4","target_context":"...",
 "invitro_domains":[
   {"domain":"Biophysics","goal":"...",
    "selected":[{"method":"...","principle":"...","why":"...","cost":"low|medium|high","done":true},
                {"method":"...","principle":"...","why":"...","cost":"...","done":false}],
    "cross_validation":"why orthogonal",
    "excluded":[{"method":"...","reason":"..."}]}],
 "invivo_species":[
   {"purpose":"PK","recommended":"...","identity_pct":87.0,"why":"...","cost":"..."},
   {"purpose":"Efficacy","recommended":"...","identity_pct":0,"why":"disease model ...","cost":"..."},
   {"purpose":"Toxicity","recommended":"...","identity_pct":0,"why":"...","cost":"..."}],
 "species_identity":{"mouse":0,"rat":0,"dog":0,"cyno":0}}
```

## Tests & integration

- `test_build_validation.py`: domain→candidate aggregation, done flag, species merge shape.
- `fetch_orthologs` exercised as a live smoke (network); skip cleanly if offline.
- SKILL.md gains a **Phase 4** section; produce `validation.html` for SLC15A4.
- Full `pytest` stays green.

## Risks

- Ortholog resolution: a species may lack a reviewed entry — fall back to the best unreviewed hit
  and record which accession/identity was used (never silently 0).
- Identity metric is a single global pairwise number (documented); good enough for species triage.
