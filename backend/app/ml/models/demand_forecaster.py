"""DemandForecaster — ML model for occupancy prediction.

Uses XGBoost regression to forecast hotel occupancy based on
engineering features from signals, calendar, and historical data.
Falls back to a naive seasonal model when training data is limited.
"""

from typing import Any

import numpy as np
import pandas as pd
from loguru import logger
from sklearn.metrics import mean_absolute_error


class DemandForecaster:
    """Demand forecasting model for hotel occupancy prediction.

    Trains an XGBoost regressor on feature-engineered data and
    produces daily occupancy forecasts over a configurable horizon.
    """

    def __init__(self):
        self._model: Any = None
        self._is_trained = False
        self._feature_cols: list[str] = []

    def train(self, train_features: pd.DataFrame, target: pd.Series) -> None:
        """Train the forecasting model.

        Args:
            train_features: Feature matrix with shape (n_samples, n_features)
            target: Target occupancy percentages with shape (n_samples,)
        """
        if train_features.empty or target.empty:
            logger.warning("Empty training data — skipping model training")
            return

        try:
            import xgboost as xgb

            self._feature_cols = list(train_features.columns)
            X = train_features.values
            y = target.values

            self._model = xgb.XGBRegressor(
                n_estimators=200,
                max_depth=5,
                learning_rate=0.08,
                subsample=0.8,
                colsample_bytree=0.8,
                random_state=42,
                verbosity=0,
            )
            self._model.fit(X, y)
            self._is_trained = True

            # Log training performance
            y_pred = self._model.predict(X)
            mae = mean_absolute_error(y, y_pred)
            logger.info(f"DemandForecaster trained — MAE: {mae:.2f}% over {len(X)} samples")

        except Exception as e:
            logger.warning(f"XGBoost training failed ({e}) — using fallback")
            self._is_trained = False

    def predict(self, features: pd.DataFrame, horizon: int) -> pd.DataFrame:
        """Generate occupancy predictions over the forecast horizon.

        Args:
            features: Feature DataFrame with index as dates and feature columns
            horizon: Number of days to forecast ahead

        Returns:
            DataFrame with 'predicted_occupancy' column and date index
        """
        date_range = pd.date_range(start=pd.Timestamp.today(), periods=horizon)
        result = pd.DataFrame(index=date_range)
        result.index.name = "date"

        if self._is_trained and self._model is not None and not features.empty:
            try:
                # Align features to model's expected columns
                common_cols = [c for c in self._feature_cols if c in features.columns]
                if common_cols:
                    X = features[common_cols].values
                    preds = self._model.predict(X)
                    # Pad or trim to match horizon
                    if len(preds) >= horizon:
                        result["predicted_occupancy"] = preds[:horizon]
                    else:
                        result["predicted_occupancy"] = np.pad(
                            preds, (0, horizon - len(preds)),
                            mode="edge",
                        )
                    logger.info(f"ML forecast generated: {horizon} days")
                    return result
                else:
                    logger.warning("No common feature columns — using fallback")
            except Exception as e:
                logger.warning(f"ML prediction failed ({e}) — using fallback")

        # Fallback: naive seasonal forecast with sinusoidal baseline
        logger.info("Using naive seasonal fallback forecast")
        base_occupancy = 65.0  # Baseline from settings
        result["predicted_occupancy"] = base_occupancy + 10 * np.sin(
            2 * np.pi * np.arange(horizon) / 7  # Weekly pattern
        ) + 5 * np.sin(
            2 * np.pi * np.arange(horizon) / 30  # Monthly pattern
        ) + np.random.normal(0, 3, horizon)  # Noise

        # Clip to realistic range
        result["predicted_occupancy"] = result["predicted_occupancy"].clip(20, 100)

        return result
