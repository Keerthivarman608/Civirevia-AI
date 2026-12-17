"""Text processing is shared by training and the offline inference engine."""

import json
import re
import unicodedata

from .config import DATA

LANG = json.loads((DATA / "glossary.json").read_text(encoding="utf8"))
GLOSS = {k: v for block in LANG.values() for k, v in block.items()}
TERMS = re.compile(
    r"(?<![\w\u0900-\u097f\u0b80-\u0c7f])("
    + "|".join(map(re.escape, sorted(GLOSS, key=len, reverse=True)))
    + r")(?![\w\u0900-\u097f\u0b80-\u0c7f])"
)
ISSUES = {
    "pipe leak": r"\b(?:leak\w*|burst|dripping|drips|seeping|gushing|ruptured|spraying|oozing)\b",
    "water supply": r"\b(?:water|tap[s]?|pipeline|pipe|faucet|pressure|tanker)\b",
    "road damage": r"\b(?:pothole\w*|road\w*|asphalt|crater|tarmac|street surface|carriageway)\b",
    "footpath": r"\b(?:cobblestones?|footpath\w*|sidewalk|pavement|walkway|paving)\b",
    "wiring": r"\b(?:cable\w*|wire[s]?|wiring|sparks?|sparking|transformer|power line|electric pole)\b",
    "streetlight": r"\b(?:street\s?(?:light|lamp)s?|lamp\w*)\b",
    "power outage": r"\b(?:power|electricity|blackout|outage|voltage|current)\b",
    "sewage overflow": r"\b(?:sewage|sewer\w*|drain\w*|wastewater|manhole)\b",
    "garbage": r"\b(?:rubbish|trash|bins?|refuse|garbage|litter|waste|dump\w*)\b",
    "mosquito": r"\b(?:mosquito\w*|larvae|dengue)\b",
    "illness": r"\b(?:fever\w*|illness|vomiting|sick|diarrhoea|infection|nausea|unwell)\b",
    "clinic": r"\b(?:ambulance|clinic|medical|hospital|medicin\w*|vaccine\w*|dispensary|nurse)\b",
    "theft": r"\b(?:theft\w*|stolen|stealing|stole|robbery|burglar\w*|thieves|snatch\w*|break.in)\b",
    "public safety": r"\b(?:police|patrol\w*|threat\w*|harass\w*|fight\w*|intimidat\w*|assault\w*|brawl|trespass\w*)\b",
}


def normal(text):
    s = " ".join(unicodedata.normalize("NFKC", text).lower().split())
    return TERMS.sub(lambda m: GLOSS[m[0]], s)


def issue(text):
    s = normal(text)
    # Choose the first reported problem, preferring specific evidence within a clause.
    for part in re.split(r"[.;!?]|\band now\b", s):
        # Illness after exposure needs health review even when the source is a water point.
        if re.search(ISSUES["illness"], part) and re.search(r"after|following|due to", part):
            return "illness"
        for label, pattern in ISSUES.items():
            if re.search(pattern, part):
                return label
    return "unspecified"


def features(text):
    s = normal(text)
    label = issue(s)
    return s if label == "unspecified" else f"{s} {label} {label}"


def summary(text, landmark):
    first = re.split(r"(?<=[.!?])\s+", " ".join(text.split()))[0]
    place = "" if not landmark or landmark.casefold() in first.casefold() else landmark
    n = max(10, 25 - len(place.split()))
    words = first.split()
    short = " ".join(words[:n])
    if len(short) > 175 or len(words) > n:
        short = short[:175].rstrip() + "…"
    return short + (f" · {place}" if place else "")


HAZARDS = [
    (
        "CRITICAL",
        r"\b(?:exposed (?:live |electric(?:al)? )?(?:wire|cable)s?|(?:live|electric(?:al)?) (?:wire|cable)s?(?: (?:is |are )?exposed)?|active fire|on fire|fire (?:has )?(?:started|broke out|is spreading)|sparking|immediate (?:danger|injury risk)|someone (?:is |was )?injured|armed assault|person (?:has )?collapsed|electric shock|flames|the building is burning|ambulance (?:is )?(?:required|needed)|thee pidichu)\b|தீ பிடித்துள்ளது|மின்சாரம் தாக்கியது|உடனடி ஆபத்து|आग लगी|खुला तार|మంటలు|కరెంట్ షాక్",
    ),
    (
        "HIGH",
        r"\b(?:for (?:over )?(?:[2-9]|\d{2,}|two|three|four|five|six|several) (?:days?|nights?)|no (?:drinking )?water|no electricity|without (?:power|water)|blocked (?:the )?(?:entire )?road|road (?:is )?(?:completely )?blocked|impassable|(?:sewage|sewer) (?:is )?(?:overflow\w*|flooding)|rapidly worsening|multiple families|several (?:people|residents) (?:are )?sick|violent threats?|threatening|total blackout|rendu naal|thanni varala)\b|இரண்டு நாட்களாக|தண்ணீர் வரவில்லை|கழிவுநீர் வழிகிறது|दो दिन से|पानी नहीं|రెండు రోజులుగా|నీరు రావడం లేదు",
    ),
]
NEG = re.compile(
    r"(?:\b(?:no|not|never|without|was|were|previously|yesterday|false alarm|no longer)\b(?:\s+[\w'-]+){0,3}\s*$)",
    re.I,
)
RESOLVED = re.compile(
    r"^\s*(?:(?:is|was|has|had|been|now|already|the|are|no|longer|isn't|not)\s+){0,4}(?:resolved|fixed|stopped|repaired|removed|safe|extinguished|insulated|covered|out\b|இல்லை|illai|illa\b|no longer|not exposed)",
    re.I,
)


def urgency(text):
    uncertain = []
    for grade, pattern in HAZARDS:
        for m in re.finditer(pattern, text, re.I):
            before = re.split(r"[.,;!?]|\bbut\b", text[: m.start()], flags=re.I)[-1]
            after = text[m.end() :]
            if (
                NEG.search(before)
                or RESOLVED.search(after)
                or re.match(r"\s+(?:is |are )?(?:not|no longer)\b", after, re.I)
            ):
                uncertain.append(m[0])
                continue
            return (
                grade,
                m[0],
                "Immediate risk phrase. Prioritise human review."
                if grade == "CRITICAL"
                else "Disruption or escalation phrase. Expedite review.",
            )
    if uncertain:
        return (
            "NORMAL",
            uncertain[0],
            "Possible negation, past or resolved danger. Verify the current risk manually.",
        )
    return (
        "NORMAL",
        " ".join(text.split())[:95],
        "No configured escalation phrase found. Check for unrecognised risks.",
    )
