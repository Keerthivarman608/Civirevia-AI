"""Regenerate petitions.csv from fictional examples, using the same seed each time."""
import csv
import random
from pathlib import Path
from datetime import datetime, timedelta

DEPARTMENTS = ["Water Supply", "Roads", "Electricity", "Sanitation", "Health", "Police"]

# Issue, four English descriptions, Tamil and Tanglish.
EXAMPLES = [
    [  # Water Supply
        ('pipe leak', 'water pipe is leaking', 'pipeline has a leak', 'water is dripping from a pipe', 'ruptured main is spraying water', 'குழாய் கசிவு உள்ளது', 'thanni pipe leak aagudhu'),
        ('water supply', 'taps have run dry', 'water supply has stopped', 'nothing comes out of the tap', 'water is missing from the mains', 'குடிநீர் வரவில்லை', 'thanni supply ninnu pochu'),
        ('water supply', 'tap pressure is weak', 'water pressure keeps dropping', 'taps only give a trickle', 'flow from the faucet is low', 'குடிநீர் அழுத்தம் குறைவு', 'thanni pressure kammi'),
        ('pipe leak', 'public tap leaks all day', 'water leaks from the valve', 'pipe joint is dripping', 'fountain is seeping at its base', 'குடிநீர் குழாய் கசிகிறது', 'kuzhai leak aaguthu'),
    ],
    [  # Roads
        ('road damage', 'large pothole is forming', 'road has deep potholes', 'crater has appeared in the asphalt', 'street surface is sinking', 'சாலை பள்ளம் பெரிதாக உள்ளது', 'road la pallam irukku'),
        ('footpath', 'footpath tiles are broken', 'sidewalk is uneven', 'pavement slabs are loose', 'walkway has missing bricks', 'நடைபாதை சேதம் அடைந்துள்ளது', 'footpath romba mosam'),
        ('road damage', 'road has a long crack', 'asphalt is splitting', 'road surface is crumbling', 'tarmac is coming apart', 'சாலை விரிசல் உள்ளது', 'saalai crack aagiduchu'),
        ('road damage', 'road shoulder has collapsed', 'edge of the road is eroding', 'broken asphalt blocks one lane', 'carriageway has a sunken edge', 'சாலை ஓரம் உடைந்துள்ளது', 'saalai odanju pochu'),
    ],
    [  # Electricity
        ('streetlight', 'street light is broken', 'streetlamp is dark', 'streetlight will not switch on', 'lamp flickers at night', 'தெருவிளக்கு எரியவில்லை', 'theruvilakku velai seiyala'),
        ('power outage', 'power cut affects the block', 'electricity supply keeps failing', 'blackout affects our lane', 'current switches off repeatedly', 'மின்தடை ஏற்பட்டுள்ளது', 'minsaram adikadi poguthu'),
        ('wiring', 'electric cable hangs too low', 'power line is sagging', 'loose wire crosses the lane', 'electric pole has a dangling cable', 'மின்கம்பி தாழ்வாக உள்ளது', 'minsaara wire keela irukku'),
        ('wiring', 'transformer is humming loudly', 'electric pole is tilted', 'cable is loose at the transformer', 'wiring box is damaged', 'மின்கம்பி சேதம் அடைந்துள்ளது', 'transformer satham varudhu'),
    ],
    [  # Sanitation
        ('garbage', 'garbage collection was missed', 'trash bins are full', 'rubbish remains uncollected', 'refuse bags are piling up', 'குப்பை அகற்றப்படவில்லை', 'kuppai edukala'),
        ('sewage overflow', 'drain is overflowing', 'sewage is pooling', 'wastewater backs up outside', 'sewer water covers the path', 'கழிவுநீர் தேங்கியுள்ளது', 'sakkadai nirambi irukku'),
        ('garbage', 'waste has been dumped', 'litter covers the lane', 'trash is scattered outside', 'garbage bags cover the corner', 'குப்பை குவிந்துள்ளது', 'kuppai romba irukku'),
        ('sewage overflow', 'sewer has a blockage', 'sewage smells very strong', 'drain needs cleaning', 'manhole is backing up', 'சாக்கடை அடைத்துள்ளது', 'sakkadai block aachu'),
    ],
    [  # Health
        ('mosquito', 'mosquito numbers are rising', 'mosquitoes are breeding', 'larvae are in standing water', 'mosquito bites are common', 'கொசு அதிகம் உள்ளது', 'kosu thollai adhigam'),
        ('illness', 'fever cases are rising', 'illness is spreading', 'children have fever', 'residents report nausea', 'காய்ச்சல் பரவுகிறது', 'kaichal neraya irukku'),
        ('clinic', 'clinic lacks medicines', 'medical dispensary has no stock', 'hospital needs more medicine', 'vaccine stock has run out', 'மருத்துவமனை மருந்து பற்றாக்குறை', 'clinic la marundhu illa'),
        ('illness', 'people feel sick after eating', 'residents report vomiting', 'diarrhoea cases have appeared', 'family members feel unwell', 'காய்ச்சல் அதிகமாக உள்ளது', 'kaaichal vandhu irukku'),
    ],
    [  # Police
        ('theft', 'bicycle was stolen', 'theft of cycles was reported', 'thieves took a bike', 'someone stole a parked scooter', 'மிதிவண்டி திருட்டு நடந்தது', 'cycle thiruttu nadandhuchu'),
        ('public safety', 'harassment occurs at night', 'police patrol is needed', 'group is intimidating passersby', 'people are being harassed', 'காவல் ரோந்து தேவை', 'kaaval patrol venum'),
        ('theft', 'shop reported a burglary', 'theft was reported inside', 'break-in was reported', 'someone is stealing goods', 'கடையில் திருட்டு நடந்தது', 'kadaiyil thiruttu nadakuthu'),
        ('public safety', 'fight is disturbing residents', 'brawl has broken out', 'police help is requested for a fight', 'trespassing keeps happening', 'மிரட்டல் தொடர்கிறது', 'mirattal vandhuchu'),
    ],
]
FRAMES = [['Our neighbours say the {}.', 'Could you investigate why the {}?', 'We have noticed the {}.', 'An inspection is needed because the {}.', 'At this spot the {}.'], ['Residents confirm the {}.', 'I found that the {}.', 'Could you check why the {}?', 'A local report says the {}.', 'This morning the {}. Please investigate.']]
HIGH = ['Multiple families are affected.', 'The road is impassable.', 'This has continued for three days.', 'The situation is rapidly worsening.', 'Several people are sick.', 'There are violent threats.']
CRIT = ['Someone is injured.', 'There is an immediate injury risk.', 'A live wire is exposed.', 'The rubbish is on fire.', 'A person collapsed.', 'An armed assault is happening.']
PLACES = ['Lotus Gate', 'Amber Court', 'Pine Steps', 'Cedar Stop', 'Willow Hall', 'Orchid Plaza', 'Reed Square', 'Sky Arch', 'Jade Park', 'Blue Bell', 'Maple Stand', 'Green Circle']
OUTCOMES = [("Open repeat",""), ("Suspected unresolved","Never stopped"),
            ("Possible recurrence","Stopped, then returned"), ("Uncertain","Unsure")]


