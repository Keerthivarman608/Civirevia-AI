"""Rank earlier reports and make advisory recommendations. No side effects."""

import json
import re
from datetime import datetime
from math import exp

from .config import DATA, POLICY, instant
from .text import issue, normal, summary, urgency

PAIRS = [set(p) for p in json.loads((DATA / "issue_pairs.json").read_text(encoding="utf8"))]
RESTORE = {
    "NEVER_STOPPED": "SUSPECTED_UNRESOLVED",
    "STOPPED_THEN_RETURNED": "POSSIBLE_RECURRENCE",
    "UNSURE": "UNCERTAIN_RELATION",
}
LINKS = {
    "OPEN_CASE_REPEAT",
    "SUSPECTED_UNRESOLVED",
    "POSSIBLE_RECURRENCE",
    "POSSIBLE_CROSS_DEPARTMENT_LINK",
}
QUESTION = "Did the problem stop after the earlier case was closed?"


def field(x, limit, title):
    if not isinstance(x, str) or len(x) > limit or re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", x):
        raise ValueError(f"Check {title}. Use at most {limit} characters.")
    if re.search(r"\b[\w.+-]+@[\w.-]+\.\w+|(?<!\d)(?:\d[\s()-]*){10,}(?!\d)", x):
        raise ValueError("Use fictional details only. Remove any phone, email or long ID number.")
    return x.strip()


def validate(q):
    if not isinstance(q, dict):
        raise ValueError("Enter a petition.")
    out = {
        key: field(q.get(key, ""), size, key)
        for key, size in [
            ("text", 2000),
            ("ward", 8),
            ("landmark", 80),
            ("asset_id", 32),
            ("language", 12),
        ]
    }
    if not any(c.isalpha() for c in out["text"]):
        raise ValueError("Describe the issue in words before analysing.")
    w = out["ward"].upper().replace(" ", "")
    if w and not re.fullmatch(r"W?0?[1-9]|W?[1-9][0-9]", w):
        raise ValueError("Enter a ward from W01 to W99, or leave it blank.")
    out["ward"] = f"W{int(w.lstrip('W')):02}" if w else ""
    out["asset_id"] = out["asset_id"].upper()
    if out["asset_id"] and not re.fullmatch(r"[A-Z0-9][A-Z0-9_-]{1,31}", out["asset_id"]):
        raise ValueError("Use 2–32 letters, digits, underscores or hyphens for the asset ID.")
    if out["language"] not in ("en", "ta", "tanglish", "hi", "te", "auto", ""):
        raise ValueError("Choose a listed language.")
    out["reported_at"] = instant(q.get("reported_at"))
    return out


def signature(place):
    return re.sub(r"[\W_]+", "", normal(place).replace("sch.", "school"))


def location(q, h):
    same_ward = q["ward"] and q["ward"] == h["ward"]
    same_asset = q["asset_id"] and q["asset_id"] == h["asset_id"]
    qs, hs = signature(q["landmark"]), signature(h["landmark"])
    if (
        (q["ward"] and h["ward"] and not same_ward)
        or (q["asset_id"] and h["asset_id"] and not same_asset)
        or (qs and hs and qs != hs)
    ):
        return -1, "Location conflict"
    if same_asset:
        return 1.0, "Same asset ID"
    if same_ward and qs and qs == hs:
        return 0.85, "Same ward and landmark"
    if same_ward:
        return 0.35, "Only the ward matches"
    return 0.0, "Location unverified"


def eligible(h, when):
    return all(
        datetime.fromisoformat(h[key]) < when
        for key in ("reported_at", "available_at", "linked_at")
    )


