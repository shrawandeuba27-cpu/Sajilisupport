import re


def normalize_text(raw_text: str) -> str:
    """Very light cleanup: lowercase + collapse whitespace.

    Deliberately conservative: aggressive spelling normalization can erase real
    meaning (e.g. 'tirisake' vs 'tireko'). The same function is used when training
    (ml/train.py) and when serving, so the model sees the same kind of text in both.
    """
    return re.sub(r"\s+", " ", raw_text.strip().lower())
