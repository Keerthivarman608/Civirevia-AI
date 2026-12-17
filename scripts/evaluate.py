"""Calculate model errors on independent wording and replay chronologically paired cases."""
import csv
import json
from collections import Counter
from pathlib import Path

from civirevia.config import DATA, MODEL, VERSION, instant
from civirevia.model import Model
from civirevia.decision import analyse, RESTORE
from civirevia.text import issue, urgency


def load(name):
    with (DATA/name).open(encoding="utf8") as f:
        return list(csv.DictReader(f))


def score(rows, model):
    errors = []
    langs = {}
    confusion = Counter()
    priority_hits = route_hits = critical = flagged = 0
    for r in rows:
        lang = r["language"]
        scores = langs.setdefault(lang, [0,0])
        prediction = model.predict(r["text"])[0]
        predicted = prediction["name"]
        expected = r["department"]
        risk, _, _ = urgency(r["text"])
        target = r["priority"].upper()
        scores[0] += int(predicted == expected)
        scores[1] += 1
        route_hits += int(predicted == expected)
        priority_hits += int(risk == target)
        critical += int(target == "CRITICAL")
        flagged += int(target == "CRITICAL" and risk == target)
        confusion[expected,predicted] += 1
        if predicted != expected or risk != target:
            errors.append(dict(text=r["text"],language=lang,expected=expected,predicted=predicted,
                               priority=risk,expected_priority=target,
                               check=prediction["score"]<.60 or issue(r["text"])=="unspecified"))
    classes = sorted({x["department"] for x in rows})
    matrix = [[confusion[w,c] for c in classes] for w in classes]
    f1 = [2*row[i]/(sum(row)+sum(col[i] for col in matrix)) for i,row in enumerate(matrix)]
    return dict(total=len(rows), routing=route_hits, priority=priority_hits, languages=langs,
                macro_f1=round(sum(f1)/len(f1),4), labels=classes, matrix=matrix,
                critical=critical, critical_found=flagged, errors=errors)


def as_history(r):
    at = instant(r["reported"])
    events = [dict(event_at=at, recorded_at=at, event_type="OPEN")]
    if r["closed"]:
        end = instant(r["closed"])
        events.append(dict(event_at=end, recorded_at=end, event_type="CLOSED"))
    return dict(case_id=r["case_id"], petition_id=r["case_id"], issue=issue(r["text"]),
                text=r["text"], department=r["department"], ward=r["ward"], landmark=r["landmark"],
                asset_id=r["asset"], reported_at=at, available_at=at, linked_at=at, events=events)


def replay(rows, model):
    history = [as_history(r) for r in rows if r["split"]=="train" and r["followup"]=="0"]
    totals = dict(first=0, false_match=0, pairs=0, lexical=0, projection=0,
                  ranked=0, before=0, after=0, errors=[])
    answers = dict(zip(("Never stopped","Stopped, then returned","Unsure"), RESTORE))
    for r in sorted((x for x in rows if x["split"]=="test"), key=lambda x: x["reported"]):
        q = dict(text=r["text"], ward=r["ward"], landmark=r["landmark"],
                 asset_id=r["asset"], reported_at=instant(r["reported"]))
        earlier = [h for h in history if h["reported_at"] < q["reported_at"]]
        out = analyse(model,q,earlier)
        if r["followup"] == "0":
            totals["first"] += 1
            totals["false_match"] += int(out["best"] is not None)
            history.append(as_history(r))
            continue
        totals["pairs"] += 1
        for key, fn in (("lexical",model.lexical),("projection",model.similarity)):
            top = max(earlier,key=lambda old:fn(q["text"],old["text"]),default=None)
            totals[key] += int(top is not None and top["case_id"] == r["case_id"])
        good = out["best"] is not None and out["best"]["case_id"] == r["case_id"]
        totals["ranked"] += int(good)
        answer = answers.get(r["answer"],"")
        wanted = RESTORE.get(answer,"OPEN_CASE_REPEAT")
        totals["before"] += int(good and out["relation"] == wanted)
        if out["question"] and answer:
            out = analyse(model,q,earlier,answer)
        if good and out["relation"] == wanted:
            totals["after"] += 1
        else:
            totals["errors"].append([r["case_id"],wanted,out["relation"]])
    return totals


def evaluate():
    data = load("petitions.csv")
    holdout = load("holdout.csv")
    model = Model()
    assert not {x["text"] for x in holdout} & {x["text"] for x in data+load("checks.csv")}
    return dict(version=VERSION, split=dict(Counter(r["split"] for r in data)),
                template=score([r for r in data if r["split"]=="test"],model),
                development=score(load("checks.csv"),model), fresh=score(holdout,model),
                matching=replay(data, model))


if __name__ == "__main__":
    output = evaluate()
    text = json.dumps(output,ensure_ascii=False,indent=2)
    MODEL.with_name("metrics.json").write_text(text+"\n",encoding="utf8")
    print(text)
