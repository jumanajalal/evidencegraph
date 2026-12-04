"""Scoring for extraction and correlation against ground_truth.json.

Extraction predictions : {"CASE-0001": [{"type": "PHONE", "normalized": "+91..."}, ...], ...}
Link predictions       : [{"case_a": "CASE-0001", "case_b": "CASE-0007", "link_type": "shared_phone"}, ...]

DATE is compared at day level (first 10 chars of ISO). PERSON uses fuzzy match
(difflib ratio >= 0.85) so a misspelled-but-correct extraction still counts.
"""
from __future__ import annotations

import argparse
import json
from difflib import SequenceMatcher
from pathlib import Path

TYPES = ["PERSON", "PHONE", "LOCATION", "DATE"]
DIRECT = {"shared_phone", "location_temporal"}


def prf(tp: int, fp: int, fn: int) -> dict:
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return {"precision": round(p, 4), "recall": round(r, 4), "f1": round(f, 4), "tp": tp, "fp": fp, "fn": fn}


def _norm(etype: str, value: str) -> str:
    v = value.strip().lower()
    return v[:10] if etype == "DATE" else v


def _match(etype: str, gold: set, pred: set):
    if etype != "PERSON":
        tp = len(gold & pred)
        return tp, len(pred) - tp, len(gold) - tp
    unmatched, tp = set(gold), 0
    for p in pred:
        best = max(unmatched, key=lambda g: SequenceMatcher(None, g, p).ratio(), default=None)
        if best and SequenceMatcher(None, best, p).ratio() >= 0.85:
            unmatched.discard(best); tp += 1
    return tp, len(pred) - tp, len(unmatched)


def score_extraction(truth: dict, preds: dict) -> dict:
    agg = {t: [0, 0, 0] for t in TYPES}
    for rep in truth["reports"]:
        for t in TYPES:
            gold = {_norm(t, e["normalized"]) for e in rep["entities"] if e["type"] == t}
            pred = {_norm(t, e["normalized"]) for e in preds.get(rep["case_id"], []) if e["type"] == t}
            tp, fp, fn = _match(t, gold, pred)
            agg[t][0] += tp; agg[t][1] += fp; agg[t][2] += fn
    out = {t: prf(*v) for t, v in agg.items()}
    out["micro"] = prf(*[sum(v[i] for v in agg.values()) for i in range(3)])
    return out


def _pairs(links, key="type", keep=DIRECT):
    return {frozenset((l["case_a"], l["case_b"])) for l in links if l.get(key) in keep}


def score_links(truth: dict, preds: list) -> dict:
    gold = _pairs(truth["links"])
    pred = _pairs(preds, key="link_type")
    tp = len(gold & pred)
    res = {"direct_pairs": prf(tp, len(pred - gold), len(gold - pred))}
    decoy_pairs = {frozenset((d["case_a"], d["case_b"])) for d in truth["decoys"]}
    res["decoys_wrongly_linked"] = len(pred & decoy_pairs)
    res["decoys_total"] = len(decoy_pairs)
    gi = {frozenset((l["case_a"], l["case_b"])) for l in truth["indirect_links"]}
    pi = _pairs(preds, key="link_type", keep={"indirect"})
    res["indirect_pairs"] = prf(len(gi & pi), len(pi - gi), len(gi - pi))
    return res


def oracle_extraction(truth: dict) -> dict:
    return {r["case_id"]: [{"type": e["type"], "normalized": e["normalized"]} for e in r["entities"]]
            for r in truth["reports"]}


def oracle_links(truth: dict) -> list:
    return ([{**l, "link_type": l["type"]} for l in truth["links"]]
            + [{**l, "link_type": "indirect"} for l in truth["indirect_links"]])


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("extraction", "links"):
        s = sub.add_parser(name)
        s.add_argument("--truth", type=Path, default=Path("data/synthetic/ground_truth.json"))
        s.add_argument("--pred", type=Path, required=True)
    a = ap.parse_args()
    truth = json.loads(a.truth.read_text(encoding="utf-8"))
    preds = json.loads(a.pred.read_text(encoding="utf-8"))
    res = score_extraction(truth, preds) if a.cmd == "extraction" else score_links(truth, preds)
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
