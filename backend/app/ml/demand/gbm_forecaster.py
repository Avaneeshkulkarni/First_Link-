"""XGBoost / LightGBM demand forecaster with MLflow experiment tracking."""

import logging
import uuid
import numpy as np
from sklearn.metrics import mean_absolute_error, mean_squared_error
from sklearn.model_selection import train_test_split

from app.core.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

CATEGORY_ENCODING = {
    "water": 0,
    "food_kit": 1,
    "medicine": 2,
    "medical_supply": 3,
    "shelter": 4,
    "other": 5,
}


def _generate_training_corpus(seed: int = 42, n_samples: int = 600):
    """Generate structured synthetic relief-demand training corpus for model fitting."""
    rng = np.random.default_rng(seed)
    affected = rng.integers(500, 350000, size=n_samples)
    high_risk = (affected * rng.uniform(0.08, 0.35, size=n_samples)).astype(int)
    severity_mult = rng.choice([0.6, 1.0, 1.35, 1.75], size=n_samples)
    horizon = rng.integers(1, 7, size=n_samples)
    cat_idx = rng.integers(0, 5, size=n_samples)

    rates = np.array([0.15, 0.05, 0.08, 0.02, 0.25])
    base = np.where(
        cat_idx == 4,
        high_risk * rates[cat_idx] * severity_mult,
        affected * rates[cat_idx] * horizon * severity_mult,
    )
    noise = rng.normal(1.0, 0.08, size=n_samples)
    y = np.maximum(np.round(base * noise), 0)
    X = np.column_stack([affected, high_risk, severity_mult, horizon, cat_idx])
    return X, y


class GBMDemandForecaster:
    def __init__(self, model_type: str = "xgboost") -> None:
        self.model_type = model_type
        self.model = None
        self.metrics: dict = {}
        self.run_id: str = f"{model_type}-{uuid.uuid4().hex[:8]}"

    def train_and_evaluate(self) -> dict:
        X, y = _generate_training_corpus()
        X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

        if self.model_type == "lightgbm":
            from lightgbm import LGBMRegressor

            self.model = LGBMRegressor(
                n_estimators=120, learning_rate=0.08, max_depth=5, random_state=42, verbose=-1
            )
        else:
            from xgboost import XGBRegressor

            self.model = XGBRegressor(
                n_estimators=120, learning_rate=0.08, max_depth=5, random_state=42
            )

        self.model.fit(X_train, y_train)
        preds = np.maximum(self.model.predict(X_test), 0)
        mae = float(mean_absolute_error(y_test, preds))
        rmse = float(np.sqrt(mean_squared_error(y_test, preds)))

        self.metrics = {
            "model_type": self.model_type,
            "mae": round(mae, 2),
            "rmse": round(rmse, 2),
            "training_samples": len(X_train),
            "test_samples": len(X_test),
            "data_origin": "synthetic_training_corpus",
        }
        self._log_mlflow()
        return self.metrics

    def _log_mlflow(self) -> None:
        try:
            import mlflow

            mlflow.set_tracking_uri("file:./mlruns")
            mlflow.set_experiment("disastermind-demand-forecasting")
            with mlflow.start_run(run_name=self.run_id) as run:
                mlflow.log_params({"model_type": self.model_type, "n_estimators": 120})
                mlflow.log_metrics({"mae": self.metrics["mae"], "rmse": self.metrics["rmse"]})
                self.run_id = run.info.run_id
        except Exception as exc:
            logger.warning("MLflow logging skipped: %s", exc)

    def predict(
        self,
        affected_population: int,
        high_risk_population: int,
        severity_multiplier: float,
        horizon_days: int,
        category: str,
    ) -> tuple[int, int, int]:
        if self.model is None:
            self.train_and_evaluate()
        cat_code = CATEGORY_ENCODING.get(category, 5)
        X_in = np.array([[affected_population, high_risk_population, severity_multiplier, horizon_days, cat_code]])
        pred = max(int(round(float(self.model.predict(X_in)[0]))), 0)
        low = max(int(round(pred * 0.85)), 0)
        high = int(round(pred * 1.18))
        return pred, low, high