def analyse(model, raw, history, answer="", policy=POLICY):
    q = validate(raw)
    if not isinstance(answer, str) or (answer and answer not in RESTORE):
        raise ValueError("Choose a valid restoration answer.")
    routes = model.predict(q["text"])
    level, span, reason = urgency(q["text"])
    topic = issue(q["text"])
    when = datetime.fromisoformat(q["reported_at"])
    by_case = {}
    for h in history:
        if not eligible(h, when):
            continue
        events = sorted(
            [
                e
                for e in h["events"]
                if datetime.fromisoformat(e["event_at"]) < when
                and datetime.fromisoformat(e["recorded_at"]) < when
            ],
            key=lambda e: e["event_at"],
        )
        if not events:
            continue
        loc, why = location(q, h)
        if loc < 0:
            continue
        days = (when - datetime.fromisoformat(h["reported_at"])).total_seconds() / 86400
        other = h["issue"]
        same = topic == other and topic != "unspecified"
        cross = (
            {topic, other} in PAIRS
            and days <= policy["cross_days"]
            and loc >= 0.85
            and routes[0]["name"] != h["department"]
        )
        if not same and not cross:
            continue
        t = model.similarity(q["text"], h["text"])
        recency = exp(-days / policy["days"])
        score = policy["text"] * t + policy["place"] * loc + policy["recency"] * recency
        status = events[-1]["event_type"]
        row = dict(
            case_id=h["case_id"],
            petition_id=h["petition_id"],
            department=h["department"],
            text=h["text"],
            ward=h["ward"],
            landmark=h["landmark"],
            asset_id=h["asset_id"],
            reported_at=h["reported_at"],
            state=status,
            events=events,
            days=days,
            score=score,
            similarity=t,
            lexical=model.lexical(q["text"], h["text"]),
            paired=model.paired(q["text"], h["text"]),
            location=loc,
            recency=recency,
            place_reason=why,
            cross=cross,
            issue=other,
            rule=f"{other} + {topic}" if cross else "",
        )
        key = (h["case_id"], cross)
        if key not in by_case or score > by_case[key]["score"]:
            by_case[key] = row
    related = sorted([v for v in by_case.values() if v["cross"]], key=lambda v: -v["score"])
    ranked = sorted(
        [v for v in by_case.values() if not v["cross"]],
        key=lambda v: (v["location"] >= 0.85, v["score"]),
        reverse=True,
    )
    strong = [v for v in ranked if v["location"] >= 0.85 and v["score"] >= policy["minimum"]]
    best = strong[0] if strong else None
    relation = "NEW_OR_UNCERTAIN"
    if best:
        if len(strong) > 1 and best["score"] - strong[1]["score"] < policy["tie"]:
            relation = "NEEDS_LOCATION_CHECK"
        elif best["state"] == "CLOSED":
            relation = RESTORE.get(answer, "NEEDS_RESTORATION_CHECK")
        else:
            relation = "OPEN_CASE_REPEAT"
    elif related:
        best = related[0]
        relation = "POSSIBLE_CROSS_DEPARTMENT_LINK"
    elif not (q["asset_id"] or (q["ward"] and q["landmark"])) or (
        ranked and ranked[0]["location"] == 1
    ):
        relation = "NEEDS_LOCATION_CHECK"
    if answer and relation not in RESTORE.values():
        raise ValueError("The case evidence changed. Analyse the petition again before answering.")
    short = summary(q["text"], q["landmark"])
    if level == "CRITICAL" and span.casefold() not in short.casefold():
        short += " / " + span
    return dict(
        report=q,
        issue=topic,
        routes=routes[:2],
        uncertain=routes[0]["score"] < policy["route_review"] or topic == "unspecified",
        urgency=level,
        evidence=span,
        reason=reason,
        summary=short,
        candidates=ranked[:5],
        related=related[:3],
        best=best,
        relation=relation,
        answer=answer,
        can_approve=relation in LINKS,
        manual_score=bool(best and not best["cross"] and best["score"] < policy["strong"]),
        question=QUESTION if relation in {*RESTORE.values(), "NEEDS_RESTORATION_CHECK"} else "",
    )