def describe(samples, lang, j, k, style, risk, dept):
    if lang == "en":
        text = FRAMES[k][j].format(samples[style])
        for word in ["people", "tap pressure", "nothing", "someone", "residents", "children",
                     "garbage collection", "rubbish remains", "larvae", "police help", "police patrol",
                     "harassment", "trespassing", "refuse bags", "family members", "thieves", "litter",
                     "vaccine stock", "waste has", "illness", "fever cases", "mosquito bites",
                     "mosquito numbers", "mosquitoes", "diarrhoea", "sewage", "wastewater"]:
            text = text.replace("the " + word, word)
        critical, high = CRIT[dept], HIGH[dept]
    elif lang == "ta":
        text = ["இங்கு ", "இன்று ", "எங்கள் பகுதியில் ", "அருகில் ", "இங்கே "][j] + samples[4] + "."
        critical, high = "உடனடி ஆபத்து உள்ளது.", "இரண்டு நாட்களாக தொடர்கிறது."
    else:
        text = ["Inga ", "Indha area la ", "Inga ippo ", "Pakkathula ", "Enga side la "][j] + samples[5] + "."
        critical, high = "Ippo immediate danger irukku.", "Rendu naal aachu."
    if risk in (0, 1):
        return text + " " + critical, "Critical"
    if risk in (3, 5, 9):
        return text + " " + high, "High"
    return text, "Normal"


