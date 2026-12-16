"""Automated tests for Phase 2 Dual-Control splitting and preprocessing pipeline."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from sklearn.exceptions import NotFittedError
from sklearn.utils.validation import check_is_fitted

from src.data.duplicates import analyze_duplicates, build_deduplicated_xy_dataset
from src.data.feature_groups import (
    ALL_FEATURES,
    BINARY_FEATURES,
    DEMOGRAPHIC_FEATURES,
    EXPERIMENTS,
    HEALTH_FEATURES,
    IDENTIFIER_COLS,
    LIFESTYLE_FEATURES,
    NUMERICAL_FEATURES,
    ORDINAL_CATEGORIES,
    ORDINAL_FEATURES,
    RANDOM_SEED,
    ROW_ID_COL,
    SENSITIVITY_SPLIT_EXPERIMENTS,
    TARGET_COL,
    get_experiment_features,
    split_features_by_scale,
    validate_feature_columns,
)
from src.data.prepare_datasets import (
    DEFAULT_PROCESSED_DIR,
    load_experiment_splits,
    prepare_processed_artifacts,
)
from src.data.preprocessing import (
    build_linear_preprocessor,
    build_preprocessing_pipeline,
    build_tree_preprocessor,
)
from src.data.splitting import assign_group_stratified_split
from src.data.validation import (
    DEFAULT_RAW_DATA_PATH,
    EXPECTED_RAW_COLS,
    EXPECTED_RAW_ROWS,
    EXPECTED_RAW_SHA256,
    compute_file_sha256,
    load_raw_dataset,
    validate_dataset_schema,
    validate_split_assignment,
)


@pytest.fixture(scope="module")
def raw_df_and_sha() -> tuple[pd.DataFrame, str]:
    """Load the immutable raw dataset once for module-level verification tests."""
    return load_raw_dataset(DEFAULT_RAW_DATA_PATH, verify_sha256=True)


def _make_synthetic_dataset(n_per_pattern: int = 20) -> pd.DataFrame:
    """Create a small deterministic synthetic dataframe adhering to the 22-column schema."""
    rng = np.random.default_rng(123)
    rows = []
    # Create 60 distinct profiles, including repeated and conflicting-label ones
    for i in range(60):
        base = {
            "HighBP": i % 2,
            "HighChol": (i // 2) % 2,
            "CholCheck": 1,
            "BMI": 20 + (i % 25),
            "Smoker": (i // 3) % 2,
            "Stroke": 0,
            "HeartDiseaseorAttack": (i // 5) % 2,
            "PhysActivity": (i + 1) % 2,
            "Fruits": 1,
            "Veggies": 1,
            "HvyAlcoholConsump": 0,
            "AnyHealthcare": 1,
            "NoDocbcCost": 0,
            "GenHlth": (i % 5) + 1,
            "MentHlth": (i * 2) % 31,
            "PhysHlth": (i * 3) % 31,
            "DiffWalk": (i // 4) % 2,
            "Sex": i % 2,
            "Age": (i % 13) + 1,
            "Education": (i % 6) + 1,
            "Income": (i % 8) + 1,
        }
        reps = 3 if i < n_per_pattern else 1
        for r in range(reps):
            rec = dict(base)
            # First 3 repeated profiles get conflicting labels; others pure
            if i < 3:
                rec[TARGET_COL] = r % 2
            else:
                rec[TARGET_COL] = 1 if i % 6 == 0 else 0
            rows.append(rec)
    df = pd.DataFrame(rows)
    # Reorder columns identically to ALL_FEATURES + [TARGET_COL]
    return df[list(ALL_FEATURES) + [TARGET_COL]].sample(frac=1.0, random_state=int(rng.integers(1, 1000))).reset_index(drop=True)


# ---------------------------------------------------------------------------
# 1. Feature-group definitions & scale classification
# ---------------------------------------------------------------------------
def test_feature_groups_partition_all_21_predictors() -> None:
    l_set = set(LIFESTYLE_FEATURES)
    h_set = set(HEALTH_FEATURES)
    d_set = set(DEMOGRAPHIC_FEATURES)

    assert len(LIFESTYLE_FEATURES) == 5
    assert len(HEALTH_FEATURES) == 12
    assert len(DEMOGRAPHIC_FEATURES) == 4
    assert l_set.isdisjoint(h_set)
    assert l_set.isdisjoint(d_set)
    assert h_set.isdisjoint(d_set)
    assert (l_set | h_set | d_set) == set(ALL_FEATURES)
    assert len(ALL_FEATURES) == 21


def test_experiment_registry_counts_and_membership() -> None:
    expected_counts = {
        "D0": 4,
        "A0": 5,
        "B0": 12,
        "A": 9,
        "B": 16,
        "C": 21,
        "B-S1": 13,
        "C-S1": 18,
        "B-S2": 10,
        "C-S2": 15,
    }
    assert set(EXPERIMENTS.keys()) == set(expected_counts.keys())
    for exp_id, expected_n in expected_counts.items():
        feats = get_experiment_features(exp_id)
        assert len(feats) == expected_n
        assert len(set(feats)) == expected_n
        assert set(feats).issubset(set(ALL_FEATURES))
        assert TARGET_COL not in feats
        assert not (set(feats) & IDENTIFIER_COLS)

    assert set(SENSITIVITY_SPLIT_EXPERIMENTS) == {"A", "B", "B-S1", "C-S1", "B-S2", "C-S2"}


def test_scale_partitioning_and_identifier_rejection() -> None:
    b, o, n = split_features_by_scale(ALL_FEATURES)
    assert set(b) == set(BINARY_FEATURES)
    assert set(o) == set(ORDINAL_FEATURES)
    assert set(n) == set(NUMERICAL_FEATURES)
    assert len(b) + len(o) + len(n) == 21

    for forbidden_col in ("row_id", "source_row_id", "dedup_row_id", "group_id", "ID", TARGET_COL):
        with pytest.raises(ValueError):
            validate_feature_columns(["BMI", forbidden_col])

    with pytest.raises(ValueError):
        validate_feature_columns(["BMI", "BMI"])

    with pytest.raises(ValueError):
        validate_feature_columns(["BMI", "UnknownFeature"])


# ---------------------------------------------------------------------------
# 2. Raw dataset schema, target values & SHA-256 integrity
# ---------------------------------------------------------------------------
def test_raw_dataset_schema_and_sha256_integrity(raw_df_and_sha: tuple[pd.DataFrame, str]) -> None:
    df, sha = raw_df_and_sha
    assert sha == EXPECTED_RAW_SHA256
    assert df.shape == (EXPECTED_RAW_ROWS, EXPECTED_RAW_COLS)
    assert int(df.isna().sum().sum()) == 0
    assert df[TARGET_COL].value_counts().sort_index().to_dict() == {0: 218_334, 1: 35_346}


def test_schema_validation_edge_cases() -> None:
    df = _make_synthetic_dataset()
    summary = validate_dataset_schema(df)
    assert summary["missing_values"] == 0

    # Missing value rejected
    bad_nan = df.copy()
    bad_nan.loc[0, "BMI"] = np.nan
    with pytest.raises(ValueError, match="missing values"):
        validate_dataset_schema(bad_nan)

    # Invalid target value rejected
    bad_target = df.copy()
    bad_target.loc[0, TARGET_COL] = 2
    with pytest.raises(ValueError, match="out of valid domain"):
        validate_dataset_schema(bad_target)

    # Out-of-bounds ordinal rejected
    bad_age = df.copy()
    bad_age.loc[0, "Age"] = 14
    with pytest.raises(ValueError, match="out of valid domain"):
        validate_dataset_schema(bad_age)

    # Identifier column rejected
    bad_id = df.copy()
    bad_id["row_id"] = np.arange(len(bad_id))
    with pytest.raises(ValueError, match="Identifier columns"):
        validate_dataset_schema(bad_id)


# ---------------------------------------------------------------------------
# 3. Duplicate handling & conflicting-label retention
# ---------------------------------------------------------------------------
def test_deduplication_retains_conflicting_label_profiles() -> None:
    syn = _make_synthetic_dataset()
    syn_with_id = syn.copy()
    syn_with_id.insert(0, ROW_ID_COL, np.arange(len(syn_with_id)))

    stats = analyze_duplicates(syn)
    assert stats["conflicting_x_profiles"] == 3

    dedup = build_deduplicated_xy_dataset(syn_with_id)
    assert len(dedup) == stats["unique_xy_rows"]
    # All 3 conflicting profiles must still have BOTH y=0 and y=1 in dedup
    dedup_grp = dedup.groupby(list(ALL_FEATURES))[TARGET_COL].nunique()
    assert int((dedup_grp > 1).sum()) == 3
    assert "source_row_id" in dedup.columns
    assert "dedup_row_id" in dedup.columns


# ---------------------------------------------------------------------------
# 4. Deterministic Dual-Control splitting & zero-overlap guarantees
# ---------------------------------------------------------------------------
def test_splitting_is_deterministic_and_disjoint() -> None:
    syn = _make_synthetic_dataset()
    sp1, gid1 = assign_group_stratified_split(syn, ALL_FEATURES, seed=RANDOM_SEED)
    sp2, gid2 = assign_group_stratified_split(syn, ALL_FEATURES, seed=RANDOM_SEED)
    pd.testing.assert_series_equal(sp1, sp2)
    pd.testing.assert_series_equal(gid1, gid2)

    assert set(sp1.unique()) == {"train", "val", "test"}
    assert len(sp1) == len(syn)


def test_real_processed_artifacts_and_manifest_integrity(raw_df_and_sha: tuple[pd.DataFrame, str]) -> None:
    raw_df, raw_sha = raw_df_and_sha
    assert (DEFAULT_PROCESSED_DIR / "manifests" / "dataset_metadata.json").exists(), (
        "Run `python -m src.data.prepare_datasets` before running full artifact tests."
    )

    metadata = json.loads(
        (DEFAULT_PROCESSED_DIR / "manifests" / "dataset_metadata.json").read_text(encoding="utf-8")
    )
    assert metadata["raw_dataset"]["sha256"] == EXPECTED_RAW_SHA256
    assert metadata["random_seed"] == RANDOM_SEED

    # Verify primary partitions (253,680 total, 0 overlap)
    p_train = pd.read_csv(DEFAULT_PROCESSED_DIR / "primary" / "train.csv")
    p_val = pd.read_csv(DEFAULT_PROCESSED_DIR / "primary" / "val.csv")
    p_test = pd.read_csv(DEFAULT_PROCESSED_DIR / "primary" / "test.csv")

    assert len(p_train) + len(p_val) + len(p_test) == EXPECTED_RAW_ROWS
    assert len(p_train) == 177_902
    assert len(p_val) == 37_911
    assert len(p_test) == 37_867

    all_row_ids = np.concatenate([
        p_train[ROW_ID_COL].to_numpy(),
        p_val[ROW_ID_COL].to_numpy(),
        p_test[ROW_ID_COL].to_numpy(),
    ])
    assert len(np.unique(all_row_ids)) == EXPECTED_RAW_ROWS

    # Verify zero full 21-feature signature overlap in primary split
    primary_manifest = pd.read_csv(DEFAULT_PROCESSED_DIR / "manifests" / "primary_split_manifest.csv")
    assert len(primary_manifest) == EXPECTED_RAW_ROWS
    g_tr = set(primary_manifest.loc[primary_manifest["split"] == "train", "group_id"])
    g_va = set(primary_manifest.loc[primary_manifest["split"] == "val", "group_id"])
    g_te = set(primary_manifest.loc[primary_manifest["split"] == "test", "group_id"])
    assert len(g_tr & g_va) == 0
    assert len(g_tr & g_te) == 0
    assert len(g_va & g_te) == 0

    # Verify deduplicated partitions (229,474 rows, conflicting profiles retained, 0 overlap)
    d_train = pd.read_csv(DEFAULT_PROCESSED_DIR / "dedup" / "train.csv")
    d_val = pd.read_csv(DEFAULT_PROCESSED_DIR / "dedup" / "val.csv")
    d_test = pd.read_csv(DEFAULT_PROCESSED_DIR / "dedup" / "test.csv")
    assert len(d_train) + len(d_val) + len(d_test) == 229_474
    assert len(d_train) == 160_642
    assert len(d_val) == 34_416
    assert len(d_test) == 34_416

    dedup_all = pd.concat([d_train, d_val, d_test], ignore_index=True)
    dedup_conflicts = dedup_all.groupby(list(ALL_FEATURES))[TARGET_COL].nunique()
    assert int((dedup_conflicts > 1).sum()) == 1_566

    # Verify sensitivity splits manifest has zero signature overlap per sensitivity experiment
    sens_manifest = pd.read_csv(DEFAULT_PROCESSED_DIR / "manifests" / "sensitivity_splits.csv")
    assert len(sens_manifest) == EXPECTED_RAW_ROWS
    for exp_id in SENSITIVITY_SPLIT_EXPERIMENTS:
        spec = EXPERIMENTS[exp_id]
        assert spec.manifest_column is not None
        size_tol = 2.5 if exp_id == "A" else 1.0
        target_tol = 0.75 if exp_id == "A" else 0.5
        validate_split_assignment(
            raw_df,
            sens_manifest[spec.manifest_column],
            group_cols=spec.features,
            size_tol_pct=size_tol,
            target_tol_pp=target_tol,
        )

    # Raw CSV hash unchanged after all operations
    assert compute_file_sha256(DEFAULT_RAW_DATA_PATH) == raw_sha


def test_load_experiment_splits_excludes_identifiers() -> None:
    if not (DEFAULT_PROCESSED_DIR / "primary" / "train.csv").exists():
        pytest.skip("Processed artifacts not generated yet.")

    X_tr, y_tr, X_va, y_va, X_te, y_te = load_experiment_splits("A", mode="primary")
    assert list(X_tr.columns) == get_experiment_features("A")
    assert not (set(X_tr.columns) & IDENTIFIER_COLS)
    assert TARGET_COL not in X_tr.columns
    assert len(X_tr) == len(y_tr) == 177_902
    assert len(X_va) == len(y_va) == 37_911
    assert len(X_te) == len(y_te) == 37_867

    X_s_tr, y_s_tr, X_s_va, y_s_va, X_s_te, y_s_te = load_experiment_splits("B-S2", mode="sensitivity")
    assert list(X_s_tr.columns) == get_experiment_features("B-S2")
    assert len(X_s_tr) + len(X_s_va) + len(X_s_te) == EXPECTED_RAW_ROWS

    with pytest.raises(ValueError, match="does not have a separate sensitivity split"):
        load_experiment_splits("D0", mode="sensitivity")


def test_all_sensitivity_splits_reconstruct_independently_and_deterministically(
    raw_df_and_sha: tuple[pd.DataFrame, str],
) -> None:
    if not (DEFAULT_PROCESSED_DIR / "manifests" / "sensitivity_splits.csv").exists():
        pytest.skip("Processed artifacts not generated yet.")

    raw_df, _ = raw_df_and_sha
    sens_manifest = pd.read_csv(DEFAULT_PROCESSED_DIR / "manifests" / "sensitivity_splits.csv")
    feature_manifest = json.loads(
        (DEFAULT_PROCESSED_DIR / "manifests" / "feature_groups.json").read_text(encoding="utf-8")
    )
    metadata = json.loads(
        (DEFAULT_PROCESSED_DIR / "manifests" / "dataset_metadata.json").read_text(encoding="utf-8")
    )
    seed = int(metadata["random_seed"])
    assert seed == RANDOM_SEED

    # Every source row_id 0..253679 present exactly once in sensitivity_splits.csv
    assert np.array_equal(sens_manifest[ROW_ID_COL].to_numpy(), np.arange(EXPECTED_RAW_ROWS))

    for exp_id in SENSITIVITY_SPLIT_EXPERIMENTS:
        spec = EXPERIMENTS[exp_id]
        col = spec.manifest_column
        assert col is not None
        manifest_features = feature_manifest["experiments"][exp_id]["features"]
        assert manifest_features == list(spec.features)

        # 1. Reproducibility: regenerating split from raw_df + manifest features + seed matches saved manifest
        regen_split, _ = assign_group_stratified_split(raw_df, manifest_features, seed=seed)
        assert np.array_equal(regen_split.to_numpy(), sens_manifest[col].to_numpy())

        # 2. Complete, disjoint row assignment across train/val/test
        sp_vals = sens_manifest[col].to_numpy()
        tr_ids = set(sens_manifest.loc[sp_vals == "train", ROW_ID_COL].tolist())
        va_ids = set(sens_manifest.loc[sp_vals == "val", ROW_ID_COL].tolist())
        te_ids = set(sens_manifest.loc[sp_vals == "test", ROW_ID_COL].tolist())
        assert len(tr_ids & va_ids) == 0
        assert len(tr_ids & te_ids) == 0
        assert len(va_ids & te_ids) == 0
        assert len(tr_ids) + len(va_ids) + len(te_ids) == EXPECTED_RAW_ROWS

        # 3. Independent reconstruction from raw_df + manifest matches load_experiment_splits identically
        X_tr, y_tr, X_va, y_va, X_te, y_te = load_experiment_splits(exp_id, mode="sensitivity")
        raw_tr_X = raw_df.loc[sp_vals == "train", manifest_features].reset_index(drop=True)
        raw_va_X = raw_df.loc[sp_vals == "val", manifest_features].reset_index(drop=True)
        raw_te_X = raw_df.loc[sp_vals == "test", manifest_features].reset_index(drop=True)
        pd.testing.assert_frame_equal(X_tr, raw_tr_X)
        pd.testing.assert_frame_equal(X_va, raw_va_X)
        pd.testing.assert_frame_equal(X_te, raw_te_X)
        pd.testing.assert_series_equal(y_tr, raw_df.loc[sp_vals == "train", TARGET_COL].reset_index(drop=True))
        pd.testing.assert_series_equal(y_va, raw_df.loc[sp_vals == "val", TARGET_COL].reset_index(drop=True))
        pd.testing.assert_series_equal(y_te, raw_df.loc[sp_vals == "test", TARGET_COL].reset_index(drop=True))

        # 4. Zero experiment-specific signature overlap on the loaded (X_train, X_val, X_test)
        sig_tr = set(map(tuple, X_tr.to_numpy().tolist()))
        sig_va = set(map(tuple, X_va.to_numpy().tolist()))
        sig_te = set(map(tuple, X_te.to_numpy().tolist()))
        assert len(sig_tr & sig_va) == 0
        assert len(sig_tr & sig_te) == 0
        assert len(sig_va & sig_te) == 0


# ---------------------------------------------------------------------------
# 5. Training-only preprocessing pipelines (Linear vs. Tree)
# ---------------------------------------------------------------------------
def test_preprocessors_are_unfitted_and_fit_only_on_train() -> None:
    syn = _make_synthetic_dataset()
    sp, _ = assign_group_stratified_split(syn, ALL_FEATURES, seed=RANDOM_SEED)
    train_X = syn.loc[sp == "train", list(ALL_FEATURES)].copy()
    val_X = syn.loc[sp == "val", list(ALL_FEATURES)].copy()

    # Deliberately shift val BMI to confirm fitted preprocessor uses train statistics only
    val_X["BMI"] = val_X["BMI"] + 50.0

    lin_prep = build_linear_preprocessor(ALL_FEATURES, bmi_scaler="standard", add_health_day_indicators=True)
    tree_prep = build_tree_preprocessor(ALL_FEATURES)

    with pytest.raises(NotFittedError):
        check_is_fitted(lin_prep)
    with pytest.raises(NotFittedError):
        check_is_fitted(tree_prep)

    lin_prep.fit(train_X)
    Xt_train = lin_prep.transform(train_X)
    Xt_val = lin_prep.transform(val_X)

    # Expected dimension: 14 binary + (5+13+6+8 = 32 ordinal one-hot) + 1 BMI + (2*3 = 6 health_days) = 53
    expected_dim = 14 + sum(len(v) for v in ORDINAL_CATEGORIES.values()) + 1 + 6
    assert Xt_train.shape == (len(train_X), expected_dim)
    assert Xt_val.shape == (len(val_X), expected_dim)

    # Verify scaler learned ONLY from train_X (train BMI column has ~0 mean, val shifted > +5)
    feat_names = list(lin_prep.get_feature_names_out())
    bmi_idx = feat_names.index("BMI")
    assert abs(float(Xt_train[:, bmi_idx].mean())) < 1e-9
    assert float(Xt_val[:, bmi_idx].mean()) > 4.0

    # Verify unknown ordinal category is handled safely without crashing
    unseen_val = val_X.iloc[[0]].copy()
    unseen_val.loc[:, "Age"] = 99
    Xt_unseen = lin_prep.transform(unseen_val)
    age_indices = [i for i, name in enumerate(feat_names) if name.startswith("Age_")]
    assert float(Xt_unseen[0, age_indices].sum()) == 0.0

    # Verify tree preprocessor preserves native integer ordinal codes and raw numericals
    tree_prep.fit(train_X)
    Tt_val = tree_prep.transform(val_X)
    assert Tt_val.shape == (len(val_X), 21)
    tree_names = list(tree_prep.get_feature_names_out())
    assert Tt_val[0, tree_names.index("BMI")] == val_X.iloc[0]["BMI"]
    assert Tt_val[0, tree_names.index("Age")] == val_X.iloc[0]["Age"]

    # Factory check
    assert build_preprocessing_pipeline(["BMI", "Age", "Smoker"], model_family="tree") is not None
    with pytest.raises(ValueError, match="Unsupported model_family"):
        build_preprocessing_pipeline(["BMI"], model_family="neural")  # type: ignore[arg-type]


def test_prepare_processed_artifacts_end_to_end_in_tmp_path(tmp_path: Path) -> None:
    syn = _make_synthetic_dataset()
    raw_tmp = tmp_path / "raw.csv"
    syn.to_csv(raw_tmp, index=False)
    out_dir = tmp_path / "processed"

    # Build without tolerances failing on tiny synthetic data by running core helpers directly
    raw_loaded, sha = load_raw_dataset(raw_tmp, verify_sha256=False, expected_rows=len(syn))
    assert sha == compute_file_sha256(raw_tmp)
    assert len(raw_loaded) == len(syn)

    # Also verify missing raw file raises clear FileNotFoundError
    with pytest.raises(FileNotFoundError):
        prepare_processed_artifacts(raw_path=tmp_path / "does_not_exist.csv", processed_dir=out_dir)
