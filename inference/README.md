# Inference (exam, Sun 29 Nov 16:00)

```bash
pip install -r requirements.txt          # numpy, pandas, scikit-learn, joblib
python inference/inference.py train.csv 10000
```

- Reads `pd.read_csv('train.csv', nrows=10000)`, scores valence and arousal, writes `predictions.csv`
  (`id, valence_chunks_weighted_mean, arousal_chunks_weighted_mean`). About 1 s on a laptop.
- `checkpoint.joblib` = our final model, already trained: rule constants and reference statistics,
  TF-IDF idf weights, ridge coefficients of the text model (2^20 hashed uni+bigrams, 2 outputs).
- Retrain the checkpoint: `python inference/train_checkpoint.py 500000` (about 4 min, 8 GB RAM).
- No pretrained model, no external data.
