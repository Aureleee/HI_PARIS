# The present code is developed during a contest called « HI!CKATHON » organized at the request of HEC Paris and Institut Polytechnique de Paris, in the context of the Hi ! PARIS Center
"""Train the final model (rules + text model distilled from the rules) and save a checkpoint.
Usage: python inference/train_checkpoint.py [n_train]   -> inference/checkpoint.joblib"""
import sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tracks" / "t6_papers"))
import numpy as np, joblib
from sklearn.feature_extraction.text import HashingVectorizer, TfidfTransformer
from sklearn.linear_model import Ridge
from pseudo import rule_scores
from src.common import load

n_train = int(sys.argv[1]) if len(sys.argv) > 1 else 500_000
REF_COLS = ["nrc_V_mean", "nrc_A_mean", "nrc_V_mean_abs_neutral", "exclamation_density", "repeated_punctuation_density",
            "uppercase_word_fraction", "ctx_high_arousal_fraction", "ctx_negation_scope_hit_fraction", "ctx_negation_scope_valence_mean"]
t0 = time.time()
tr = load("x_train_final", columns=["clean_text"] + REF_COLS).sample(n_train, random_state=0)
ref = tr[REF_COLS].sample(100_000, random_state=1).reset_index(drop=True)
y = rule_scores(tr, ref=ref)
cfg = dict(n_features=2**20, ngram_range=(1, 2), lowercase=True, alternate_sign=False, norm=None, token_pattern=r"(?u)\b\w+\b|[!?]")
X = HashingVectorizer(**cfg).transform(tr["clean_text"].fillna(""))
tfidf = TfidfTransformer(sublinear_tf=True).fit(X)
X = tfidf.transform(X)
print(f"vectorized {X.shape} {time.time()-t0:.0f}s", flush=True)
coef, icpt = [], []
for j in range(2):
    m = Ridge(alpha=1.0, solver="sparse_cg").fit(X, y[:, j]); coef.append(m.coef_.astype(np.float32)); icpt.append(m.intercept_)
    print(f"dim {j} done {time.time()-t0:.0f}s", flush=True)
coef = np.stack(coef, 1)
text = X @ coef + np.array(icpt)
blend_raw = 0.5 * ((text - text.mean(0)) / text.std(0) * y.std(0) + y.mean(0)) + 0.5 * y
joblib.dump(dict(cfg=cfg, idf=tfidf.idf_.astype(np.float32), coef=coef, icpt=np.array(icpt), ref=ref,
                 text_mu=text.mean(0), text_sd=text.std(0), rule_mu=y.mean(0), rule_sd=y.std(0),
                 blend_mu=blend_raw.mean(0), blend_sd=blend_raw.std(0)),
            Path(__file__).parent / "checkpoint.joblib", compress=3)
print(f"saved in {time.time()-t0:.0f}s")
