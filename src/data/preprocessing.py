"""Reusable unfitted scikit-learn preprocessing pipeline constructors (Phase 2).

All transformers are returned unfitted and must be fitted exclusively on
training data inside cross-validation folds or locked train splits.
"""

from __future__ import annotations

from typing import Literal, Sequence

import numpy as np
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, RobustScaler, StandardScaler

from src.data.feature_groups import (
    ORDINAL_CATEGORIES,
    ZERO_INFLATED_COUNT_FEATURES,
    split_features_by_scale,
)


def _augment_zero_inflated_days(X: np.ndarray) -> np.ndarray:
    """Append binary (>0 days) and frequent-distress (>=14 days) flags per count column."""
    arr = np.asarray(X, dtype=np.float64)
    any_days = (arr > 0).astype(np.float64)
    freq_days = (arr >= 14).astype(np.float64)
    return np.hstack([arr, any_days, freq_days])


def _zero_inflated_feature_names(_transformer: FunctionTransformer, input_features: Sequence[str]) -> list[str]:
    """Generate deterministic output feature names for zero-inflated day indicators."""
    names = list(input_features)
    names.extend(f"{col}_gt0" for col in input_features)
    names.extend(f"{col}_ge14" for col in input_features)
    return names


def build_linear_preprocessor(
    feature_cols: Sequence[str],
    bmi_scaler: Literal["standard", "robust"] = "standard",
    add_health_day_indicators: bool = False,
) -> ColumnTransformer:
    """Construct an unfitted ColumnTransformer tailored for Logistic Regression.

    - Binary features: most-frequent imputation, numeric {0, 1} passthrough.
    - Ordinal features (Age, Education, Income, GenHlth): most-frequent imputation
      followed by OneHotEncoder with explicit valid categories and handle_unknown='ignore'.
    - Numerical features (BMI, MentHlth, PhysHlth): median imputation followed by
      StandardScaler (or RobustScaler), with optional (>0, >=14) indicators for
      zero-inflated MentHlth/PhysHlth counts.
    """
    binary_cols, ordinal_cols, numerical_cols = split_features_by_scale(list(feature_cols))
    scaler_cls = StandardScaler if bmi_scaler == "standard" else RobustScaler

    transformers: list[tuple[str, object, list[str]]] = []

    if binary_cols:
        binary_pipe = Pipeline([
            ("imputer", SimpleImputer(strategy="most_frequent")),
        ])
        transformers.append(("binary", binary_pipe, binary_cols))

    if ordinal_cols:
        categories = [ORDINAL_CATEGORIES[col] for col in ordinal_cols]
        ordinal_pipe = Pipeline([
            ("imputer", SimpleImputer(strategy="most_frequent")),
            (
                "encoder",
                OneHotEncoder(
                    categories=categories,
                    handle_unknown="ignore",
                    sparse_output=False,
                    dtype=np.float64,
                ),
            ),
        ])
        transformers.append(("ordinal", ordinal_pipe, ordinal_cols))

    if numerical_cols:
        zero_inflated_set = set(ZERO_INFLATED_COUNT_FEATURES)
        zi_cols = [c for c in numerical_cols if c in zero_inflated_set]
        plain_num_cols = [c for c in numerical_cols if c not in zero_inflated_set]

        if add_health_day_indicators and zi_cols:
            if plain_num_cols:
                plain_pipe = Pipeline([
                    ("imputer", SimpleImputer(strategy="median")),
                    ("scaler", scaler_cls()),
                ])
                transformers.append(("numerical", plain_pipe, plain_num_cols))

            zi_pipe = Pipeline([
                ("imputer", SimpleImputer(strategy="median")),
                (
                    "indicators",
                    FunctionTransformer(
                        _augment_zero_inflated_days,
                        feature_names_out=_zero_inflated_feature_names,
                        validate=False,
                    ),
                ),
                ("scaler", scaler_cls()),
            ])
            transformers.append(("health_days", zi_pipe, zi_cols))
        else:
            num_pipe = Pipeline([
                ("imputer", SimpleImputer(strategy="median")),
                ("scaler", scaler_cls()),
            ])
            transformers.append(("numerical", num_pipe, numerical_cols))

    return ColumnTransformer(
        transformers=transformers,
        remainder="drop",
        verbose_feature_names_out=False,
    )


def build_tree_preprocessor(feature_cols: Sequence[str]) -> ColumnTransformer:
    """Construct an unfitted ColumnTransformer tailored for tree-based models.

    Preserves native integer ordinal codes (1..K) and raw numerical values without
    one-hot expansion or feature scaling, while keeping defensive imputation.
    """
    binary_cols, ordinal_cols, numerical_cols = split_features_by_scale(list(feature_cols))
    transformers: list[tuple[str, object, list[str]]] = []

    if binary_cols:
        transformers.append(
            ("binary", Pipeline([("imputer", SimpleImputer(strategy="most_frequent"))]), binary_cols)
        )
    if ordinal_cols:
        transformers.append(
            ("ordinal", Pipeline([("imputer", SimpleImputer(strategy="most_frequent"))]), ordinal_cols)
        )
    if numerical_cols:
        transformers.append(
            ("numerical", Pipeline([("imputer", SimpleImputer(strategy="median"))]), numerical_cols)
        )

    return ColumnTransformer(
        transformers=transformers,
        remainder="drop",
        verbose_feature_names_out=False,
    )


def build_preprocessing_pipeline(
    feature_cols: Sequence[str],
    model_family: Literal["linear", "tree"] = "linear",
    bmi_scaler: Literal["standard", "robust"] = "standard",
    add_health_day_indicators: bool = False,
) -> ColumnTransformer:
    """Factory returning an unfitted preprocessing pipeline for 'linear' or 'tree' models."""
    if model_family == "linear":
        return build_linear_preprocessor(
            feature_cols=feature_cols,
            bmi_scaler=bmi_scaler,
            add_health_day_indicators=add_health_day_indicators,
        )
    if model_family == "tree":
        return build_tree_preprocessor(feature_cols=feature_cols)
    raise ValueError(f"Unsupported model_family '{model_family}'. Expected 'linear' or 'tree'.")
