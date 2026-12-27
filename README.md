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

`python -m src.main` initializes the DB and opens the console menu for authentication, patients, medications, reference import, combined safety analysis, alert review, reporting, and audit history.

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

### Module 2 use cases

| ID | Feature |
| --- | --- |
| UC06 | Reject duplicate Patient ID |
| UC07 | Validate name, date of birth/age, and optional sex |
| UC08 | Find a patient by Patient ID |
| UC09 | Update profile details without changing Patient ID |
| UC10 | Select a patient profile for screening |

### Module 3 use cases

| ID | Feature |
| --- | --- |
| UC11 | Record a medication with required details |
| UC12 | Reject blank or non-numeric dose values |
| UC13 | Reject invalid dates and end dates before start dates |
| UC14 | Accept only configured dose units and routes |
| UC15 | Update a medication without changing its record ID |
| UC16 | Discontinue a medicine and keep it in history |
| UC17 | Map a product/brand to a normalized ingredient |

### Module 4 use cases

| ID | Feature |
| --- | --- |
| UC18 | Import standardized medication reference records |
| UC19 | Validate medication reference structure before accepting records |
| UC20 | Mark ambiguous or unresolved ingredient mappings for review |
| UC21 | Approve a mapping or leave it unresolved |
| UC22 | Import the selected interaction subset into staging |
| UC23 | Validate imported interaction rules before use |
| UC24 | Activate a validated and reviewed interaction rule |

Seeded interaction records from `--seed-datasets` stay inactive until a doctor/admin reviews and activates them.

### Module 5 use cases

| ID | Feature |
| --- | --- |
| UC25 | Build unique active ingredient pairs |
| UC26 | Match interaction pairs regardless of stored order |
| UC27 | Detect a configured interaction from an activated rule |
| UC28 | Report no match without creating an unsupported warning |
| UC29 | Keep one finding per matched ingredient pair in a screening run |
| UC30 | Retain rule ID, source record, source URL, and dataset version |

### Module 6 use cases

| ID | Feature |
| --- | --- |
| UC31 | Group active medicines by normalized ingredient |
| UC32 | Detect duplicate active ingredients across products |
| UC33 | Exclude discontinued medicines from duplicate checks |

### Module 7 use cases

| ID | Feature |
| --- | --- |
| UC34 | Find an applicable dosage rule by ingredient, formulation, route, and population |
| UC35 | Check whether the entered dose unit matches the rule or has a supported conversion |
| UC36 | Convert a dose only with a tested conversion |
| UC37 | Record a pass when a compatible dose is within the configured range |
| UC38 | Flag a compatible dose that falls outside the configured range |
| UC39 | Return not evaluated when no applicable rule or required information is available |

Startup seeds a few **prototype demonstration** dosage ranges. They are educational samples, not clinical dosing advice.

### Module 8 use cases

| ID | Feature |
| --- | --- |
| UC40 | Generate a traceable safety alert with a unique ID |
| UC41 | Display severity only when the source supplies it |
| UC42 | Group findings by interaction, duplicate ingredient, and dosage |
| UC43 | Let a doctor acknowledge an alert while preserving the original finding |
| UC44 | Record a review note without changing the medication list |
| UC45 | Generate a screening summary with patient ID, time, findings, and limitations |
| UC46 | Retain and retrieve prior screening history |
| UC47 | Record data changes, screening actions, and dataset imports in the audit log |

## Disclaimer

This project is educational/demo only. openFDA and DDI corpus content must not be used for medical-care decisions without qualified clinical review.
