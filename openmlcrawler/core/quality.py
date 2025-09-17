"""
Data Quality & Validation Module for openmlcrawler.

Provides automated data quality scoring, validation checks, and trust metrics.
"""

import pandas as pd
import numpy as np
from typing import Dict, Any, List, Optional, Union, Tuple
from datetime import datetime, timedelta
import logging
import re
from collections import Counter
import json

logger = logging.getLogger(__name__)

class DataQualityChecker:
    """Comprehensive data quality assessment and validation."""

    def __init__(self, df: pd.DataFrame, metadata: Optional[Dict[str, Any]] = None):
        self.df = df.copy()
        self.metadata = metadata or {}
        self.quality_scores = {}
        self.validation_results = {}
        self.trust_score = 0.0

    def run_full_quality_check(self) -> Dict[str, Any]:
        """
        Run comprehensive data quality assessment.

        Returns:
            Complete quality report
        """
        logger.info("Running full data quality assessment...")

        # Basic metrics
        self._calculate_basic_metrics()

        # Missing data analysis
        self._analyze_missing_data()

        # Duplicate analysis
        self._analyze_duplicates()

        # Outlier detection
        self._detect_outliers()

        # Data type consistency
        self._check_data_types()

        # Value range validation
        self._validate_value_ranges()

        # Text quality (if applicable)
        self._analyze_text_quality()

        # Calculate overall trust score
        self._calculate_trust_score()

        return {
            'quality_scores': self.quality_scores,
            'validation_results': self.validation_results,
            'trust_score': self.trust_score,
            'recommendations': self._generate_recommendations(),
            'timestamp': datetime.now().isoformat()
        }

    def _calculate_basic_metrics(self):
        """Calculate basic dataset metrics."""
        self.quality_scores['basic'] = {
            'total_rows': len(self.df),
            'total_columns': len(self.df.columns),
            'total_cells': len(self.df) * len(self.df.columns),
            'memory_usage_mb': self.df.memory_usage(deep=True).sum() / 1024 / 1024,
            'estimated_file_size_mb': self._estimate_file_size()
        }

    def _estimate_file_size(self) -> float:
        """Estimate file size in MB."""
        # Rough estimation based on data types
        size_estimate = 0
        for col in self.df.columns:
            if self.df[col].dtype == 'object':
                # Estimate string size
                avg_str_len = self.df[col].dropna().astype(str).str.len().mean()
                size_estimate += len(self.df) * (avg_str_len if not np.isnan(avg_str_len) else 10)
            elif self.df[col].dtype in ['int64', 'float64']:
                size_estimate += len(self.df) * 8
            else:
                size_estimate += len(self.df) * 4

        return size_estimate / 1024 / 1024

    def _analyze_missing_data(self):
        """Analyze missing data patterns."""
        missing_counts = self.df.isnull().sum()
        missing_percentages = (missing_counts / len(self.df)) * 100

        self.quality_scores['missing_data'] = {
            'total_missing_cells': missing_counts.sum(),
            'missing_percentage': (missing_counts.sum() / (len(self.df) * len(self.df.columns))) * 100,
            'columns_with_missing': (missing_counts > 0).sum(),
            'missing_by_column': missing_percentages.to_dict(),
            'rows_with_missing': (self.df.isnull().any(axis=1)).sum(),
            'rows_missing_percentage': ((self.df.isnull().any(axis=1)).sum() / len(self.df)) * 100
        }

        # Flag problematic columns
        problematic_cols = missing_percentages[missing_percentages > 50].index.tolist()
        if problematic_cols:
            self.validation_results['missing_data'] = {
                'status': 'warning',
                'message': f"High missing data in columns: {problematic_cols}",
                'severity': 'high' if any(missing_percentages > 80) else 'medium'
            }

    def _analyze_duplicates(self):
        """Analyze duplicate data."""
        # Row duplicates
        duplicate_rows = self.df.duplicated().sum()
        duplicate_percentage = (duplicate_rows / len(self.df)) * 100

        # Near-duplicates (for text columns)
        near_duplicates = self._find_near_duplicates()

        self.quality_scores['duplicates'] = {
            'exact_duplicate_rows': duplicate_rows,
            'duplicate_percentage': duplicate_percentage,
            'near_duplicates': near_duplicates
        }

        if duplicate_percentage > 10:
            self.validation_results['duplicates'] = {
                'status': 'warning',
                'message': f"High duplicate rate: {duplicate_percentage:.1f}%",
                'severity': 'medium'
            }

    def _find_near_duplicates(self) -> Dict[str, Any]:
        """Find near-duplicate entries in text columns."""
        text_cols = self.df.select_dtypes(include=['object', 'string']).columns
        near_dup_info = {}

        for col in text_cols:
            if self.df[col].dtype == 'object':
                # Simple fuzzy matching for short texts
                values = self.df[col].dropna().astype(str).str.lower().str.strip()
                if len(values) > 1000:  # Only check large datasets
                    # Count frequency of similar strings
                    counter = Counter(values)
                    # Find values that appear multiple times
                    frequent = {k: v for k, v in counter.items() if v > 1}
                    if frequent:
                        near_dup_info[col] = frequent

        return near_dup_info

    def _detect_outliers(self):
        """Detect outliers in numeric columns."""
        numeric_cols = self.df.select_dtypes(include=[np.number]).columns
        outlier_info = {}

        for col in numeric_cols:
            # IQR method
            Q1 = self.df[col].quantile(0.25)
            Q3 = self.df[col].quantile(0.75)
            IQR = Q3 - Q1

            lower_bound = Q1 - 1.5 * IQR
            upper_bound = Q3 + 1.5 * IQR

            outliers = ((self.df[col] < lower_bound) | (self.df[col] > upper_bound))
            outlier_count = outliers.sum()
            outlier_percentage = (outlier_count / len(self.df)) * 100

            outlier_info[col] = {
                'outlier_count': outlier_count,
                'outlier_percentage': outlier_percentage,
                'lower_bound': lower_bound,
                'upper_bound': upper_bound,
                'min_value': self.df[col].min(),
                'max_value': self.df[col].max()
            }

        self.quality_scores['outliers'] = outlier_info

        # Flag columns with high outlier rates
        high_outlier_cols = [col for col, info in outlier_info.items()
                           if info['outlier_percentage'] > 5]
        if high_outlier_cols:
            self.validation_results['outliers'] = {
                'status': 'info',
                'message': f"Potential outliers detected in: {high_outlier_cols}",
                'severity': 'low'
            }

    def _check_data_types(self):
        """Check data type consistency and appropriateness."""
        type_info = {}

        for col in self.df.columns:
            series = self.df[col]
            dtype = series.dtype

            # Check if numeric columns have non-numeric values
            if dtype in ['int64', 'float64']:
                non_numeric = pd.to_numeric(series, errors='coerce').isnull().sum()
                type_info[col] = {
                    'current_type': str(dtype),
                    'non_numeric_count': non_numeric,
                    'consistency_score': 1 - (non_numeric / len(series))
                }
            else:
                type_info[col] = {
                    'current_type': str(dtype),
                    'unique_values': series.nunique(),
                    'consistency_score': 1.0
                }

        self.quality_scores['data_types'] = type_info

    def _validate_value_ranges(self):
        """Validate value ranges and business rules."""
        validation_issues = []

        for col in self.df.columns:
            series = self.df[col]

            # Numeric range checks
            if series.dtype in ['int64', 'float64']:
                if series.min() < 0 and col.lower() in ['age', 'count', 'quantity']:
                    if series.min() < -100:  # Allow small negative values
                        validation_issues.append({
                            'column': col,
                            'issue': 'negative_values',
                            'message': f"Unexpected negative values in {col}"
                        })

                # Check for unrealistic values
                if 'year' in col.lower():
                    invalid_years = series[(series < 1900) | (series > datetime.now().year + 10)]
                    if len(invalid_years) > 0:
                        validation_issues.append({
                            'column': col,
                            'issue': 'invalid_years',
                            'message': f"Invalid years found in {col}: {invalid_years.tolist()[:5]}"
                        })

        if validation_issues:
            self.validation_results['value_ranges'] = {
                'status': 'warning',
                'issues': validation_issues,
                'severity': 'medium'
            }

    def _analyze_text_quality(self):
        """Analyze text quality for text columns."""
        text_cols = self.df.select_dtypes(include=['object', 'string']).columns
        text_quality = {}

        for col in text_cols:
            if self.df[col].dtype == 'object':
                series = self.df[col].dropna().astype(str)

                if len(series) > 0:
                    text_lengths = series.str.len()
                    text_quality[col] = {
                        'avg_length': text_lengths.mean(),
                        'min_length': text_lengths.min(),
                        'max_length': text_lengths.max(),
                        'empty_strings': (series == '').sum(),
                        'whitespace_only': series.str.match(r'^\s*$').sum(),
                        'contains_html': series.str.contains(r'<[^>]+>').sum(),
                        'contains_urls': series.str.contains(r'http[s]?://').sum()
                    }

        if text_quality:
            self.quality_scores['text_quality'] = text_quality

    def _calculate_trust_score(self):
        """Calculate overall dataset trust score (0-100)."""
        scores = []

        # Missing data score (0-20 points)
        missing_pct = self.quality_scores['missing_data']['missing_percentage']
        missing_score = max(0, 20 - (missing_pct / 5))  # Lose 1 point per 5% missing
        scores.append(missing_score)

        # Duplicate score (0-15 points)
        dup_pct = self.quality_scores['duplicates']['duplicate_percentage']
        dup_score = max(0, 15 - (dup_pct * 1.5))  # Lose 1.5 points per 1% duplicates
        scores.append(dup_score)

        # Outlier score (0-15 points)
        outlier_cols = [col for col, info in self.quality_scores['outliers'].items()
                       if info['outlier_percentage'] > 5]
        outlier_penalty = len(outlier_cols) * 3
        outlier_score = max(0, 15 - outlier_penalty)
        scores.append(outlier_score)

        # Data type consistency (0-20 points)
        type_scores = [info['consistency_score'] for info in self.quality_scores['data_types'].values()]
        avg_type_score = np.mean(type_scores) if type_scores else 1.0
        type_consistency_score = avg_type_score * 20
        scores.append(type_consistency_score)

        # Metadata completeness (0-15 points)
        metadata_score = min(15, len(self.metadata) * 3)
        scores.append(metadata_score)

        # Freshness score (0-15 points) - based on metadata
        freshness_score = 10  # Default
        if 'last_updated' in self.metadata:
            try:
                last_update = pd.to_datetime(self.metadata['last_updated'])
                days_old = (datetime.now() - last_update).days
                freshness_score = max(0, 15 - (days_old / 30))  # Lose 1 point per month
            except:
                pass
        scores.append(freshness_score)

        self.trust_score = min(100, sum(scores))

    def _generate_recommendations(self) -> List[str]:
        """Generate improvement recommendations."""
        recommendations = []

        # Missing data recommendations
        missing_pct = self.quality_scores['missing_data']['missing_percentage']
        if missing_pct > 20:
            recommendations.append("Consider imputation strategies for missing data")
        elif missing_pct > 5:
            recommendations.append("Review columns with missing data for data collection improvements")

        # Duplicate recommendations
        dup_pct = self.quality_scores['duplicates']['duplicate_percentage']
        if dup_pct > 5:
            recommendations.append("Implement deduplication logic in data pipeline")

        # Outlier recommendations
        outlier_cols = [col for col, info in self.quality_scores['outliers'].items()
                       if info['outlier_percentage'] > 10]
        if outlier_cols:
            recommendations.append(f"Review outlier handling for columns: {outlier_cols}")

        # Data type recommendations
        inconsistent_cols = [col for col, info in self.quality_scores['data_types'].items()
                           if info['consistency_score'] < 0.9]
        if inconsistent_cols:
            recommendations.append(f"Review data types for columns: {inconsistent_cols}")

        if not recommendations:
            recommendations.append("Dataset quality looks good!")

        return recommendations

