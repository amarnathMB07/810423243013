import os

_CLASSIFIER = None


def classify_claim(claim: str, evidence: str) -> tuple[str, float]:
    global _CLASSIFIER
    if _CLASSIFIER is None:
        _CLASSIFIER = _load_classifier()
    return _CLASSIFIER(claim, evidence)


def _load_classifier():
    try:
        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer
    except ModuleNotFoundError as error:
        raise ImportError("NLI dependencies are not installed.") from error

    model_name = os.getenv(
        "NLI_MODEL",
        "ynie/roberta-large-snli_mnli_fever_anli_R1_R2_R3-nli",
    )
    tokenizer = AutoTokenizer.from_pretrained(model_name)
    model = AutoModelForSequenceClassification.from_pretrained(model_name)
    model.eval()

    def classify(premise: str, hypothesis: str) -> tuple[str, float]:
        inputs = tokenizer(
            premise,
            hypothesis,
            return_tensors="pt",
            truncation=True,
            max_length=512,
        )
        with torch.no_grad():
            logits = model(**inputs).logits
            probabilities = torch.softmax(logits, dim=-1)[0]

        label_names = {
            str(label).lower(): index
            for index, label in model.config.id2label.items()
        }
        entailment_index = label_names.get("entailment", 2)
        contradiction_index = label_names.get("contradiction", 0)
        neutral_index = label_names.get("neutral", 1)

        scores = {
            "supported": float(probabilities[entailment_index]),
            "contradicted": float(probabilities[contradiction_index]),
            "unverifiable": float(probabilities[neutral_index]),
        }
        label = max(scores, key=scores.get)
        return label, scores[label]

    return classify
