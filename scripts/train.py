"""Train and export inert model data, then verify the portable inference path."""

import csv
import gzip
import json

import numpy as np
import sklearn
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import FeatureUnion, Pipeline
from threadpoolctl import threadpool_limits

from civirevia.config import DATA, MODEL, SEED, VERSION
from civirevia.model import Model
from civirevia.text import features


def main():
    with (DATA / "petitions.csv").open(encoding="utf8") as f:
        data = [r for r in csv.DictReader(f) if r["split"] == "train"]
    X = [features(r["text"]) for r in data]
    y = [r["department"] for r in data]
    enc = FeatureUnion(
        [
            ("word", TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)),
            ("char", TfidfVectorizer(analyzer="char", ngram_range=(3, 5), sublinear_tf=True)),
        ]
    )
    clf = LogisticRegression(C=8, random_state=SEED, max_iter=700, tol=1e-6)
    with threadpool_limits(limits=1):
        pipeline = Pipeline([("features", enc), ("classifier", clf)]).fit(X, y)
    channels = []
    offset = 0
    for kind, tr in enc.transformer_list:
        terms = {k: [int(v) + offset, float(tr.idf_[v])] for k, v in tr.vocabulary_.items()}
        channels.append({"kind": kind, "terms": terms})
        offset += len(terms)
    m = dict(
        version=VERSION,
        seed=SEED,
        sklearn=sklearn.__version__,
        samples=len(X),
        classes=clf.classes_.tolist(),
        coef=clf.coef_.tolist(),
        intercept=clf.intercept_.tolist(),
        channels=channels,
    )
    # Fit a joint subspace on paired descriptions, grouped strictly within training.
    # Normalise the mean vector of each pair so one incident contributes one row.
    from sklearn.decomposition import TruncatedSVD
    from sklearn.preprocessing import normalize
    vectors = enc.transform(X)
    by_case = {}
    for i, row in enumerate(data):
        by_case.setdefault(row["case_id"], []).append(i)
    assert all(len(v) == 2 for v in by_case.values())
    a, b = zip(*by_case.values())
    paired = normalize(vectors[list(a)] + vectors[list(b)])
    with threadpool_limits(limits=1):
        projection = TruncatedSVD(n_components=32, random_state=SEED).fit(paired)
    m["projection"] = np.round(projection.components_.T, 7).tolist()
    MODEL.parent.mkdir(parents=True, exist_ok=True)
    MODEL.write_bytes(
        gzip.compress(json.dumps(m, ensure_ascii=False, sort_keys=True).encode(), mtime=0)
    )
    actual = Model()
    for row, expected in zip(data, pipeline.predict_proba(X)):
        scores = {r["name"]: r["score"] for r in actual.predict(row["text"])}
        np.testing.assert_allclose([scores[k] for k in clf.classes_], expected, atol=1e-10, rtol=0)
    expected_vectors = normalize(projection.transform(vectors))
    for text, expected in zip((r["text"] for r in data), expected_vectors):
        np.testing.assert_allclose(actual.embedding(text), expected, atol=2e-6, rtol=0)
    print(
        f"{len(X)} training samples, {offset} features. Export parity verified on all training records."
    )


if __name__ == "__main__":
    main()
