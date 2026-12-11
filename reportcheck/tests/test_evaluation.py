from project_reviewer.evaluation import classification_metrics


def test_classification_metrics_include_macro_f1():
    metrics = classification_metrics(
        ["supported", "contradicted", "unverifiable"],
        ["supported", "supported", "unverifiable"],
    )

    assert metrics["supported_precision"] == 1.0
    assert metrics["macro_f1"] >= 0


def test_classification_metrics_reject_different_lengths():
    try:
        classification_metrics(["supported"], [])
    except ValueError:
        return
    raise AssertionError("Expected ValueError")
