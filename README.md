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
