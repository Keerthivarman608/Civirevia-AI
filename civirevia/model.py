"""Sparse, dependency-free inference for the exported scikit-learn pipeline."""

import gzip
import json
import math
import re
from collections import Counter
from functools import lru_cache

from .config import MODEL, VERSION
from .text import features


def grams(s, kind):
    if kind == "word":
        t = re.findall(r"(?u)\b\w\w+\b", s.lower())
        yield from t
        yield from (a + " " + b for a, b in zip(t, t[1:]))
    else:
        for n in range(3, 6):
            for i in range(len(s) - n + 1):
                yield s[i : i + n]


class Model:
    def __init__(self, path=MODEL):
        try:
            with gzip.open(path, "rt", encoding="utf8") as f:
                self.m = json.load(f)
            if self.m["version"] != VERSION:
                raise ValueError
        except (OSError, KeyError, ValueError, EOFError) as exc:
            raise RuntimeError(
                "Model unavailable. Restore models/route-v2.json.gz or run python -m scripts.train."
            ) from exc

    @lru_cache(maxsize=1024)
    def vector(self, text):
        s = features(text).lower()
        out = {}
        for channel in self.m["channels"]:
            vocab = channel["terms"]
            counts = Counter(grams(s, channel["kind"]))
            values = {
                vocab[w][0]: (1 + math.log(n)) * vocab[w][1]
                for w, n in counts.items()
                if w in vocab
            }
            length = math.sqrt(sum(v * v for v in values.values())) or 1
            out.update({i: v / length for i, v in values.items()})
        return out

    def predict(self, text):
        vec = self.vector(text)
        logits = [
            bias + sum(weights[i] * v for i, v in vec.items())
            for bias, weights in zip(self.m["intercept"], self.m["coef"])
        ]
        ex = [math.exp(l - max(logits)) for l in logits]
        return sorted(
            [dict(name=n, score=e / sum(ex)) for n, e in zip(self.m["classes"], ex)],
            key=lambda x: -x["score"],
        )

    def lexical(self, a, b):
        va, vb = self.vector(a), self.vector(b)
        length = math.sqrt(sum(x * x for x in va.values()) * sum(y * y for y in vb.values()))
        return min(1.0, sum(v * vb.get(i, 0) for i, v in va.items()) / (length or 1))

    @lru_cache(maxsize=1024)
    def embedding(self, text):
        """Project a petition into the shared space of paired training reports."""
        projection = self.m["projection"]
        dense = [0.0] * len(projection[0])
        for i, value in self.vector(text).items():
            for j, weight in enumerate(projection[i]):
                dense[j] += value * weight
        length = math.sqrt(sum(x*x for x in dense)) or 1
        return tuple(x / length for x in dense)

    def paired(self, a, b):
        return max(0.0, min(1.0, sum(x*y for x,y in zip(self.embedding(a), self.embedding(b)))))

    def similarity(self, a, b):
        return .4 * self.lexical(a, b) + .6 * self.paired(a, b)
