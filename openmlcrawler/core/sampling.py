"""
Active Learning & Sampling Module for openmlcrawler.

Provides intelligent data sampling and active learning capabilities for efficient dataset curation.
"""

import pandas as pd
import numpy as np
from typing import Dict, Any, List, Optional, Union, Tuple
import logging
from sklearn.cluster import KMeans, DBSCAN
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler, LabelEncoder
from sklearn.model_selection import train_test_split
from sklearn.metrics import pairwise_distances
from scipy.stats import entropy
import random
from collections import Counter

logger = logging.getLogger(__name__)

class IntelligentSampler:
    """Intelligent sampling strategies for dataset curation."""

    def __init__(self, random_state: int = 42):
        self.random_state = random_state
        np.random.seed(random_state)
        random.seed(random_state)

    def diversity_sampling(self,
                          df: pd.DataFrame,
                          sample_size: int,
                          features: Optional[List[str]] = None,
                          method: str = 'kmeans') -> pd.DataFrame:
        """
        Sample diverse data points using clustering-based methods.

        Args:
            df: Input DataFrame
            sample_size: Number of samples to select
            features: Features to use for diversity calculation
            method: Sampling method ('kmeans', 'dbscan', 'random')

        Returns:
            Sampled DataFrame
        """
        if len(df) <= sample_size:
            return df

        if features is None:
            # Use numeric columns by default
            features = df.select_dtypes(include=[np.number]).columns.tolist()

        if not features:
            # Fallback to random sampling if no numeric features
            return df.sample(n=sample_size, random_state=self.random_state)

        # Prepare feature matrix
        X = df[features].copy()
        X = X.fillna(X.mean())  # Handle missing values

        if method == 'kmeans':
            return self._kmeans_sampling(X, df, sample_size)
        elif method == 'dbscan':
            return self._dbscan_sampling(X, df, sample_size)
        elif method == 'random':
            return df.sample(n=sample_size, random_state=self.random_state)
        else:
            raise ValueError(f"Unknown sampling method: {method}")

    def _kmeans_sampling(self,
                        X: pd.DataFrame,
                        df: pd.DataFrame,
                        sample_size: int) -> pd.DataFrame:
        """Sample using K-means clustering for diversity."""
        # Scale features
        scaler = StandardScaler()
        X_scaled = scaler.fit_transform(X)

        # Determine optimal number of clusters
        n_clusters = min(sample_size // 10 + 1, len(X) // 10 + 1, 20)

        # Perform clustering
        kmeans = KMeans(n_clusters=n_clusters, random_state=self.random_state, n_init=10)
        clusters = kmeans.fit_predict(X_scaled)

        # Sample from each cluster
        sampled_indices = []
        samples_per_cluster = sample_size // n_clusters

        for cluster_id in range(n_clusters):
            cluster_indices = np.where(clusters == cluster_id)[0]

            if len(cluster_indices) > 0:
                # Sample from this cluster
                n_samples = min(samples_per_cluster, len(cluster_indices))
                sampled = np.random.choice(cluster_indices, size=n_samples, replace=False)
                sampled_indices.extend(sampled)

        # Add remaining samples if needed
        remaining = sample_size - len(sampled_indices)
        if remaining > 0:
            available_indices = set(range(len(df))) - set(sampled_indices)
            if available_indices:
                additional = np.random.choice(list(available_indices), size=remaining, replace=False)
                sampled_indices.extend(additional)

        return df.iloc[sampled_indices].copy()

    def _dbscan_sampling(self,
                        X: pd.DataFrame,
                        df: pd.DataFrame,
                        sample_size: int) -> pd.DataFrame:
        """Sample using DBSCAN clustering for density-based diversity."""
        # Scale features
        scaler = StandardScaler()
        X_scaled = scaler.fit_transform(X)

        # Perform DBSCAN clustering
        dbscan = DBSCAN(eps=0.5, min_samples=5, n_jobs=-1)
        clusters = dbscan.fit_predict(X_scaled)

        # Sample from each cluster (including noise points labeled as -1)
        sampled_indices = []
        unique_clusters = np.unique(clusters)
        samples_per_cluster = sample_size // len(unique_clusters)

        for cluster_id in unique_clusters:
            cluster_indices = np.where(clusters == cluster_id)[0]

            if len(cluster_indices) > 0:
                n_samples = min(samples_per_cluster, len(cluster_indices))
                sampled = np.random.choice(cluster_indices, size=n_samples, replace=False)
                sampled_indices.extend(sampled)

        # Fill remaining samples
        remaining = sample_size - len(sampled_indices)
        if remaining > 0:
            available_indices = set(range(len(df))) - set(sampled_indices)
            if available_indices:
                additional = np.random.choice(list(available_indices), size=remaining, replace=False)
                sampled_indices.extend(additional)

        return df.iloc[sampled_indices].copy()

    def uncertainty_sampling(self,
                            df: pd.DataFrame,
                            sample_size: int,
                            target_column: str,
                            method: str = 'entropy') -> pd.DataFrame:
        """
        Sample based on uncertainty of predictions (active learning approach).

        Args:
            df: Input DataFrame
            sample_size: Number of samples to select
            target_column: Target column for uncertainty calculation
            method: Uncertainty method ('entropy', 'margin', 'confidence')

        Returns:
            Sampled DataFrame with uncertainty scores
        """
        if target_column not in df.columns:
            raise ValueError(f"Target column '{target_column}' not found in DataFrame")

        if len(df) <= sample_size:
            return df

        # For demonstration, we'll use a simple uncertainty proxy
        # In practice, this would use model predictions
        uncertainty_scores = self._calculate_uncertainty_proxy(df, target_column, method)

        # Select samples with highest uncertainty
        top_uncertain_indices = np.argsort(uncertainty_scores)[-sample_size:]

        sampled_df = df.iloc[top_uncertain_indices].copy()
        sampled_df['_uncertainty_score'] = uncertainty_scores[top_uncertain_indices]

        return sampled_df

    def _calculate_uncertainty_proxy(self,
                                   df: pd.DataFrame,
                                   target_column: str,
                                   method: str) -> np.ndarray:
        """Calculate uncertainty proxy scores."""
        if df[target_column].dtype in ['int64', 'float64']:
            # For regression: use distance from mean
            mean_val = df[target_column].mean()
            scores = np.abs(df[target_column] - mean_val)
        else:
            # For classification: use inverse of class frequency
            value_counts = df[target_column].value_counts()
            total_samples = len(df)
            scores = df[target_column].map(lambda x: 1.0 / (value_counts[x] / total_samples))

        # Normalize scores
        if scores.max() > scores.min():
            scores = (scores - scores.min()) / (scores.max() - scores.min())

        return scores.values

    def representative_sampling(self,
                               df: pd.DataFrame,
                               sample_size: int,
                               strata_column: str) -> pd.DataFrame:
        """
        Sample to maintain class/label distribution (stratified sampling).

        Args:
            df: Input DataFrame
            sample_size: Number of samples to select
            strata_column: Column to stratify by

        Returns:
            Stratified sample DataFrame
        """
        if strata_column not in df.columns:
            raise ValueError(f"Strata column '{strata_column}' not found in DataFrame")

        # Calculate stratum sizes
        stratum_counts = df[strata_column].value_counts()
        total_samples = len(df)

        # Proportional allocation
        sampled_indices = []
        for stratum_value, count in stratum_counts.items():
            stratum_proportion = count / total_samples
            stratum_sample_size = int(np.round(sample_size * stratum_proportion))

            if stratum_sample_size > 0:
                stratum_indices = df[df[strata_column] == stratum_value].index
                if len(stratum_indices) > 0:
                    sampled = np.random.choice(
                        stratum_indices,
                        size=min(stratum_sample_size, len(stratum_indices)),
                        replace=False
                    )
                    sampled_indices.extend(sampled)

        # Fill remaining samples if needed
        remaining = sample_size - len(sampled_indices)
        if remaining > 0:
            available_indices = set(df.index) - set(sampled_indices)
            if available_indices:
                additional = np.random.choice(list(available_indices), size=remaining, replace=False)
                sampled_indices.extend(additional)

        return df.loc[sampled_indices].copy()

    def anomaly_sampling(self,
                        df: pd.DataFrame,
                        sample_size: int,
                        features: Optional[List[str]] = None,
                        contamination: float = 0.1) -> pd.DataFrame:
        """
        Sample anomalous/outlier data points.

        Args:
            df: Input DataFrame
            sample_size: Number of samples to select
            features: Features to use for anomaly detection
            contamination: Expected proportion of outliers

        Returns:
            Sampled DataFrame with anomaly scores
        """
        if features is None:
            features = df.select_dtypes(include=[np.number]).columns.tolist()

        if not features:
            raise ValueError("No numeric features available for anomaly detection")

        # Prepare feature matrix
        X = df[features].copy()
        X = X.fillna(X.mean())

        # Scale features
        scaler = StandardScaler()
        X_scaled = scaler.fit_transform(X)

        # Fit isolation forest
        iso_forest = IsolationForest(
            contamination=contamination,
            random_state=self.random_state,
            n_estimators=100
        )

        # Get anomaly scores (negative scores indicate anomalies)
        anomaly_scores = iso_forest.fit_predict(X_scaled)
        scores = iso_forest.score_samples(X_scaled)

        # Select most anomalous samples
        anomalous_indices = np.argsort(scores)[:sample_size]

        sampled_df = df.iloc[anomalous_indices].copy()
        sampled_df['_anomaly_score'] = scores[anomalous_indices]

        return sampled_df

class ActiveLearningManager:
    """Active learning manager for iterative dataset improvement."""

    def __init__(self, sampler: Optional[IntelligentSampler] = None):
        self.sampler = sampler or IntelligentSampler()
        self.learning_history = []

    def suggest_next_samples(self,
                           df: pd.DataFrame,
                           current_sample_size: int,
                           target_column: Optional[str] = None,
                           strategy: str = 'uncertainty') -> Tuple[pd.DataFrame, Dict[str, Any]]:
        """
        Suggest next samples for active learning.

        Args:
            df: Full dataset DataFrame
            current_sample_size: Current labeled sample size
            target_column: Target column for supervised learning
            strategy: Sampling strategy ('uncertainty', 'diversity', 'anomaly')

        Returns:
            Tuple of (suggested_samples, metadata)
        """
        batch_size = min(100, len(df) - current_sample_size)

        if strategy == 'uncertainty' and target_column:
            suggestions = self.sampler.uncertainty_sampling(
                df, batch_size, target_column
            )
        elif strategy == 'diversity':
            suggestions = self.sampler.diversity_sampling(df, batch_size)
        elif strategy == 'anomaly':
            suggestions = self.sampler.anomaly_sampling(df, batch_size)
        else:
            # Default to diversity sampling
            suggestions = self.sampler.diversity_sampling(df, batch_size)

        metadata = {
            'strategy': strategy,
            'batch_size': batch_size,
            'total_samples': len(df),
            'current_coverage': current_sample_size / len(df),
            'suggested_count': len(suggestions)
        }

        # Record in learning history
        self.learning_history.append({
            'timestamp': pd.Timestamp.now(),
            'strategy': strategy,
            'batch_size': batch_size,
            'metadata': metadata
        })

        return suggestions, metadata

    def get_learning_progress(self) -> pd.DataFrame:
        """Get learning progress history."""
        return pd.DataFrame(self.learning_history)

class DataQualitySampler:
    """Sampler focused on data quality improvement."""

    def __init__(self, sampler: Optional[IntelligentSampler] = None):
        self.sampler = sampler or IntelligentSampler()

    def sample_for_quality_improvement(self,
                                     df: pd.DataFrame,
                                     sample_size: int,
                                     quality_criteria: Optional[Dict[str, Any]] = None) -> pd.DataFrame:
        """
        Sample data points that would most improve overall quality.

        Args:
            df: Input DataFrame
            sample_size: Number of samples to select
            quality_criteria: Quality improvement criteria

        Returns:
            Sampled DataFrame
        """
        if quality_criteria is None:
            quality_criteria = {
                'focus_missing': True,
                'focus_outliers': True,
                'focus_duplicates': False
            }

        quality_scores = self._calculate_quality_improvement_potential(df, quality_criteria)

        # Select samples with highest quality improvement potential
        top_indices = np.argsort(quality_scores)[-sample_size:]

        sampled_df = df.iloc[top_indices].copy()
        sampled_df['_quality_score'] = quality_scores[top_indices]

        return sampled_df

    def _calculate_quality_improvement_potential(self,
                                               df: pd.DataFrame,
                                               criteria: Dict[str, Any]) -> np.ndarray:
        """Calculate quality improvement potential for each sample."""
        scores = np.zeros(len(df))

        if criteria.get('focus_missing', False):
            # Score based on missing value patterns
            missing_mask = df.isnull()
            missing_scores = missing_mask.sum(axis=1) / len(df.columns)
            scores += missing_scores * 0.4

        if criteria.get('focus_outliers', False):
            # Score based on outlier potential
            numeric_cols = df.select_dtypes(include=[np.number]).columns
            if len(numeric_cols) > 0:
                # Simple outlier detection using IQR
                for col in numeric_cols:
                    if df[col].isnull().sum() < len(df) * 0.5:  # Skip mostly missing columns
                        Q1 = df[col].quantile(0.25)
                        Q3 = df[col].quantile(0.75)
                        IQR = Q3 - Q1
                        outlier_mask = ((df[col] < (Q1 - 1.5 * IQR)) | (df[col] > (Q3 + 1.5 * IQR)))
                        scores += outlier_mask.astype(int) * 0.3

        if criteria.get('focus_duplicates', False):
            # Score based on duplicate detection
            duplicate_mask = df.duplicated(keep=False)
            scores += duplicate_mask.astype(int) * 0.3

        # Add small random component to break ties
        scores += np.random.random(len(df)) * 0.1

        return scores

# Convenience functions
def create_intelligent_sampler(random_state: int = 42) -> IntelligentSampler:
    """Create intelligent sampler instance."""
    return IntelligentSampler(random_state)

def create_active_learning_manager(sampler: Optional[IntelligentSampler] = None) -> ActiveLearningManager:
    """Create active learning manager instance."""
    return ActiveLearningManager(sampler)

def create_quality_sampler(sampler: Optional[IntelligentSampler] = None) -> DataQualitySampler:
    """Create data quality sampler instance."""
    return DataQualitySampler(sampler)

def smart_sample_dataset(df: pd.DataFrame,
                        sample_size: int,
                        strategy: str = 'diversity',
                        **kwargs) -> pd.DataFrame:
    """
    Convenience function for smart dataset sampling.

    Args:
        df: Input DataFrame
        sample_size: Number of samples to select
        strategy: Sampling strategy
        **kwargs: Additional parameters

    Returns:
        Sampled DataFrame
    """
    sampler = IntelligentSampler()

    if strategy == 'diversity':
        return sampler.diversity_sampling(df, sample_size, **kwargs)
    elif strategy == 'uncertainty' and 'target_column' in kwargs:
        return sampler.uncertainty_sampling(df, sample_size, **kwargs)
    elif strategy == 'representative' and 'strata_column' in kwargs:
        return sampler.representative_sampling(df, sample_size, **kwargs)
    elif strategy == 'anomaly':
        return sampler.anomaly_sampling(df, sample_size, **kwargs)
    else:
        return df.sample(n=min(sample_size, len(df)), random_state=42)