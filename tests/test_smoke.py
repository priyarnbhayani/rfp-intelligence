from src.evaluation.evaluate_retrieval import precision_at_k


def test_precision_at_k():
    assert precision_at_k(["a", "b", "c"], ["a", "x"], 2) == 0.5
