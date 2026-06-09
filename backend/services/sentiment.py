from transformers import pipeline
from typing import Tuple

_finbert = None

def _get_finbert():
    global _finbert
    if _finbert is None:
        _finbert = pipeline(
            "sentiment-analysis",
            model="ProsusAI/finbert",
            truncation=True,
            max_length=512,
        )
    return _finbert

def score_text(text: str) -> Tuple[float, str]:
    """
    Returns (score, label).
    FinBERT outputs: {'label': 'positive'|'negative'|'neutral', 'score': float (0-1 confidence)}
    Mapping:
      positive -> label=BULLISH,  score=+confidence
      negative -> label=BEARISH,  score=-confidence
      neutral  -> label=NEUTRAL,  score=0.0
    """
    # truncate just in case, though pipeline handles it with truncation=True
    result = _get_finbert()(text[:512])[0]
    label_map = {"positive": ("BULLISH", 1), "negative": ("BEARISH", -1), "neutral": ("NEUTRAL", 0)}
    label, direction = label_map[result["label"]]
    score = round(result["score"] * direction, 4)
    return score, label