def check_data_quality(df: pd.DataFrame, metadata: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    Convenience function for data quality checking.

    Args:
        df: DataFrame to check
        metadata: Optional metadata dictionary

    Returns:
        Quality assessment results
    """
    checker = DataQualityChecker(df, metadata)
    return checker.run_full_quality_check()

def validate_dataset_schema(df: pd.DataFrame, expected_schema: Dict[str, Any]) -> Dict[str, Any]:
    """
    Validate dataset against expected schema (Great Expectations style).

    Args:
        df: DataFrame to validate
        expected_schema: Expected schema definition

    Returns:
        Validation results
    """
    validation_results = {
        'passed': True,
        'failures': [],
        'warnings': []
    }

    # Check column presence
    expected_cols = set(expected_schema.get('columns', {}).keys())
    actual_cols = set(df.columns)

    missing_cols = expected_cols - actual_cols
    extra_cols = actual_cols - expected_cols

    if missing_cols:
        validation_results['passed'] = False
        validation_results['failures'].append(f"Missing columns: {missing_cols}")

    if extra_cols:
        validation_results['warnings'].append(f"Extra columns: {extra_cols}")

    # Check data types
    for col, expected_type in expected_schema.get('columns', {}).items():
        if col in df.columns:
            actual_type = str(df[col].dtype)
            if expected_type != actual_type:
                validation_results['warnings'].append(
                    f"Type mismatch for {col}: expected {expected_type}, got {actual_type}"
                )

    # Check value constraints
    for col, constraints in expected_schema.get('constraints', {}).items():
        if col in df.columns:
            series = df[col]

            if 'min' in constraints and series.min() < constraints['min']:
                validation_results['failures'].append(
                    f"{col} minimum violation: {series.min()} < {constraints['min']}"
                )

            if 'max' in constraints and series.max() > constraints['max']:
                validation_results['failures'].append(
                    f"{col} maximum violation: {series.max()} > {constraints['max']}"
                )

            if 'allowed_values' in constraints:
                invalid_values = set(series.dropna().unique()) - set(constraints['allowed_values'])
                if invalid_values:
                    validation_results['failures'].append(
                        f"{col} invalid values: {list(invalid_values)[:5]}"
                    )

    if validation_results['failures']:
        validation_results['passed'] = False

    return validation_results

# Alias for backward compatibility
assess_data_quality = check_data_quality