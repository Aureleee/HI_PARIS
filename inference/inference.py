# The present code is developed during a contest called « HI!CKATHON » organized at the request of HEC Paris and Institut Polytechnique de Paris, in the context of the Hi ! PARIS Center
# License: LGPL v3
"""Inference with the saved checkpoint (no training, no pretrained model).
Usage:  python inference/inference.py [path/to/train.csv] [nrows]
Output: predictions.csv  (id, valence_chunks_weighted_mean, arousal_chunks_weighted_mean)

Model: rule scores (lexicon + VADER negation + exclamation + arousal cues)
       blended 50/50 with a TF-IDF + ridge text model distilled from the rules (trained from scratch)."""
import sys
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import HashingVectorizer

path = sys.argv[1] if len(sys.argv) > 1 else "train.csv"
nrows = int(sys.argv[2]) if len(sys.argv) > 2 else 10000
t0 = time.time()

df = pd.read_csv(path, nrows=nrows)
ck = joblib.load(Path(__file__).resolve().parent / "checkpoint.joblib")
ref = ck["ref"]


def rule_scores(df, ref):
    z = lambda x, r: (x - r.mean()) / (r.std() + 1e-12)
    q = ref["exclamation_density"].quantile(0.99) + 1e-12

    def val(d):
        v = d["nrc_V_mean"] - 1.74 * d["ctx_negation_scope_hit_fraction"] * (d["ctx_negation_scope_valence_mean"] - 0.5)
        return 0.5 + (v - 0.5) * (1 + 0.3 * np.clip(d["exclamation_density"] / q, 0, 1))

    cues = {"nrc_A_mean": 1.0, "nrc_V_mean_abs_neutral": 0.5, "exclamation_density": 0.3,
            "repeated_punctuation_density": 0.15, "uppercase_word_fraction": 0.15, "ctx_high_arousal_fraction": 0.3}
    aro = lambda d: sum(w * z(d[c].astype(float), ref[c].astype(float)) for c, w in cues.items())
    v, rv, a, ra = val(df), val(ref), aro(df), aro(ref)
    V = (v - rv.mean()) / rv.std() * ref["nrc_V_mean"].std() + ref["nrc_V_mean"].mean()
    A = (a - ra.mean()) / ra.std() * ref["nrc_A_mean"].std() + ref["nrc_A_mean"].mean()
    return np.c_[V, A].clip(0, 1)


rules = rule_scores(df.fillna(0), ref)

X = HashingVectorizer(**ck["cfg"]).transform(df["clean_text"].fillna("").astype(str))
X.data = 1 + np.log(X.data)                  # sublinear tf
X = X.multiply(ck["idf"]).tocsr()            # idf
norm = np.sqrt(X.multiply(X).sum(1)).A1 + 1e-12
X = X.multiply(1 / norm[:, None]).tocsr()    # l2 norm (as TfidfTransformer)
text = X @ ck["coef"] + ck["icpt"]

text = (text - ck["text_mu"]) / ck["text_sd"] * ck["rule_sd"] + ck["rule_mu"]
blend = 0.5 * text + 0.5 * rules
pred = ((blend - ck["blend_mu"]) / ck["blend_sd"] * ck["rule_sd"] + ck["rule_mu"]).clip(0, 1)

out = pd.DataFrame({"id": df["id"], "valence_chunks_weighted_mean": pred[:, 0], "arousal_chunks_weighted_mean": pred[:, 1]})
out.to_csv("predictions.csv", index=False)
print(out.describe().round(3))
print(f"{len(out)} rows scored in {time.time() - t0:.1f}s -> predictions.csv")
