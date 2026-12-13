import re

from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

from app.scoring.types import DEFAULT_CRISIS_KEYWORDS

_ANALYZER = SentimentIntensityAnalyzer()

CUSTOM_DISTRESS_LEXICON: dict[str, float] = {
    "overwhelmed": -2.2,
    "exhausted": -1.8,
    "hopeless": -2.8,
    "worthless": -2.8,
    "isolated": -1.9,
    "alone": -1.4,
    "sleepless": -1.6,
    "insomnia": -1.7,
    "failing": -1.8,
    "dropout": -2.0,
    "stressed": -1.6,
    "panic": -2.0,
    "crying": -1.8,
    "burnout": -2.1,
    "giving up": -2.5,
}


def detect_crisis_keywords(text: str | None, keywords: list[str] | None = None) -> list[str]:
    """Simple safety-net keyword check (NOT a clinical tool). Returns matched phrases."""
    if not text or not text.strip():
        return []
    normalized = re.sub(r"\s+", " ", text.lower()).strip()
    vocab = keywords if keywords is not None else DEFAULT_CRISIS_KEYWORDS
    matches: list[str] = []
    for kw in vocab:
        k = kw.lower().strip()
        if not k:
            continue
        pattern = r"\b" + re.escape(k) + r"\b"
        if re.search(pattern, normalized):
            matches.append(kw)
    return matches


def score_text_sentiment(text: str | None) -> float | None:
    """Compute bounded [-1, 1] sentiment score using VADER + campus distress lexicon."""
    if not text or not text.strip():
        return None
    vader_compound = float(_ANALYZER.polarity_scores(text)["compound"])
    lower = text.lower()
    lex_adjust = 0.0
    for phrase, weight in CUSTOM_DISTRESS_LEXICON.items():
        if phrase in lower:
            lex_adjust += weight * 0.12
    combined = max(-1.0, min(1.0, vader_compound + lex_adjust))
    return round(combined, 3)
