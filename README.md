# DiaPrevent

**AI-Assisted Diabetes Risk Assessment and Preventive Health Platform**

DiaPrevent is a university research project focused on data-driven diabetes risk assessment and preventive health analytics.

## Phase 1: Dataset Acquisition & Exploratory Data Analysis

Phase 1 establishes a reproducible data pipeline and exploratory baseline using the official **CDC Diabetes Health Indicators** dataset from the UCI Machine Learning Repository (Dataset ID: `891`).

### Research Scope & Integrity

- The dataset is derived from Behavioral Risk Factor Surveillance System (BRFSS) survey responses and reflects **current self-reported diabetes status**, not longitudinal future onset.
- Phase 1 covers dataset acquisition, verification, exploratory data analysis (EDA), and documentation of data quality, class imbalance, and methodological limitations.
- No predictive models are trained in Phase 1.

## Project Structure

```text
DiaPrevent/
├── data/
│   ├── raw/                  # Local raw dataset storage (excluded from Git)
│   └── processed/            # Derived datasets for later phases (excluded from Git)
├── notebooks/
│   └── 01_dataset_exploration.ipynb
├── src/
│   └── data/
│       └── acquire_dataset.py
├── reports/
│   └── dataset_profile.md
├── requirements.txt
├── .gitignore
└── README.md
```

## Environment Setup

1. Create and activate a Python 3.11 virtual environment (Windows PowerShell):

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

2. Install dependencies:

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## Dataset Acquisition

- **Dataset**: CDC Diabetes Health Indicators
- **Official Source**: [UCI Machine Learning Repository — Dataset ID 891](https://archive.ics.uci.edu/dataset/891/cdc+diabetes+health+indicators) (DOI: `10.24432/C53919`)
- **Upstream Survey Source**: Centers for Disease Control and Prevention (CDC) Behavioral Risk Factor Surveillance System (BRFSS)
- **Dimensions**: `253,680` rows x `22` columns (`21` feature columns + `1` target column `Diabetes_binary`, where `0` = no diabetes and `1` = prediabetes or diabetes)

> **Research Scope Note:** This dataset represents **cross-sectional self-reported diabetes status** from survey respondents at a single point in time, **NOT longitudinal future diabetes-onset data**.

### Download Command

Run from the repository root with `.venv` activated:

```powershell
python src/data/acquire_dataset.py
```

This fetches the dataset directly via `ucimlrepo` (`fetch_ucirepo(id=891)`) and saves it locally to `data/raw/diabetes_health_indicators.csv`. Existing local files are not overwritten unless `--force` is passed:

```powershell
python src/data/acquire_dataset.py --force
```

### Attribution & Licensing

- **Repository Attribution**: CDC Diabetes Health Indicators, UCI Machine Learning Repository (Dataset ID `891`, DOI `10.24432/C53919`), derived from CDC BRFSS public health survey data.
- **License & Redistribution**: The official UCI dataset page lists *"See linked dataset for licensing info"* without an explicit standalone redistribution grant. To respect repository and upstream licensing terms, raw CSV files under `data/raw/` are excluded from Git tracking and must be acquired directly via `src/data/acquire_dataset.py`.

