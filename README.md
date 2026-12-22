# Medication Safety Checker

Local SQLite-backed prototype for medication safety checks.

## Dataset sources

| Source | Use in this project |
| --- | --- |
| **RxNorm – NLM** | Standardize medication names / RxCUI via RxNav REST API |
| **DDI Corpus (Hugging Face)** | Small demo sample of MECHANISM/EFFECT/ADVISE/INT pairs (`OpenMed/DDI-Corpus-Processed`, CC BY-NC 4.0) — not a clinical rule DB |
| **openFDA Drug Label API** | Label lookup for dosage / warnings / interactions context |
| **Phansalkar et al. 2012** | Seed high-priority contraindicated pairs for EHR-style demo alerts |

## Setup

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m src.main
```

`python -m src.main` initializes the DB and opens **Module 1** (Authentication & User Management).

Default doctor login: `doctor` / `doctor123`

Optional dataset seed (network required):

```powershell
python -m src.main --seed-datasets
```

### Module 1 use cases

| ID | Feature |
| --- | --- |
| UC01 | Register patient access → unique Patient ID |
| UC02 | Authenticate doctor → doctor dashboard |
| UC03 | Reject invalid login → session stays unauthenticated |
| UC04 | Role-based access for patient vs doctor |
| UC05 | End doctor session / logout |

## Disclaimer

This project is educational/demo only. openFDA and DDI corpus content must not be used for medical-care decisions without qualified clinical review.
