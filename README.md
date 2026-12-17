# Civirevia AI · Phase 2

**Galaxy Warriors · HackNorth: Polar Edition · PS 1.3**  
An offline prototype for handling civic complaints, reviewing repeated incidents and tracking service updates.

## Start the desk

Install Python 3.10 or newer with SQLite. Extract the whole project, open a terminal in this folder and run

```sh
python app.py
```

Windows users can double-click **START_WINDOWS.bat**. The server prints its local address and two temporary access codes. Copy only the code for the role you want. On the same computer, use a regular window for Officer and a private window for Supervisor, or sign out to switch roles. Codes change on restart. Sessions last one hour. Keep the terminal open and stop with Ctrl+C.

The included model needs no pip packages, account, cloud service or GPU to run. On a busy port, use the address in the terminal. The app listens on 127.0.0.1 and normally uses port 8502.

## Try the complete workflow

1. As **Officer**, choose **Try the school gate case**. The app finds W-041, a closed repair at Lotus School in W07. A different ward has the same school name.
2. Compare **Never stopped** with **Stopped, then returned**. Expand **Location checks** to see whether removing a single fact changes the match.
3. Select **Send to review** and copy the private receipt. Keep it out of public documents. It appears once.
4. As **Supervisor**, refresh **Review queue**, open the new report and approve the proposed link. The original case stays intact. A reviewer can also save separately, change a department with a note or reject a link.
5. Move work to **In progress** and post a public update. The next states are **Resolved** and, if needed, **Reopened**. Open **Track a receipt** on the sign-in page to read updates. The response omits the complaint and staff notes.
6. Visit **Ward overview** to filter a fictional ward grid, inspect the journal check or export a JSON summary as supervisor. **Model results** shows held-out errors and comparison counts.

Try **Only the school name** to see which fact to ask for next. **Asset ID only** shows a fragile match. **New live wire hazard** checks for danger beyond the opening sentence. Only use fictional reports. Dictation requires a browser that supports on-device speech recognition, an installed speech pack and microphone permission. When unavailable, type the petition. The desk has no server audio upload endpoint.

## Architecture

```mermaid
flowchart TD
    A["Officer intake"] --> B["Validate and normalise the report"]
    B --> C["Word and character classifier plus urgency rules"]
    B --> D["Retrieve earlier cases and check locations"]
    D --> E["Remove one location clue and repeat the search"]
    C --> F["Officer records repair response"]
    E --> F
    F --> G["Supervisor checks the evidence and decides"]
    G --> H[("SQLite event journal")]
    H --> I["Register and ward counts"]
    H --> J["Public status updates by private receipt"]
    H --> D
```

- **Triage** uses multinomial logistic regression over word unigrams, bigrams and 3–5 character sequences. A glossary covers selected Tamil, Tanglish, Hindi and Telugu phrases. Explanations show the matched urgency phrase. The opening sentence, location and a detected critical phrase form the summary.
- **Paired retrieval** fits a 32-dimensional truncated SVD projection to the normalised sum of two descriptions per training incident. Text similarity combines 40% plain TF-IDF cosine with 60% projected cosine. Ranking weights text at 55%, location at 35% and recency at 10%. Incompatible sites are excluded. Only events already recorded before the complaint qualify.
- **Evidence checks** repeat the search while independently omitting the ward, landmark and asset ID. A changed or ambiguous result requires a supervisor note before linking. When the site remains unclear, the app ranks missing fields by the entropy of their known values multiplied by coverage. The highest-scoring field becomes the next clarification prompt. It cannot determine whether a repair actually worked.
- **Review** records the original complaint, the evidence, an answer and a decision as events. The server checks the revision and evidence fingerprint before accepting a decision. Unique request IDs prevent duplicate writes. The local HMAC chain detects altered events when the key is intact. It cannot detect a complete rollback or protect against an administrator with the key.

## Verification

```sh
python -m unittest -v
python -m scripts.evaluate
```

The model and measurements ship in [models](models). The evaluation command rebuilds the results file. Refresh **Model results** after running it. Tests use temporary databases.

| Synthetic evaluation | Result |
|---|---|
| Fresh wording, six examples per language group | 27/30 correct routes, macro-F1 0.9015 |
| English, Tamil, mixed, Hindi, Telugu | 4/6, 5/6, 6/6, 6/6, 6/6 |
| Fresh priority decisions | 30/30 including 2 critical examples |
| Template test | 71/72 routes, 72/72 priority decisions |
| Right earlier case first on the same 36 follow-ups | 7 with TF-IDF alone, 8 with projection added, 34 with the full checks |
| Right case and relationship | 8/36 before scripted answers and 34/36 after |
| First reports with a false best match | 0/36 |

The seeded generator produces 360 reports for 180 fictional incidents. Pairs stay together across 216 training, 72 validation and 72 test reports. Templates repeat. The original 36 examples in [checks.csv](data/checks.csv) informed development. The 30 separate reports in [holdout.csv](data/holdout.csv) were written after freezing the model. Neither file enters training. These small synthetic tests do not estimate accuracy on real complaints.

**Errors.** A sunken lane, disappearing bags and a blocked canal lacked familiar terms. All three prompted a department check. A template mentioning sewer water went to Water Supply instead of Sanitation without a warning. A ward-only report lacked a reliable site. The sewer-water error also broke a cross-language follow-up. The scripted restoration answers test the decision logic, not actual repair outcomes.

## Optional model rebuild

Use Python 3.12 in a fresh virtual environment for training. This needs the packages in requirements.txt. The generator overwrites the synthetic CSV. The trainer writes compressed JSON parameters and checks the portable classifier and projection against scikit-learn on each training sample.

```sh
python -m pip install -r requirements.txt
python data/generate.py
python -m scripts.train
python -m scripts.evaluate
python -m unittest -v
```

## Operating limits

Local files are stored in the ignored **local** directory. Keep the database and journal.key together and out of Git. Use a separate writable folder through CIVI_HOME for a new demonstration. Run one server per data folder. The eight starting cases use dates relative to the first start. Repeated demonstrations can change the next recommendation.

This prototype uses role codes and local SQLite storage. It has no individual staff accounts, production identity provider, external message delivery, real municipal map or emergency dispatch. Status updates appear in the receipt portal. A deployment needs independent validation, privacy controls, hardened hosting and operational testing. No claim of patentability is made.

## Credits

Galaxy Warriors supplied the proposal, implementation brief and school-gate scenario. Phase 2 reuses local Civirevia prototypes. OpenAI ChatGPT and Codex generated code, synthetic examples, tests and documentation. No citizen records, pretrained weights or external model APIs are used.

Tested with Python 3.12.16 (PSF) and SQLite 3.55.0 (public domain). Training used scikit-learn 1.8.0, NumPy 2.3.5, SciPy 1.17.0, joblib 1.5.3 and threadpoolctl 3.6.0 (BSD-style licences, with bundled component notices where applicable). Browser tests used Playwright and Chromium. Training dependencies are optional and their binaries are excluded.
