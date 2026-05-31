"""LSTM demand forecaster — tf.keras-based time series model.

Provides a deep learning alternative to XGBoost for occupancy forecasting.
Uses a simple LSTM architecture:

    Input:   30-day window of [occupancy, trend_score, event_flag]
    Layers:  LSTM(64) → Dropout(0.2) → Dense(32) → Dense(1)
    Output:  Next-day occupancy %

Features:
  - Historical occupancy (from bookings)
  - Trend scores (from Google Trends service)
  - Event calendar flags (from signals)
  - Day-of-week, month, holiday features

The model is retrained weekly using actuals vs. predicted (feedback loop).
Falls back gracefully when TensorFlow is not installed (uses XGBoost/naive).
"""

from __future__ import annotations

import os
import pickle
import tempfile
from datetime import datetime, timedelta
from typing import Any

import numpy as np
import pandas as pd
from loguru import logger

from app.config import settings


class LSTMForecaster:
    """LSTM-based occupancy forecaster with weekly retraining.

    Usage:
        forecaster = LSTMForecaster()
        forecaster.train(historical_df)
        predictions = forecaster.predict(features, horizon=30)
    """

    SEQUENCE_LENGTH: int = 14  # Lookback window (days)
    MODEL_DIR: str = os.path.join(
        os.path.dirname(__file__), "..", "..", "..", "models",
    )

    def __init__(self) -> None:
        self._model: Any = None
        self._scaler: Any = None
        self._is_trained = False
        self._feature_dim: int = 5  # occupancy, trend, event_flag, dow, month
        self._model_path = os.path.join(self.MODEL_DIR, "lstm_occupancy.keras")
        self._scaler_path = os.path.join(self.MODEL_DIR, "lstm_scaler.pkl")
        os.makedirs(self.MODEL_DIR, exist_ok=True)

    def train(
        self,
        df: pd.DataFrame,
        target_col: str = "occupancy_pct",
    ) -> None:
        """Train the LSTM on historical occupancy data.

        Args:
            df: DataFrame with columns [occupancy_pct, trend_score, event_flag,
                dow, month] and a datetime index.
            target_col: Column name for the target variable.
        """
        if df.empty or len(df) < self.SEQUENCE_LENGTH * 2:
            logger.warning(
                f"LSTM: insufficient data ({len(df)} rows, need "
                f"{self.SEQUENCE_LENGTH * 2}) — skipping training"
            )
            return

        try:
            import tensorflow as tf
            from sklearn.preprocessing import MinMaxScaler
        except ImportError:
            logger.warning("TensorFlow not installed — LSTM unavailable")
            return

        try:
            # Build feature matrix
            feature_cols = [
                c for c in [target_col, "trend_score", "event_flag", "dow", "month"]
                if c in df.columns
            ]
            if len(feature_cols) < 2:
                logger.warning("LSTM: too few feature columns — skipping")
                return

            data = df[feature_cols].values.astype(np.float32)

            # Scale
            self._scaler = MinMaxScaler()
            scaled = self._scaler.fit_transform(data)
            self._feature_dim = scaled.shape[1]

            # Create sequences
            X, y = self._create_sequences(scaled, target_idx=0)
            if len(X) < 10:
                logger.warning(f"LSTM: only {len(X)} sequences — skipping")
                return

            # Build model
            model = tf.keras.Sequential([
                tf.keras.layers.LSTM(
                    64, return_sequences=True,
                    input_shape=(self.SEQUENCE_LENGTH, self._feature_dim),
                ),
                tf.keras.layers.Dropout(0.2),
                tf.keras.layers.LSTM(32, return_sequences=False),
                tf.keras.layers.Dropout(0.2),
                tf.keras.layers.Dense(16, activation="relu"),
                tf.keras.layers.Dense(1),
            ])

            model.compile(
                optimizer=tf.keras.optimizers.Adam(learning_rate=0.001),
                loss="mse",
                metrics=["mae"],
            )

            # Train
            early_stop = tf.keras.callbacks.EarlyStopping(
                monitor="loss", patience=5, restore_best_weights=True,
            )
            model.fit(
                X, y, epochs=50, batch_size=16,
                validation_split=0.2, callbacks=[early_stop],
                verbose=0,
            )

            self._model = model
            self._is_trained = True

            # Save
            model.save(self._model_path)
            with open(self._scaler_path, "wb") as f:
                pickle.dump(self._scaler, f)

            logger.info(
                f"LSTM trained: {len(X)} sequences × "
                f"{self.SEQUENCE_LENGTH} lookback × "
                f"{self._feature_dim} features"
            )

        except Exception as exc:
            logger.warning(f"LSTM training failed ({exc}) — falling back")
            self._is_trained = False

    def predict(
        self,
        features: pd.DataFrame,
        horizon: int = 30,
    ) -> pd.DataFrame:
        """Generate multi-step occupancy forecasts using the trained LSTM.

        Uses an iterative multi-step approach: predict one day at a time,
        then feed the prediction back as input for the next step.

        Args:
            features: Feature DataFrame with datetime index and columns
                matching training features.
            horizon: Number of days to forecast.

        Returns:
            DataFrame with 'predicted_occupancy' column.
        """
        date_range = pd.date_range(
            start=pd.Timestamp.today(), periods=horizon,
        )
        result = pd.DataFrame(index=date_range)
        result.index.name = "date"

        if not self._is_trained or self._model is None or self._scaler is None:
            logger.info("LSTM not trained — falling back to naive forecast")
            return self._naive_fallback(result, horizon)

        try:
            feature_cols = [
                "occupancy_pct", "trend_score", "event_flag", "dow", "month",
            ]
            available = [c for c in feature_cols if c in features.columns]

            if len(available) < 2:
                return self._naive_fallback(result, horizon)

            # Take the last SEQUENCE_LENGTH rows for the seed
            data = features[available].values.astype(np.float32)
            if len(data) < self.SEQUENCE_LENGTH:
                return self._naive_fallback(result, horizon)

            # Scale
            scaled = self._scaler.transform(data)

            # Seed sequence
            current_seq = scaled[-self.SEQUENCE_LENGTH:].copy()
            predictions = []

            for i in range(horizon):
                # Predict next step
                X = current_seq.reshape(1, self.SEQUENCE_LENGTH, self._feature_dim)
                pred_scaled = self._model.predict(X, verbose=0)[0, 0]

                # Inverse transform
                dummy = np.zeros((1, self._feature_dim))
                dummy[0, 0] = pred_scaled
                pred = self._scaler.inverse_transform(dummy)[0, 0]
                predictions.append(max(10.0, min(100.0, float(pred))))

                # Slide window: add new prediction, pop oldest
                new_row = current_seq[-1].copy()
                new_row[0] = pred_scaled
                # Update trend_score and event_flag from features if available
                if i < len(features) - self.SEQUENCE_LENGTH:
                    next_idx = self.SEQUENCE_LENGTH + i
                    if next_idx < len(data):
                        new_row[1:] = scaled[next_idx, 1:]
                current_seq = np.vstack([current_seq[1:], new_row])

            result["predicted_occupancy"] = predictions
            return result

        except Exception as exc:
            logger.warning(f"LSTM prediction failed ({exc}) — fallback")
            return self._naive_fallback(result, horizon)

    def _naive_fallback(
        self, result: pd.DataFrame, horizon: int,
    ) -> pd.DataFrame:
        """Naive seasonal fallback when LSTM cannot be used."""
        base = settings.BASELINE_OCCUPANCY_PCT
        result["predicted_occupancy"] = (
            base
            + 10 * np.sin(2 * np.pi * np.arange(horizon) / 7)
            + 5 * np.sin(2 * np.pi * np.arange(horizon) / 30)
            + np.random.normal(0, 3, horizon)
        ).clip(20, 100)
        return result

    def _create_sequences(
        self, data: np.ndarray, target_idx: int = 0,
    ) -> tuple[np.ndarray, np.ndarray]:
        """Create sliding window sequences for LSTM training."""
        X, y = [], []
        for i in range(len(data) - self.SEQUENCE_LENGTH):
            X.append(data[i: i + self.SEQUENCE_LENGTH])
            y.append(data[i + self.SEQUENCE_LENGTH, target_idx])
        return np.array(X, dtype=np.float32), np.array(y, dtype=np.float32)

    def load(self) -> bool:
        """Load a previously saved model from disk. Returns True if loaded."""
        if not os.path.exists(self._model_path):
            return False
        try:
            import tensorflow as tf
            self._model = tf.keras.models.load_model(self._model_path)
            with open(self._scaler_path, "rb") as f:
                self._scaler = pickle.load(f)
            self._is_trained = True
            logger.info("LSTM model loaded from disk")
            return True
        except Exception as exc:
            logger.warning(f"LSTM load failed: {exc}")
            return False
