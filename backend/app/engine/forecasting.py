import warnings
from pathlib import Path

import numpy as np
import pandas as pd

from lightgbm import LGBMRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error
from statsmodels.tsa.holtwinters import ExponentialSmoothing

from app.config import (
    DATA_DIR,
    FORECAST_HORIZON_DAYS,
    HISTORY_DAYS
)

warnings.filterwarnings("ignore")


# ============================================================
# CONFIGURATION
# ============================================================

FORECAST_HORIZON = FORECAST_HORIZON_DAYS
VALIDATION_DAYS = 14
MINIMUM_TRAINING_DAYS = 28

CONSUMPTION_FILE = DATA_DIR / "consumption_history.csv"

FORECAST_OUTPUT_FILE = DATA_DIR / "demand_forecasts.csv"
MODEL_OUTPUT_FILE = DATA_DIR / "forecast_model_comparison.csv"


# ============================================================
# DATA LOADING AND VALIDATION
# ============================================================

def load_consumption_data():

    print("\nLoading consumption history...")

    if not CONSUMPTION_FILE.exists():
        raise FileNotFoundError(
            f"Consumption file not found: {CONSUMPTION_FILE}"
        )

    df = pd.read_csv(CONSUMPTION_FILE)

    required_columns = [
        "date",
        "facility_id",
        "medicine_id",
        "consumed_quantity"
    ]

    missing = [
        col for col in required_columns
        if col not in df.columns
    ]

    if missing:
        raise ValueError(
            f"Missing consumption columns: {missing}"
        )

    df["date"] = pd.to_datetime(
        df["date"],
        errors="coerce"
    )

    df["consumed_quantity"] = pd.to_numeric(
        df["consumed_quantity"],
        errors="coerce"
    )

    df = df.dropna(
        subset=[
            "date",
            "facility_id",
            "medicine_id",
            "consumed_quantity"
        ]
    )

    df["consumed_quantity"] = (
        df["consumed_quantity"].clip(lower=0)
    )

    df["date"] = df["date"].dt.normalize()

    print(f"Consumption records loaded: {len(df)}")

    print(
        "Facilities:",
        df["facility_id"].nunique()
    )

    print(
        "Medicines:",
        df["medicine_id"].nunique()
    )

    return df


# ============================================================
# CREATE COMPLETE DAILY TIME SERIES
# ============================================================

def prepare_daily_series(group):

    group = group.copy()

    daily = (
        group.groupby("date")["consumed_quantity"]
        .sum()
        .sort_index()
    )

    if daily.empty:
        return pd.Series(dtype=float)

    full_dates = pd.date_range(
        start=daily.index.min(),
        end=daily.index.max(),
        freq="D"
    )

    daily = daily.reindex(
        full_dates,
        fill_value=0
    )

    daily.index.name = "date"

    return daily.astype(float)


# ============================================================
# FEATURE ENGINEERING FOR LIGHTGBM
# ============================================================

def create_features(history, target_date):

    values = list(history)

    if len(values) < 14:
        return None

    target_date = pd.Timestamp(target_date)

    features = {

        "lag_1": values[-1],

        "lag_2": values[-2],

        "lag_3": values[-3],

        "lag_7": values[-7],

        "lag_14": values[-14],

        "rolling_mean_7": np.mean(values[-7:]),

        "rolling_mean_14": np.mean(values[-14:]),

        "rolling_std_7": np.std(values[-7:]),

        "rolling_std_14": np.std(values[-14:]),

        "day_of_week": target_date.dayofweek,

        "day_of_month": target_date.day,

        "month": target_date.month,

        "trend": len(values)

    }

    return features


# ============================================================
# MOVING AVERAGE MODEL
# ============================================================

def moving_average_forecast(train, horizon):

    recent_values = train[-28:]

    average_demand = float(
        np.mean(recent_values)
    )

    return np.full(
        horizon,
        max(0, average_demand)
    )


# ============================================================
# HOLT-WINTERS MODEL
# ============================================================

def holt_winters_forecast(train, horizon):

    train = np.asarray(
        train,
        dtype=float
    )

    if len(train) < MINIMUM_TRAINING_DAYS:
        return moving_average_forecast(
            train,
            horizon
        )

    if np.std(train) < 0.0001:
        return np.full(
            horizon,
            max(0, float(np.mean(train)))
        )

    try:

        model = ExponentialSmoothing(
            train,
            trend="add",
            seasonal="add",
            seasonal_periods=7,
            initialization_method="estimated"
        )

        fitted = model.fit(
            optimized=True
        )

        predictions = fitted.forecast(
            horizon
        )

        return np.maximum(
            np.asarray(predictions),
            0
        )

    except Exception:

        # Fallback if the seasonal model cannot fit.
        return moving_average_forecast(
            train,
            horizon
        )


# ============================================================
# LIGHTGBM TRAINING
# ============================================================