def generate():
    rng = random.Random(42)
    start = datetime(2026, 8, 1, 8)
    for d, department in enumerate(DEPARTMENTS):
        for s, (outcome, answer) in enumerate(OUTCOMES):
            for j, split in enumerate(["train", "train", "train", "validation", "test"]):
                number = 20*d + 5*s + j
                case = f"C-{number+1:04}"
                opened = start + timedelta(hours=5*number, minutes=rng.randrange(56))
                later = opened + timedelta(days=rng.randint(3, 8), hours=1)
                closed = (opened + timedelta(days=2)).isoformat(timespec="minutes") if s else ""
                topic, *samples = EXAMPLES[d][(s+j+d) % 4]
                for k, date in enumerate([opened, later]):
                    if split == "train":
                        lang = ["ta","en","en","tanglish","en","en"][(2*j+k+d) % 6]
                    else:
                        lang = ["en","ta","en","en","tanglish","en","en","en"][(2*s+k+d+j) % 8]
                    style = (j + 2*s + d + k) % 4
                    risk = (3*s + j + d + 5*k) % 11
                    text, priority = describe(samples, lang, j, k, style, risk, d)
                    # A few follow-ups lack part of the location.
                    place = "" if k and d+s == 0 else PLACES[number % 12]
                    asset = "" if k and (d+s) % 3 == 0 else f"AS-{(number*83+177)%991:03}"
                    yield [case, k, split, date.isoformat(timespec="minutes"), "" if k else closed,
                           f"W{number//12+1:02}", place, asset, lang, text, topic, department,
                           priority, answer if k else "", outcome if k else "New case"]


# Each extra incident starts in English and receives a Hindi or Telugu follow-up.
INDIC = [
    ("pipe leak", "pipe is leaking", "पाइप से पानी टपक रहा है", "పైపు నుంచి నీరు కారుతోంది"),
    ("road damage", "road has a pothole", "सड़क पर गड्ढा है", "రోడ్డుపై గుంత ఉంది"),
    ("power outage", "power cut continues", "बिजली नहीं आ रही है", "కరెంట్ పోయింది"),
    ("garbage", "garbage is piling up", "कचरा नहीं उठाया गया", "చెత్త తీయలేదు"),
    ("illness", "fever cases have risen", "बुखार के मामले बढ़ रहे हैं", "జ్వరం కేసులు పెరిగాయి"),
    ("theft", "a bike was stolen", "साइकिल की चोरी हुई है", "సైకిల్ దొంగతనం జరిగింది"),
]


def extra_pairs():
    rng = random.Random(43)
    for d, (topic, en, hi, te) in enumerate(INDIC):
        for j in range(10):
            tag = f"I-{d:02}{j:02}"
            ward, place, asset = f"W{d+11:02}", PLACES[j], f"K{d}-{j:02}"
            opened = datetime(2026, 10, j+1, 8, rng.randrange(60))
            relation, answer = OUTCOMES[(d+j)%4]
            closed = (opened + timedelta(days=1)).isoformat() if answer else ""
            split = "train" if j < 6 else "validation" if j < 8 else "test"
            prefix = ["Today", "Near the entrance", "This morning", "Here", "Again"][j//2]
            loc = ["पास में", "यहाँ", "आज", "सुबह", "इस जगह"][j//2] if j%2 == 0 else ["ఇక్కడ", "ఇప్పుడు", "ఉదయం", "మళ్ళీ", "ఈ ప్రాంతంలో"][j//2]
            second = loc + " " + (hi if j%2 == 0 else te)
            yield [tag, 0, split, opened.isoformat(), closed, ward, place, asset, "en",
                   prefix + ", " + en + ".", topic, DEPARTMENTS[d], "Normal", "", "New case"]
            yield [tag, 1, split, (opened + timedelta(days=3)).isoformat(), "", ward, place,
                   asset, "hi" if j%2 == 0 else "te", second, topic, DEPARTMENTS[d],
                   "Normal", answer, relation]


if __name__ == "__main__":
    with Path(__file__).with_name("petitions.csv").open("w", newline="", encoding="utf8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow("case_id followup split reported closed ward landmark asset language text topic department priority answer outcome".split())
        writer.writerows(generate())
        writer.writerows(extra_pairs())
