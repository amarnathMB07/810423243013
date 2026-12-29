from project_reviewer.language import _chunks, _deduplicate


def test_chunks_preserve_offsets():
    text = ("Sentence one. " * 400) + "Sentence two."
    chunks = list(_chunks(text, max_chars=2500))

    assert chunks
    assert chunks[0][1] == 0
    assert chunks[-1][1] >= 0
    assert "".join(chunk for chunk, _ in chunks) == text


def test_deduplicate_removes_repeated_matches():
    matches = [
        {
            "offset": 10,
            "length": 2,
            "rule_id": "RULE",
            "message": "Message",
        },
        {
            "offset": 10,
            "length": 2,
            "rule_id": "RULE",
            "message": "Message",
        },
    ]

    assert len(_deduplicate(matches)) == 1
