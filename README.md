# EvidenceGraph (research prototype)

Cross-case evidence correlation + timeline synthesis over a Neo4j knowledge graph,
with LLM explanations that must cite supplied source spans.

## Week 1 quickstart
    pip install -r requirements.txt
    python -m egraph.synth --n 200 --seed 42 --out data/synthetic
    python -m pytest -q

Outputs: `data/synthetic/reports/*.txt` and `data/synthetic/ground_truth.json`
(entity spans, events, direct links, indirect links, decoys).

## Contracts (everyone codes against these)
- `schemas/extraction_output.schema.json` - what every extractor emits per report
- `schemas/candidate_link.schema.json`   - what correlation emits
- `graph/schema.cypher`                  - Neo4j constraints + provenance rules

## Scoring
    python -m egraph.score extraction --pred preds_extraction.json
    python -m egraph.score links      --pred preds_links.json

## Ground-truth rules (state these in the paper)
- shared_phone: normalized phone appears in 2+ cases
- location_temporal: same incident location, within 3 days
- indirect: connected only via a third case
- decoys: same suspect name / different phones; same location > 60 days apart

Caveat: truth is rule-defined, so it tests the pipeline end to end (extraction noise
-> graph -> correlation). Complement it with a small hand-labelled set of realistic reports.

## Parsing notes
Dates like 05/03/2026 are DAY-first (India). Use dateparser with DATE_ORDER="DMY".
Phones appear as +91 xxxxx xxxxx, xxxxx-xxxxx, 0xxxxxxxxxx, etc. Normalize to +91XXXXXXXXXX.

## Week 1 checklist
- [ ] Generate 200 reports, read 10 by eye
- [ ] Hand-write 20 realistic reports + labels (data/handlabeled/)
- [ ] Run oracle test (done) and a naive regex baseline through egraph.score
- [ ] Neo4j up via docker compose, constraints applied