def train_lightgbm_model(train):

    train = np.asarray(
        train,
        dtype=float
    )

    if len(train) < MINIMUM_TRAINING_DAYS:
        return None

    feature_rows = []
    target_values = []

    for index in range(14, len(train)):

        history = train[:index]

        target_date = (
            pd.Timestamp("2026-01-01")
            + pd.Timedelta(days=index)
        )

        features = create_features(
            history,
            target_date
        )

        if features is None:
            continue

        feature_rows.append(features)

        target_values.append(
            train[index]
        )

    if len(feature_rows) < 10:
        return None

    X_train = pd.DataFrame(
        feature_rows
    )

    y_train = np.asarray(
        target_values
    )

    if np.std(y_train) < 0.0001:
        return None

    model = LGBMRegressor(
        n_estimators=100,
        learning_rate=0.05,
        max_depth=4,
        num_leaves=15,
        min_child_samples=5,
        subsample=0.9,
        colsample_bytree=0.9,
        random_state=42,
        verbosity=-1
    )

    model.fit(
        X_train,
        y_train
    )

    return model


# ============================================================
# LIGHTGBM RECURSIVE FORECAST
# ============================================================

def lightgbm_forecast(
    model,
    history,
    horizon,
    start_date
):

    if model is None:
        return None

    history_values = list(
        np.asarray(history, dtype=float)
    )

    predictions = []

    for step in range(horizon):

        target_date = (
            pd.Timestamp(start_date)
            + pd.Timedelta(days=step)
        )

        features = create_features(
            history_values,
            target_date
        )

        if features is None:
            return None

        X = pd.DataFrame(
            [features]
        )

        prediction = float(
            model.predict(X)[0]
        )

        prediction = max(
            0,
            prediction
        )

        predictions.append(
            prediction
        )

        # Use the predicted value for the next day.
        history_values.append(
            prediction
        )

    return np.asarray(
        predictions
    )


# ============================================================
# MODEL EVALUATION
# ============================================================

def calculate_metrics(actual, predicted):

    actual = np.asarray(
        actual,
        dtype=float
    )

    predicted = np.asarray(
        predicted,
        dtype=float
    )

    predicted = np.maximum(
        predicted,
        0
    )

    mae = mean_absolute_error(
        actual,
        predicted
    )

    rmse = np.sqrt(
        mean_squared_error(
            actual,
            predicted
        )
    )

    # MAPE is not meaningful when actual demand is zero.
    nonzero_mask = actual != 0

    if np.any(nonzero_mask):

        mape = np.mean(
            np.abs(
                (
                    actual[nonzero_mask]
                    - predicted[nonzero_mask]
                )
                / actual[nonzero_mask]
            )
        ) * 100

    else:
        mape = np.nan

    return {
        "MAE": round(float(mae), 3),
        "RMSE": round(float(rmse), 3),
        "MAPE": (
            round(float(mape), 2)
            if np.isfinite(mape)
            else np.nan
        )
    }


# ============================================================
# VALIDATION FORECASTS
# ============================================================

def evaluate_models(train, validation, validation_start):

    results = {}

    # Model 1: Moving Average
    predictions = moving_average_forecast(
        train,
        len(validation)
    )

    results["MOVING_AVERAGE"] = (
        predictions,
        calculate_metrics(
            validation,
            predictions
        )
    )

    # Model 2: Holt-Winters
    predictions = holt_winters_forecast(
        train,
        len(validation)
    )

    results["HOLT_WINTERS"] = (
        predictions,
        calculate_metrics(
            validation,
            predictions
        )
    )

    # Model 3: LightGBM
    lightgbm_model = train_lightgbm_model(
        train
    )

    if lightgbm_model is not None:

        predictions = lightgbm_forecast(
            lightgbm_model,
            train,
            len(validation),
            validation_start
        )

        if predictions is not None:

            results["LIGHTGBM"] = (
                predictions,
                calculate_metrics(
                    validation,
                    predictions
                )
            )

    return results


# ============================================================
# SELECT BEST MODEL
# ============================================================

def select_best_model(results):

    if not results:
        return "MOVING_AVERAGE"

    best_model = min(
        results.items(),
        key=lambda item: item[1][1]["MAE"]
    )

    return best_model[0]


# ============================================================
# GENERATE FUTURE FORECAST
# ============================================================

def generate_future_forecast(
    model_name,
    train,
    forecast_start,
    horizon
):

    if model_name == "MOVING_AVERAGE":

        return moving_average_forecast(
            train,
            horizon
        )

    elif model_name == "HOLT_WINTERS":

        return holt_winters_forecast(
            train,
            horizon
        )

    elif model_name == "LIGHTGBM":

        model = train_lightgbm_model(
            train
        )

        predictions = lightgbm_forecast(
            model,
            train,
            horizon,
            forecast_start
        )

        if predictions is not None:
            return predictions

    # Safe fallback.
    return moving_average_forecast(
        train,
        horizon
    )


# ============================================================
# PROCESS ONE FACILITY-MEDICINE PAIR
# ============================================================

