"""Shared paths, issue themes and the keyword baseline."""
import json
import re
from pathlib import Path

import numpy as np

DATA = Path(__file__).parent / "data"
# "anticheat" was added after labeling showed anti-cheat / mod-ban complaints dominated Helldivers 2 reviews.
THEMES = ["crash", "performance", "controls", "balance", "anticheat"]

# Keyword baseline: works with zero labels, and is what the trained model must beat.
KEYWORDS = {
    "crash": r"crash|ctd|freez|black screen|bsod|won'?t (launch|start|load)|can'?t (launch|start)|not launching",
    "performance": r"fps|frame ?rate|stutter|\blag(s|gy|ging)?\b|optimi[sz]|performance|frame ?drop|low end|runs? (bad|poor|terrible)",
    "controls": r"control|keybind|rebind|mouse|controller|aim assist|sensitivity|input|keyboard|gamepad",
    "balance": r"nerf|buff|balanc|overpowered|underpowered|\bop\b|meta|too (easy|hard)|difficult",
    "anticheat": r"anti-? ?cheat|\beac\b|kernel|\bmods?\b|modd(ing|ers?)\b",
}
_KW = {t: re.compile(p, re.I) for t, p in KEYWORDS.items()}


def keyword_tags(text):
    return [int(bool(_KW[t].search(text))) for t in THEMES]


def keyword_matrix(texts):
    """Keyword hits as model features (module-level so the saved model can be loaded)."""
    return np.array([keyword_tags(t) for t in texts])


def reviews_path(appid):
    return DATA / f"{appid}_reviews.jsonl"


def patches_path(appid):
    return DATA / f"{appid}_patches.csv"


def labels_path(appid):
    return DATA / f"{appid}_labels.csv"


def model_path(appid):
    return DATA / f"{appid}_model.joblib"


def load_reviews(appid):
    with open(reviews_path(appid)) as f:
        return [json.loads(line) for line in f]
