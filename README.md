# leaf-check

A phone page that checks a bean leaf for disease from one photo. It answers "angular leaf spot", "bean rust" or "healthy", or it says that it is not
sure and that an expert should look. It keeps photos on the phone while there is no network.

<img src="results/phone.png" width="260" alt="The page on a phone, with a list of checked leaves">

The photos are from [ibean](https://github.com/AI-Lab-Makerere/ibean) (Makerere University, MIT license): bean leaves taken with a phone in Ugandan
fields and labelled by crop experts. I chose the prompt, the model and the photo size on 133 validation photos and then ran them on 128 test photos.

## Results

**What the app does**, on the 128 test photos:

| | |
|---|---|
| Answers itself, at least 80 sure | 93 photos, **92 right** |
| Sends to an expert | 35 photos |
| Sick leaves called healthy | 0 of 86 |
| Cost and time | about $0.01 and 4 seconds per photo |

I fixed the limit of 80 before I looked at how any limit performs. Without it, the app would be right on 115 of 128 (90%). Eleven of the 13 mistakes are healthy
leaves called bean rust, so it is too careful with small dots and dust.

**Prompt, model and photo size.** Share of photos right:

| Model | Prompt | Longest side | Validation | Test | Cost per photo |
|---|---|---|---|---|---|
| **Claude Sonnet 5.6** | **one plain question** | **500 px** | **97.7%** | **89.8%** | **$0.0103** |
| Claude Sonnet 5.6 | description of each disease | 500 px | 97.0% | 86.7% | $0.0109 |
| Claude Sonnet 5.6 | one plain question | 300 px | 94.7% | 93.8% | $0.0095 |
| Claude Sonnet 5.6 | one plain question | 200 px | 86.5% | | $0.0093 |
| Claude Sonnet 5.6 | one plain question | 120 px | 59.4% | | $0.0092 |
| Claude Haiku 4.5 | one plain question | 500 px | 66.9% | 62.5% | $0.0022 |
| Claude Haiku 4.5 | description of each disease | 500 px | 54.9% | 56.2% | $0.0027 |
| Claude Haiku 4.5 | description and 9 labelled photos | 500 px | 72.2% | 65.6% | $0.0057 to $0.0088 |

* The long prompt with a description of each disease did not help either model.
* The small model finds 2 of 43 bean rust leaves in the test photos. Nine example photos raise that to 30, but then it misses most angular leaf spot.
* On the test photos 300 px did better than 500 px. I kept 500 px, because the choice was made on the validation photos. The gap is 5 photos and could be chance.

**Is a language model needed?** A pretrained MobileNet with a small classifier on top, trained on expert labels, costs nothing per photo:

| Labelled photos per class | 3 | 10 | 30 | 100 | 341 |
|---|---|---|---|---|---|
| Test photos right | 62% | 75% | 84% | 89% | **94%** |

With about 100 labelled photos per class it equals the language model, and with 341 it is better. So the language model is the right start when nobody has labelled
photos yet. The app stores each expert correction, and those are the photos that would replace it.

**Bad photos** are stopped before any money is spent. I damaged each test photo on purpose:

| | Sent back |
|---|---|
| Good photo | 0 of 128 |
| Blurred | 128 of 128 |
| Too dark | 128 of 128 |
| Overexposed | 108 of 128 |

## How it works

```mermaid
flowchart LR
  P[photo] --> S[made smaller and saved on the phone]
  S -->|when there is a network| Q{dark, burnt or blurred?}
  Q -->|yes| R[take it again]
  Q -->|no| M[model: what is on the leaf, label, how sure]
  M -->|80 or more| A[answer]
  M -->|below 80| E[ask an expert]
  E --> C[(corrections)]
```

* **No network**: the page opens without one. Photos wait in the browser's database and are sent when the connection returns.
* **Paid once**: the phone gives each photo an id. If the answer is lost on the way and the photo is sent again, the saved answer is returned.
* **Daily budget**: at $1.00 a day new checks stop and the photos wait on the phone.
* **Runs that continue**: the evaluation saves every answer at once, so a run that breaks off does not pay for the same photo twice.

## Run it

Needs Python 3.11+ and the [Claude Code](https://claude.com/claude-code) command line, signed in. No API key is stored here.

```bash
pip install -e ".[dev,trained]"
playwright install chromium
python -m leafcheck.fetch                     # the photos, 180 MB
pytest -q                                     # calls no model
uvicorn leafcheck.app:app                     # http://localhost:8000
python -m leafcheck.bench --split validation --version v1 --side 500 --model claude-sonnet-5-6
python -m leafcheck.review                    # which answers should an expert see?
python -m leafcheck.trained --split test
python -m leafcheck.damage --split test
```

## Limits

* It knows two diseases of one crop. A leaf with another disease gets one of the three answers.
* 128 test photos is a small set. 92 of 93 could be as low as 94% on new photos (95% interval).
* These photos have been public since 2020, so the model may have seen some of them in training.
* "Sure" is the model's own number, not a measured probability.
* I tested the page in Chromium at phone size, not on a farm and not on an old phone. A phone needs HTTPS for the offline part.
* It has no login. Put it behind one before others can reach it, or anyone can use up the budget.
