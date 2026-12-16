"""Approved feature-group definitions, measurement scales, and experiment registry."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

TARGET_COL = "Diabetes_binary"
RANDOM_SEED = 42

ROW_ID_COL = "row_id"
SOURCE_ROW_ID_COL = "source_row_id"
DEDUP_ROW_ID_COL = "dedup_row_id"
GROUP_ID_COL = "group_id"
IDENTIFIER_COLS = frozenset({
    ROW_ID_COL,
    SOURCE_ROW_ID_COL,
    DEDUP_ROW_ID_COL,
    GROUP_ID_COL,
    "ID",
})

# Non-overlapping domain feature blocks (5 + 12 + 4 = 21 features)
LIFESTYLE_FEATURES: tuple[str, ...] = (
    "Smoker",
    "PhysActivity",
    "Fruits",
    "Veggies",
    "HvyAlcoholConsump",
)

HEALTH_FEATURES: tuple[str, ...] = (
    "HighBP",
    "HighChol",
    "CholCheck",
    "Stroke",
    "HeartDiseaseorAttack",
    "GenHlth",
    "MentHlth",
    "PhysHlth",
    "DiffWalk",
    "AnyHealthcare",
    "NoDocbcCost",
    "BMI",
)

DEMOGRAPHIC_FEATURES: tuple[str, ...] = (
    "Age",
    "Sex",
    "Education",
    "Income",
)

ALL_FEATURES: tuple[str, ...] = LIFESTYLE_FEATURES + HEALTH_FEATURES + DEMOGRAPHIC_FEATURES

# Sensitivity exclusions defined in Section 6.2 of reports/phase2_research_protocol.md
S1_HEALTHCARE_DROP: frozenset[str] = frozenset({
    "CholCheck",
    "AnyHealthcare",
    "NoDocbcCost",
})
S2_DOWNSTREAM_DROP: frozenset[str] = S1_HEALTHCARE_DROP | frozenset({
    "GenHlth",
    "DiffWalk",
    "PhysHlth",
})

HEALTH_S1_FEATURES: tuple[str, ...] = tuple(f for f in HEALTH_FEATURES if f not in S1_HEALTHCARE_DROP)
HEALTH_S2_FEATURES: tuple[str, ...] = tuple(f for f in HEALTH_FEATURES if f not in S2_DOWNSTREAM_DROP)

# Measurement scale classifications (Section 8)
BINARY_FEATURES: tuple[str, ...] = (
    "HighBP",
    "HighChol",
    "CholCheck",
    "Smoker",
    "Stroke",
    "HeartDiseaseorAttack",
    "PhysActivity",
    "Fruits",
    "Veggies",
    "HvyAlcoholConsump",
    "AnyHealthcare",
    "NoDocbcCost",
    "DiffWalk",
    "Sex",
)

ORDINAL_CATEGORIES: dict[str, list[int]] = {
    "GenHlth": [1, 2, 3, 4, 5],
    "Age": list(range(1, 14)),
    "Education": list(range(1, 7)),
    "Income": list(range(1, 9)),
}
ORDINAL_FEATURES: tuple[str, ...] = tuple(ORDINAL_CATEGORIES.keys())

ANTHROPOMETRIC_FEATURES: tuple[str, ...] = ("BMI",)
ZERO_INFLATED_COUNT_FEATURES: tuple[str, ...] = ("MentHlth", "PhysHlth")
NUMERICAL_FEATURES: tuple[str, ...] = ANTHROPOMETRIC_FEATURES + ZERO_INFLATED_COUNT_FEATURES


@dataclass(frozen=True)
class ExperimentSpec:
    """Metadata and exact feature signature for an approved Phase 2 experiment."""

    experiment_id: str
    description: str
    features: tuple[str, ...]
    has_sensitivity_split: bool
    manifest_column: str | None = None


EXPERIMENTS: dict[str, ExperimentSpec] = {
    "D0": ExperimentSpec(
        experiment_id="D0",
        description="Demographics-only reference baseline (D)",
        features=DEMOGRAPHIC_FEATURES,
        has_sensitivity_split=False,
    ),
    "A0": ExperimentSpec(
        experiment_id="A0",
        description="Lifestyle-only unadjusted reference (L)",
        features=LIFESTYLE_FEATURES,
        has_sensitivity_split=False,
    ),
    "B0": ExperimentSpec(
        experiment_id="B0",
        description="Health-indicators-only unadjusted reference (H)",
        features=HEALTH_FEATURES,
        has_sensitivity_split=False,
    ),
    "A": ExperimentSpec(
        experiment_id="A",
        description="Lifestyle + Demographics (L + D)",
        features=LIFESTYLE_FEATURES + DEMOGRAPHIC_FEATURES,
        has_sensitivity_split=True,
        manifest_column="split_A",
    ),
    "B": ExperimentSpec(
        experiment_id="B",
        description="Health Indicators + Demographics (H + D)",
        features=HEALTH_FEATURES + DEMOGRAPHIC_FEATURES,
        has_sensitivity_split=True,
        manifest_column="split_B",
    ),
    "C": ExperimentSpec(
        experiment_id="C",
        description="Combined Lifestyle + Health Indicators + Demographics (L + H + D)",
        features=ALL_FEATURES,
        has_sensitivity_split=False,
    ),
    "B-S1": ExperimentSpec(
        experiment_id="B-S1",
        description="Health Indicators excluding healthcare-utilization flags + Demographics (H_S1 + D)",
        features=HEALTH_S1_FEATURES + DEMOGRAPHIC_FEATURES,
        has_sensitivity_split=True,
        manifest_column="split_B_S1",
    ),
    "C-S1": ExperimentSpec(
        experiment_id="C-S1",
        description="Combined excluding healthcare-utilization flags (L + H_S1 + D)",
        features=LIFESTYLE_FEATURES + HEALTH_S1_FEATURES + DEMOGRAPHIC_FEATURES,
        has_sensitivity_split=True,
        manifest_column="split_C_S1",
    ),
    "B-S2": ExperimentSpec(
        experiment_id="B-S2",
        description="Core Health Indicators excluding potentially downstream variables + Demographics (H_S2 + D)",
        features=HEALTH_S2_FEATURES + DEMOGRAPHIC_FEATURES,
        has_sensitivity_split=True,
        manifest_column="split_B_S2",
    ),
    "C-S2": ExperimentSpec(
        experiment_id="C-S2",
        description="Combined excluding potentially downstream variables (L + H_S2 + D)",
        features=LIFESTYLE_FEATURES + HEALTH_S2_FEATURES + DEMOGRAPHIC_FEATURES,
        has_sensitivity_split=True,
        manifest_column="split_C_S2",
    ),
}

SENSITIVITY_SPLIT_EXPERIMENTS: tuple[str, ...] = tuple(
    exp_id for exp_id, spec in EXPERIMENTS.items() if spec.has_sensitivity_split
)


def validate_feature_columns(feature_cols: list[str] | tuple[str, ...]) -> list[str]:
    """Verify feature list contains only valid predictors with no duplicates or identifiers."""
    cols = list(feature_cols)
    if not cols:
        raise ValueError("Feature column list cannot be empty.")
    if len(set(cols)) != len(cols):
        raise ValueError("Feature column list contains duplicate columns.")
    forbidden = set(cols) & (IDENTIFIER_COLS | {TARGET_COL})
    if forbidden:
        raise ValueError(f"Non-predictive identifier or target columns are forbidden in features: {sorted(forbidden)}")
    unknown = set(cols) - set(ALL_FEATURES)
    if unknown:
        raise ValueError(f"Unknown feature columns specified: {sorted(unknown)}")
    return cols


def get_experiment_spec(experiment_id: str) -> ExperimentSpec:
    """Return the ExperimentSpec for a registered experiment identifier."""
    if experiment_id not in EXPERIMENTS:
        raise KeyError(f"Unknown experiment '{experiment_id}'. Valid options: {list(EXPERIMENTS.keys())}")
    return EXPERIMENTS[experiment_id]


def get_experiment_features(experiment_id: str) -> list[str]:
    """Return a copy of the exact feature list for the requested experiment."""
    return list(get_experiment_spec(experiment_id).features)


def split_features_by_scale(
    feature_cols: list[str] | tuple[str, ...],
) -> tuple[list[str], list[str], list[str]]:
    """Partition validated feature columns into (binary, ordinal, numerical) lists."""
    cols = validate_feature_columns(feature_cols)
    binary_set = set(BINARY_FEATURES)
    ordinal_set = set(ORDINAL_FEATURES)
    numerical_set = set(NUMERICAL_FEATURES)

    binary = [c for c in cols if c in binary_set]
    ordinal = [c for c in cols if c in ordinal_set]
    numerical = [c for c in cols if c in numerical_set]
    return binary, ordinal, numerical


def build_feature_group_manifest() -> dict[str, Any]:
    """Build a JSON-serializable manifest of feature blocks, scales, and experiments."""
    return {
        "target_column": TARGET_COL,
        "random_seed": RANDOM_SEED,
        "domain_blocks": {
            "L_lifestyle": list(LIFESTYLE_FEATURES),
            "H_health_indicators": list(HEALTH_FEATURES),
            "D_demographics": list(DEMOGRAPHIC_FEATURES),
            "S1_healthcare_excluded": sorted(S1_HEALTHCARE_DROP),
            "S2_downstream_excluded": sorted(S2_DOWNSTREAM_DROP),
        },
        "measurement_scales": {
            "binary": list(BINARY_FEATURES),
            "ordinal": {k: v for k, v in ORDINAL_CATEGORIES.items()},
            "numerical": list(NUMERICAL_FEATURES),
            "anthropometric": list(ANTHROPOMETRIC_FEATURES),
            "zero_inflated_counts": list(ZERO_INFLATED_COUNT_FEATURES),
        },
        "experiments": {
            exp_id: {
                "description": spec.description,
                "num_features": len(spec.features),
                "features": list(spec.features),
                "primary_split_eligible": True,
                "has_sensitivity_split": spec.has_sensitivity_split,
                "manifest_column": spec.manifest_column,
            }
            for exp_id, spec in EXPERIMENTS.items()
        },
    }
