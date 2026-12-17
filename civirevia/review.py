"""Stress-test a proposed link by removing individual pieces of location evidence."""
import hashlib
import json
from collections import Counter
from math import log2

from .config import POLICY, VERSION
from .decision import analyse, eligible, location, validate
from .text import issue
from datetime import datetime

LABELS = {"asset_id": "Asset ID", "landmark": "Landmark", "ward": "Ward"}
RELATIONS = {
    "NEEDS_LOCATION_CHECK": "Check location",
    "NEW_OR_UNCERTAIN": "No reliable match",
    "NEEDS_RESTORATION_CHECK": "Check restoration",
    "OPEN_CASE_REPEAT": "Open repeat",
    "SUSPECTED_UNRESOLVED": "Suspected unresolved",
    "POSSIBLE_RECURRENCE": "Possible recurrence",
    "UNCERTAIN_RELATION": "Needs clarification",
    "POSSIBLE_CROSS_DEPARTMENT_LINK": "Cross-department review",
}


def clarify(q, history):
    """Choose a missing field that best separates plausible historical sites."""
    when = datetime.fromisoformat(q["reported_at"])
    topic = issue(q["text"])
    sites = {}
    for h in history:
        if eligible(h, when) and h["issue"] == topic and location(q, h)[0] >= 0:
            sites[h["case_id"]] = h
    if not sites:
        return None
    options = []
    for key, label in LABELS.items():
        if q[key]:
            continue
        counts = Counter(h[key] for h in sites.values() if h[key])
        total = sum(counts.values())
        if not total:
            continue
        entropy = -sum(n / total * log2(n / total) for n in counts.values())
        options.append(dict(field=key, label=label, bits=round(entropy * total / len(sites), 3),
                            choices=sorted(counts)[:6], cases=len(sites)))
    return max(options, key=lambda x: x["bits"], default=None)


def assess(model, raw, history, answer=""):
    q = validate(raw)
    result = analyse(model, q, history, answer)
    best = result["best"]
    chosen = best["case_id"] if best else None
    checks = []
    for key, label in LABELS.items():
        if not q[key] or not chosen:
            continue
        other = analyse(model, dict(q, **{key: ""}), history)
        winner = other["best"]
        target = winner["case_id"] if winner else None
        supported = target == chosen and other["relation"] != "NEEDS_LOCATION_CHECK"
        checks.append(dict(field=label, supported=supported, case=target))
    result["stress"] = checks
    result["fragile"] = any(not row["supported"] for row in checks)
    result["clarify"] = clarify(q, history) if result["relation"] == "NEEDS_LOCATION_CHECK" else None
    result["title"] = RELATIONS[result["relation"]]
    result["version"] = VERSION
    # Bind the staff decision to the exact evidence the reviewer saw.
    result["fingerprint"] = hashlib.sha256(
        json.dumps([POLICY, result], sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()
    return result
