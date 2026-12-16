# DiaPrevent

**AI-Assisted Diabetes Risk Assessment and Preventive Health Platform**

DiaPrevent is a university research project investigating data-driven diabetes-status screening and preventive health analytics using structured public health survey data.

## Research Scope & Dataset Limitations

- **Primary Dataset:** [CDC Diabetes Health Indicators — UCI Machine Learning Repository (ID: 891)](https://archive.ics.uci.edu/dataset/891/cdc+diabetes+health+indicators) (DOI: `10.24432/C53919`), derived from CDC Behavioral Risk Factor Surveillance System (BRFSS) 2014 survey responses.
- **Target Limitation:** `Diabetes_binary = 0` indicates no diabetes (`218,334` rows, `86.07%`), while `Diabetes_binary = 1` combines **prediabetes and diabetes** (`35,346` rows, `13.93%`). It is not a confirmed-diabetes-only label and does not distinguish diabetes subtypes.
- **Cross-Sectional Scope:** All survey indicators and target labels were collected simultaneously. **This dataset does not predict future diabetes onset**; it supports cross-sectional diabetes-status classification only.
- **Population & Measurement Scope:** Responses represent self-reported U.S. adult (`18+`) telephone survey data rather than clinical laboratory biomarkers (e.g., HbA1c or fasting plasma glucose) and do not validate pediatric risk assessment.
- **Phase 1 Boundary:** Phase 1 covers dataset acquisition, verification, exploratory data analysis, and documentation. No machine learning models are trained in Phase 1.

## Project Structure

```text
DiaPrevent/
├── data/
│   ├── raw/                             # Local raw CSV storage (ignored by Git)
│   └── processed/                       # Future processed datasets (ignored by Git)
├── notebooks/
│   └── 01_dataset_exploration.ipynb     # Phase 1 exploratory data analysis notebook
├── src/
│   └── data/
│       └── acquire_dataset.py           # Reproducible UCI dataset download script
├── reports/
│   └── dataset_profile.md               # Verified dataset profile and research limitations
├── requirements.txt
├── .gitignore
└── README.md
```

## Environment Setup (Python 3.11)

1. Clone the repository and enter the project root:

```powershell
git clone https://github.com/swikarb69/DiaPrevent.git
cd DiaPrevent
```

2. Create and activate a Python 3.11 virtual environment (Windows PowerShell):

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

*(If Python 3.11 is installed via a Conda environment or custom path, pass that `python.exe` path when creating `.venv`, e.g., `& "C:\path\to\python311\python.exe" -m venv .venv`.)*

3. Upgrade `pip` and install Phase 1 dependencies:

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## Dataset Acquisition

Raw data is **not committed to GitHub** (to respect UCI/upstream licensing terms and repository hygiene) and must be downloaded locally before running the notebook.

Run from the repository root with `.venv` activated:

```powershell
python src/data/acquire_dataset.py
```

This fetches UCI Dataset ID `891` via `ucimlrepo` and writes `data/raw/diabetes_health_indicators.csv` (`253,680` rows x `22` columns: `21` features + `Diabetes_binary`). Re-running without `--force` skips overwriting an existing file; pass `--force` to re-download:

```powershell
python src/data/acquire_dataset.py --force
```

## Exploratory Data Analysis & Documentation

- **EDA Notebook:** `notebooks/01_dataset_exploration.ipynb`
- **Dataset Profile Report:** `reports/dataset_profile.md`

### Running the Notebook (from Repository Root)

Ensure `.venv` is activated and `data/raw/diabetes_health_indicators.csv` has been acquired, then launch JupyterLab or execute the notebook end-to-end:

```powershell
# Interactive JupyterLab session
jupyter lab notebooks/01_dataset_exploration.ipynb

# Or headless end-to-end execution
python -m jupyter nbconvert --to notebook --execute --inplace --ExecutePreprocessor.kernel_name=python3 notebooks/01_dataset_exploration.ipynb
```

## Phase 1 Completion Summary

- **Reproducible Acquisition:** Implemented `src/data/acquire_dataset.py` to fetch, validate, and store UCI Dataset ID `891` locally without modifying raw values or committing raw data.
- **Data Verification & EDA:** Verified `253,680` rows x `22` columns, `0` missing values, `24,206` duplicate feature+target profiles (`9.54%`), and a `6.18:1` class imbalance (`86.07%` vs `13.93%`) in `notebooks/01_dataset_exploration.ipynb`.
- **Research Profile:** Documented all 21 feature definitions, variable scale caveats (binary vs. ordinal vs. numerical), cross-sectional associations, leakage risks, and limitations in `reports/dataset_profile.md`, establishing the Phase 2 research question comparing lifestyle-only, health-indicator-only, and combined feature sets.

## Phase 2: Preprocessing & Dual-Control Splitting

- **Protocol & Report:** See `reports/phase2_research_protocol.md` and `reports/phase2_preprocessing_report.md`.
- **Generate Processed Splits & Manifests** (saved under `data/processed/`, ignored by Git):

```powershell
python -m src.data.prepare_datasets
```

- **Run Automated Pipeline Tests:**

```powershell
pytest -v
```

## Phase 3: Modeling Research Protocol

- **Protocol:** See `reports/phase3_modeling_protocol.md` (no models trained yet; Step 1 protocol definition only).
- **Planned Model Families:** Logistic Regression, Random Forest, and XGBoost evaluated primarily by PR-AUC with validation-only threshold selection (`tau_F1`, `tau_screen`) and paired statistical testing across the locked primary test split.

## Attribution & Licensing

- **Repository Attribution:** CDC Diabetes Health Indicators, UCI Machine Learning Repository (Dataset ID `891`, DOI `10.24432/C53919`), derived from CDC BRFSS 2014 survey data (`https://www.cdc.gov/brfss/annual_data/annual_2014.html`).
- **License & Redistribution:** The official UCI dataset page states *"See linked dataset for licensing info"* without an explicit standalone redistribution grant. Accordingly, `data/raw/` is excluded via `.gitignore` and data is retrieved directly from UCI.
