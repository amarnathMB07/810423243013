def classification_metrics(
    predicted: list[str],
    expected: list[str],
) -> dict[str, float]:
    if len(predicted) != len(expected):
        raise ValueError("Predicted and expected labels must have the same length.")
    labels = sorted(set(expected) | set(predicted))
    metrics: dict[str, float] = {}
    for label in labels:
        true_positive = sum(
            actual == label and predicted_label == label
            for actual, predicted_label in zip(expected, predicted)
        )
        false_positive = sum(
            actual != label and predicted_label == label
            for actual, predicted_label in zip(expected, predicted)
        )
        false_negative = sum(
            actual == label and predicted_label != label
            for actual, predicted_label in zip(expected, predicted)
        )
        precision = true_positive / (true_positive + false_positive) if true_positive + false_positive else 0.0
        recall = true_positive / (true_positive + false_negative) if true_positive + false_negative else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        metrics[f"{label}_precision"] = precision
        metrics[f"{label}_recall"] = recall
        metrics[f"{label}_f1"] = f1
    metrics["macro_f1"] = sum(
        metrics[f"{label}_f1"] for label in labels
    ) / max(1, len(labels))
    return metrics
