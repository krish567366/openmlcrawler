"""
Data cleaning utilities for openmlcrawler.
"""

import pandas as pd
import numpy as np
from typing import List, Dict, Any, Optional, Union
import logging
from datetime import datetime
import re

logger = logging.getLogger(__name__)

class DataCleaner:
    """Main data cleaning class."""

    def __init__(self, df: pd.DataFrame):
        self.df = df.copy()
        self.original_shape = df.shape

    def remove_duplicates(self, subset: Optional[List[str]] = None) -> 'DataCleaner':
        """Remove duplicate rows."""
        initial_count = len(self.df)
        self.df = self.df.drop_duplicates(subset=subset)
        removed = initial_count - len(self.df)
        logger.info(f"Removed {removed} duplicate rows")
        return self

    def handle_missing_values(self,
                            strategy: str = 'drop',
                            columns: Optional[List[str]] = None,
                            threshold: float = 0.5) -> 'DataCleaner':
        """
        Handle missing values.

        Args:
            strategy: 'drop', 'fill_mean', 'fill_median', 'fill_mode', 'fill_value'
            columns: Specific columns to handle (None for all)
            threshold: Threshold for dropping columns with high missing rate
        """
        target_cols = columns or self.df.columns

        for col in target_cols:
            if col not in self.df.columns:
                continue

            missing_rate = self.df[col].isnull().sum() / len(self.df)

            # Drop columns with high missing rate
            if missing_rate > threshold:
                self.df = self.df.drop(col, axis=1)
                logger.info(f"Dropped column '{col}' with {missing_rate:.2%} missing values")
                continue

            # Handle missing values based on strategy
            if strategy == 'drop':
                self.df = self.df.dropna(subset=[col])
            elif strategy == 'fill_mean' and self.df[col].dtype in ['int64', 'float64']:
                mean_val = self.df[col].mean()
                self.df[col] = self.df[col].fillna(mean_val)
            elif strategy == 'fill_median' and self.df[col].dtype in ['int64', 'float64']:
                median_val = self.df[col].median()
                self.df[col] = self.df[col].fillna(median_val)
            elif strategy == 'fill_mode':
                mode_val = self.df[col].mode()
                if not mode_val.empty:
                    self.df[col] = self.df[col].fillna(mode_val[0])
            elif strategy.startswith('fill_value:'):
                fill_val = strategy.split(':', 1)[1]
                self.df[col] = self.df[col].fillna(fill_val)

        return self

    def detect_anomalies(self,
                        method: str = 'iqr',
                        columns: Optional[List[str]] = None,
                        threshold: float = 1.5) -> 'DataCleaner':
        """
        Detect and handle anomalies/outliers.

        Args:
            method: 'iqr', 'zscore', 'isolation_forest'
            columns: Numeric columns to check
            threshold: Threshold for outlier detection
        """
        numeric_cols = columns or self.df.select_dtypes(include=[np.number]).columns

        for col in numeric_cols:
            if method == 'iqr':
                Q1 = self.df[col].quantile(0.25)
                Q3 = self.df[col].quantile(0.75)
                IQR = Q3 - Q1
                lower_bound = Q1 - threshold * IQR
                upper_bound = Q3 + threshold * IQR

                outliers = ((self.df[col] < lower_bound) | (self.df[col] > upper_bound))
                outlier_count = outliers.sum()

                if outlier_count > 0:
                    # Cap outliers
                    self.df[col] = np.clip(self.df[col], lower_bound, upper_bound)
                    logger.info(f"Capped {outlier_count} outliers in column '{col}'")

            elif method == 'zscore':
                z_scores = np.abs((self.df[col] - self.df[col].mean()) / self.df[col].std())
                outliers = z_scores > threshold
                outlier_count = outliers.sum()

                if outlier_count > 0:
                    self.df.loc[outliers, col] = self.df[col].median()
                    logger.info(f"Replaced {outlier_count} outliers in column '{col}' with median")

        return self

    def clean_text_columns(self,
                          columns: Optional[List[str]] = None,
                          lowercase: bool = True,
                          remove_punct: bool = True,
                          remove_stopwords: bool = False) -> 'DataCleaner':
        """
        Clean text columns.

        Args:
            columns: Text columns to clean
            lowercase: Convert to lowercase
            remove_punct: Remove punctuation
            remove_stopwords: Remove common stopwords
        """
        text_cols = columns or self.df.select_dtypes(include=['object', 'string']).columns

        for col in text_cols:
            if self.df[col].dtype == 'object':
                # Convert to string and clean
                self.df[col] = self.df[col].astype(str)

                if lowercase:
                    self.df[col] = self.df[col].str.lower()

                if remove_punct:
                    self.df[col] = self.df[col].str.replace(r'[^\w\s]', '', regex=True)

                if remove_stopwords:
                    # Simple stopwords list
                    stopwords = {'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for', 'of', 'with', 'by'}
                    self.df[col] = self.df[col].apply(
                        lambda x: ' '.join([word for word in x.split() if word not in stopwords])
                    )

                # Remove extra whitespace
                self.df[col] = self.df[col].str.strip()

        return self

    def detect_column_types(self) -> 'DataCleaner':
        """Auto-detect and convert column types."""
        for col in self.df.columns:
            # Try to detect datetime
            if self.df[col].dtype == 'object':
                try:
                    # Common date formats
                    date_formats = ['%Y-%m-%d', '%d/%m/%Y', '%m/%d/%Y', '%Y/%m/%d %H:%M:%S']
                    for fmt in date_formats:
                        try:
                            pd.to_datetime(self.df[col], format=fmt)
                            self.df[col] = pd.to_datetime(self.df[col], format=fmt)
                            logger.info(f"Converted column '{col}' to datetime")
                            break
                        except:
                            continue
                except:
                    pass

            # Try to convert to numeric
            if self.df[col].dtype == 'object':
                try:
                    # Check if it's numeric
                    numeric_series = pd.to_numeric(self.df[col], errors='coerce')
                    if numeric_series.notna().sum() / len(numeric_series) > 0.8:  # 80% success rate
                        self.df[col] = numeric_series
                        logger.info(f"Converted column '{col}' to numeric")
                except:
                    pass

            # Detect categorical
            if self.df[col].dtype == 'object':
                unique_ratio = self.df[col].nunique() / len(self.df)
                if unique_ratio < 0.05:  # Less than 5% unique values
                    self.df[col] = self.df[col].astype('category')
                    logger.info(f"Converted column '{col}' to categorical")

        return self

    def get_cleaned_data(self) -> pd.DataFrame:
        """Get the cleaned DataFrame."""
        return self.df

    def get_summary(self) -> Dict[str, Any]:
        """Get cleaning summary."""
        return {
            'original_shape': self.original_shape,
            'final_shape': self.df.shape,
            'columns_dropped': self.original_shape[1] - self.df.shape[1],
            'rows_removed': self.original_shape[0] - self.df.shape[0],
            'dtypes': self.df.dtypes.to_dict()
        }

def clean_dataset(df: pd.DataFrame, **kwargs) -> pd.DataFrame:
    """
    Convenience function to clean a dataset.

    Args:
        df: Input DataFrame
        **kwargs: Cleaning parameters

    Returns:
        Cleaned DataFrame
    """
    cleaner = DataCleaner(df)

    # Apply common cleaning steps
    cleaner.remove_duplicates()
    cleaner.handle_missing_values(**kwargs.get('missing_strategy', {}))
    cleaner.detect_anomalies(**kwargs.get('anomaly_detection', {}))
    cleaner.clean_text_columns(**kwargs.get('text_cleaning', {}))
    cleaner.detect_column_types()

    return cleaner.get_cleaned_data()