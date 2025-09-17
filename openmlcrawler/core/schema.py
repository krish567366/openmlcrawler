"""
Schema detection and ML dataset preparation.
"""

import pandas as pd
import numpy as np
from typing import Dict, Any, Optional, List, Tuple, Union
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder, StandardScaler
import logging

logger = logging.getLogger(__name__)

class SchemaDetector:
    """Detect dataset schema and prepare for ML."""

    def __init__(self, df: pd.DataFrame):
        self.df = df.copy()
        self.schema = {}
        self.features = []
        self.target = None

    def detect_schema(self,
                     target_column: Optional[str] = None,
                     exclude_columns: Optional[List[str]] = None) -> Dict[str, Any]:
        """
        Detect dataset schema.

        Args:
            target_column: Known target column
            exclude_columns: Columns to exclude from features

        Returns:
            Schema dictionary
        """
        exclude_cols = set(exclude_columns or [])
        if target_column:
            exclude_cols.add(target_column)

        # Detect feature types
        feature_info = {}
        for col in self.df.columns:
            if col in exclude_cols:
                continue

            col_info = self._analyze_column(col)
            feature_info[col] = col_info

        # Detect target if not specified
        if not target_column:
            target_column = self._detect_target_column(exclude_cols)

        self.features = [col for col in self.df.columns if col not in exclude_cols and col != target_column]
        self.target = target_column

        self.schema = {
            'features': self.features,
            'target': self.target,
            'feature_types': feature_info,
            'shape': self.df.shape,
            'dtypes': self.df.dtypes.to_dict()
        }

        return self.schema

    def _analyze_column(self, col: str) -> Dict[str, Any]:
        """Analyze a single column."""
        series = self.df[col]
        dtype = series.dtype

        info = {
            'dtype': str(dtype),
            'n_unique': series.nunique(),
            'n_missing': series.isnull().sum(),
            'missing_rate': series.isnull().sum() / len(series)
        }

        if dtype in ['int64', 'float64']:
            info.update({
                'type': 'numeric',
                'min': series.min(),
                'max': series.max(),
                'mean': series.mean(),
                'std': series.std()
            })
        elif dtype == 'object' or str(dtype).startswith('string'):
            # Check if it's categorical
            unique_ratio = series.nunique() / len(series)
            if unique_ratio < 0.05:  # Less than 5% unique
                info['type'] = 'categorical'
                info['categories'] = series.dropna().unique().tolist()
            else:
                info['type'] = 'text'
                info['avg_length'] = series.dropna().str.len().mean()
        elif str(dtype).startswith('datetime'):
            info['type'] = 'datetime'
            info['min_date'] = series.min()
            info['max_date'] = series.max()
        else:
            info['type'] = 'other'

        return info

    def _detect_target_column(self, exclude_cols: set) -> Optional[str]:
        """Try to detect target column automatically."""
        candidates = []

        for col in self.df.columns:
            if col in exclude_cols:
                continue

            series = self.df[col]
            dtype = series.dtype

            # Numeric columns with reasonable unique ratio
            if dtype in ['int64', 'float64']:
                unique_ratio = series.nunique() / len(series)
                if 0.01 < unique_ratio < 0.5:  # Between 1% and 50% unique
                    candidates.append((col, unique_ratio))

            # Binary categorical
            elif series.nunique() == 2:
                candidates.append((col, 0.5))  # High priority for binary

        if candidates:
            # Return column with lowest unique ratio (most predictive)
            return min(candidates, key=lambda x: x[1])[0]

        return None

    def prepare_for_ml(self,
                      target_column: Optional[str] = None,
                      test_size: float = 0.2,
                      val_size: float = 0.1,
                      random_state: int = 42,
                      normalize: bool = False,
                      encode_categorical: bool = True) -> Dict[str, Any]:
        """
        Prepare dataset for ML training.

        Args:
            target_column: Target column name
            test_size: Test set size
            val_size: Validation set size
            random_state: Random state for reproducibility
            normalize: Whether to normalize features
            encode_categorical: Whether to encode categorical features

        Returns:
            Dictionary with X, y, and splits
        """
        if not self.schema:
            self.detect_schema(target_column)

        if not self.target:
            raise ValueError("No target column detected or specified")

        # Prepare features
        X = self.df[self.features].copy()
        y = self.df[self.target].copy()

        # Handle categorical features
        if encode_categorical:
            X = self._encode_categorical_features(X)

        # Handle missing values
        X = X.fillna(X.mean(numeric_only=True))
        if y.isnull().any():
            if y.dtype in ['int64', 'float64']:
                y = y.fillna(y.mean())
            else:
                y = y.fillna(y.mode()[0] if not y.mode().empty else 'unknown')

        # Normalize if requested
        scaler = None
        if normalize:
            scaler = StandardScaler()
            numeric_cols = X.select_dtypes(include=[np.number]).columns
            if len(numeric_cols) > 0:
                X[numeric_cols] = scaler.fit_transform(X[numeric_cols])

        # Split data
        X_temp, X_test, y_temp, y_test = train_test_split(
            X, y, test_size=test_size, random_state=random_state, stratify=y if y.nunique() < 10 else None
        )

        val_ratio = val_size / (1 - test_size)
        X_train, X_val, y_train, y_val = train_test_split(
            X_temp, y_temp, test_size=val_ratio, random_state=random_state,
            stratify=y_temp if y_temp.nunique() < 10 else None
        )

        result = {
            'X': X,
            'y': y,
            'X_train': X_train,
            'X_val': X_val,
            'X_test': X_test,
            'y_train': y_train,
            'y_val': y_val,
            'y_test': y_test,
            'schema': self.schema,
            'scaler': scaler
        }

        logger.info(f"Prepared ML dataset: {X.shape[0]} samples, {X.shape[1]} features")
        logger.info(f"Train: {X_train.shape[0]}, Val: {X_val.shape[0]}, Test: {X_test.shape[0]}")

        return result

    def _encode_categorical_features(self, X: pd.DataFrame) -> pd.DataFrame:
        """Encode categorical features."""
        encoders = {}

        for col in X.columns:
            if X[col].dtype == 'object' or str(X[col].dtype).startswith('string'):
                unique_ratio = X[col].nunique() / len(X)
                if unique_ratio < 0.05:  # Treat as categorical
                    encoder = LabelEncoder()
                    # Handle NaN values
                    X[col] = X[col].fillna('__missing__')
                    X[col] = encoder.fit_transform(X[col].astype(str))
                    encoders[col] = encoder

        return X

def prepare_for_ml(df: pd.DataFrame, **kwargs) -> Dict[str, Any]:
    """
    Convenience function to prepare dataset for ML.

    Args:
        df: Input DataFrame
        **kwargs: Preparation parameters

    Returns:
        ML-ready dataset splits
    """
    detector = SchemaDetector(df)
    return detector.prepare_for_ml(**kwargs)

# Convenience function for backward compatibility
def detect_schema(df: pd.DataFrame, **kwargs) -> Dict[str, Any]:
    """
    Convenience function to detect dataset schema.

    Args:
        df: Input DataFrame
        **kwargs: Detection parameters

    Returns:
        Schema information
    """
    detector = SchemaDetector(df)
    return detector.detect_schema(**kwargs)