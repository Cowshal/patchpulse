"""Train the issue-theme classifier on the labels from label.py and compare it with the keyword baseline.

Usage: python train.py APPID
Needs data/APPID_labels.csv from label.py. Writes data/APPID_model.joblib and data/APPID_metrics.json.
"""
import argparse
import json
import warnings

import joblib
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import precision_recall_fscore_support
from sklearn.model_selection import KFold, cross_val_predict
from sklearn.multiclass import OneVsRestClassifier
from sklearn.pipeline import make_pipeline, make_union
from sklearn.preprocessing import FunctionTransformer

from common import DATA, THEMES, keyword_matrix, labels_path, load_reviews, model_path

MIN_POSITIVES = 5  # below this a theme can't be learned or scored; the dashboard uses keywords for it


def make_model():
    # Hybrid: TF-IDF words plus keyword hits. With ~200 labels, plain TF-IDF lost to keywords alone;
    # adding keyword features lets the model keep their recall and learn when they mislead.
    return make_pipeline(
        make_union(TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True), FunctionTransformer(keyword_matrix)),
        OneVsRestClassifier(LogisticRegression(class_weight="balanced", max_iter=1000)),
    )


def scores(y_true, y_pred):
    p, r, f, n = precision_recall_fscore_support(y_true, y_pred, zero_division=0)
    return {t: {"precision": round(p[i], 2), "recall": round(r[i], 2), "f1": round(f[i], 2), "positives": int(n[i])}
            for i, t in enumerate(THEMES)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("appid", type=int)
    a = ap.parse_args()
    warnings.filterwarnings("ignore", message="Label not")  # themes with no positives in a fold

    text = {r["id"]: r["text"] for r in load_reviews(a.appid)}
    labels = pd.read_csv(labels_path(a.appid), dtype={"id": str})
    labels = labels[labels["id"].isin(text)]
    X = labels["id"].map(text).to_numpy()
    y = labels[THEMES].to_numpy()

    # 5-fold cross-validation: every labeled review is scored once by a model that never saw it.
    pred = cross_val_predict(make_model(), X, y, cv=KFold(5, shuffle=True, random_state=0))
    result = {"n_labeled": len(labels), "model": scores(y, pred), "keyword_baseline": scores(y, keyword_matrix(X))}

    print(f"5-fold cross-validation on {len(labels)} labeled negative reviews")
    print(f"{'theme':<12} {'model P/R/F1':>18} {'keywords P/R/F1':>18} {'positives':>10}")
    for t in THEMES:
        m, k = result["model"][t], result["keyword_baseline"][t]
        flag = "  (too few to score)" if m["positives"] < MIN_POSITIVES else ""
        print(f"{t:<12} {m['precision']:>6}/{m['recall']}/{m['f1']:<6} {k['precision']:>6}/{k['recall']}/{k['f1']:<6} {m['positives']:>8}{flag}")
    scored = [t for t in THEMES if result["model"][t]["positives"] >= MIN_POSITIVES]
    for name in ("model", "keyword_baseline"):
        result[f"{name}_macro_f1"] = round(sum(result[name][t]["f1"] for t in scored) / len(scored), 3)
    print(f"\nMacro F1 over {', '.join(scored)}: model {result['model_macro_f1']}, keywords {result['keyword_baseline_macro_f1']}")

    joblib.dump(make_model().fit(X, y), model_path(a.appid))  # final model uses every label
    (DATA / f"{a.appid}_metrics.json").write_text(json.dumps(result, indent=2))
    print(f"Saved model to {model_path(a.appid)}")


if __name__ == "__main__":
    main()