def process_facility_medicine(
    facility_id,
    medicine_id,
    group
):

    daily = prepare_daily_series(
        group
    )

    if len(daily) < 35:

        return [], [], None

    # Last 14 days are reserved for validation.
    train = daily.iloc[
        :-VALIDATION_DAYS
    ].values

    validation = daily.iloc[
        -VALIDATION_DAYS:
    ].values

    validation_start = daily.index[
        -VALIDATION_DAYS
    ]

    forecast_start = (
        daily.index[-1]
        + pd.Timedelta(days=1)
    )

    # Evaluate the candidate models.
    model_results = evaluate_models(
        train,
        validation,
        validation_start
    )

    best_model = select_best_model(
        model_results
    )

    # Store comparison metrics.
    comparison_rows = []

    for model_name, result in model_results.items():

        metrics = result[1]

        comparison_rows.append({

            "facility_id": facility_id,

            "medicine_id": medicine_id,

            "model_name": model_name,

            "mae": metrics["MAE"],

            "rmse": metrics["RMSE"],

            "mape": metrics["MAPE"],

            "selected_model": (
                model_name == best_model
            )

        })

    # Retrain and forecast using all available history.
    full_history = daily.values

    future_predictions = generate_future_forecast(
        best_model,
        full_history,
        forecast_start,
        FORECAST_HORIZON
    )

    forecast_rows = []

    for index, prediction in enumerate(
        future_predictions
    ):

        forecast_date = (
            forecast_start
            + pd.Timedelta(days=index)
        )

        forecast_rows.append({

            "facility_id": facility_id,

            "medicine_id": medicine_id,

            "forecast_date": forecast_date.date(),

            "predicted_demand": round(
                float(max(0, prediction)),
                2
            ),

            "model_used": best_model,

            "forecast_horizon_day": index + 1,

            "data_type": "SIMULATED_HISTORY"

        })

    return (
        forecast_rows,
        comparison_rows,
        best_model
    )


# ============================================================
# MAIN FORECASTING ENGINE
# ============================================================

def run_forecasting_engine():

    print("\n")
    print("=" * 65)
    print("       MEDIRAKSHA AI - DEMAND FORECASTING ENGINE")
    print("=" * 65)

    print("\nStarting forecasting engine...")

    df = load_consumption_data()

    forecast_records = []

    comparison_records = []

    selected_models = {}

    grouped = df.groupby(
        ["facility_id", "medicine_id"]
    )

    total_groups = len(grouped)

    print(
        f"\nFacility-medicine combinations: {total_groups}"
    )

    print(
        "\nTraining and evaluating forecasting models..."
    )

    for index, (
        (facility_id, medicine_id),
        group
    ) in enumerate(grouped, start=1):

        forecasts, comparisons, best_model = (
            process_facility_medicine(
                facility_id,
                medicine_id,
                group
            )
        )

        forecast_records.extend(
            forecasts
        )

        comparison_records.extend(
            comparisons
        )

        if best_model:

            selected_models[best_model] = (
                selected_models.get(
                    best_model,
                    0
                ) + 1
            )

        if index % 20 == 0:

            print(
                f"Processed {index}/{total_groups} combinations..."
            )

    if not forecast_records:

        raise RuntimeError(
            "No forecasts were generated. Check the consumption dataset."
        )

    forecasts_df = pd.DataFrame(
        forecast_records
    )

    comparisons_df = pd.DataFrame(
        comparison_records
    )

    # Save outputs.
    forecasts_df.to_csv(
        FORECAST_OUTPUT_FILE,
        index=False
    )

    comparisons_df.to_csv(
        MODEL_OUTPUT_FILE,
        index=False
    )

    # ========================================================
    # SUMMARY
    # ========================================================

    print("\n")
    print("=" * 65)
    print("             FORECASTING SUMMARY")
    print("=" * 65)

    print(
        "\nFacility-medicine combinations processed:",
        total_groups
    )

    print(
        "Total daily forecasts generated:",
        len(forecasts_df)
    )

    print(
        "Forecast horizon:",
        FORECAST_HORIZON,
        "days"
    )

    print("\nSelected model distribution:")

    for model_name, count in selected_models.items():

        print(
            f"{model_name}: {count}"
        )

    print("\nModel validation summary:")

    if not comparisons_df.empty:

        summary = (
            comparisons_df.groupby("model_name")
            .agg(
                average_mae=("mae", "mean"),
                average_rmse=("rmse", "mean")
            )
            .round(3)
        )

        print(summary)

    print("\nSample forecasts:")

    sample = forecasts_df.head(10)

    print(
        sample[
            [
                "facility_id",
                "medicine_id",
                "forecast_date",
                "predicted_demand",
                "model_used"
            ]
        ].to_string(index=False)
    )

    print("\nOutput files:")

    print(FORECAST_OUTPUT_FILE)

    print(MODEL_OUTPUT_FILE)

    print("\nForecasting engine completed successfully!")

    print("=" * 65)


# ============================================================
# EXECUTION
# ============================================================

if __name__ == "__main__":

    run_forecasting_engine()