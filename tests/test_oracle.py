import json
from pathlib import Path

from egraph.score import oracle_extraction, oracle_links, score_extraction, score_links
from egraph.synth import generate


def test_oracle_scores_perfect(tmp_path: Path):
    truth = generate(60, 7, tmp_path)
    ex = score_extraction(truth, oracle_extraction(truth))
    assert ex["micro"]["f1"] == 1.0
    lk = score_links(truth, oracle_links(truth))
    assert lk["direct_pairs"]["f1"] == 1.0
    assert lk["decoys_wrongly_linked"] == 0


def test_spans_match_text(tmp_path: Path):
    truth = generate(30, 3, tmp_path)
    for rep in truth["reports"]:
        text = (tmp_path / rep["file"]).read_text(encoding="utf-8")
        for e in rep["entities"]:
            assert text[e["start"]:e["end"]] == e["text"]


def test_deterministic(tmp_path: Path):
    a = generate(20, 1, tmp_path / "a")
    b = generate(20, 1, tmp_path / "b")
    assert json.dumps(a) == json.dumps(b)
