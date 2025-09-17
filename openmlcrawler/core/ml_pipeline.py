"""
ML Pipeline Integration Module for openmlcrawler.

Provides integration with ML pipelines, AutoML, and feature stores.
"""

import pandas as pd
import numpy as np
from typing import Dict, Any, List, Optional, Union, Callable, Tuple
import logging
from pathlib import Path
import json
import pickle
from datetime import datetime
import hashlib

# Optional ML library imports
try:
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import StandardScaler, OneHotEncoder
    from sklearn.compose import ColumnTransformer
    from sklearn.model_selection import train_test_split, cross_val_score
    from sklearn.metrics import classification_report, mean_squared_error
    SKLEARN_AVAILABLE = True
except ImportError:
    SKLEARN_AVAILABLE = False

try:
    import xgboost as xgb
    XGBOOST_AVAILABLE = True
except ImportError:
    XGBOOST_AVAILABLE = False

try:
    import lightgbm as lgb
    LIGHTGBM_AVAILABLE = True
except ImportError:
    LIGHTGBM_AVAILABLE = False

logger = logging.getLogger(__name__)

class MLDataPreparator:
    """ML-ready data preparation and preprocessing."""

    def __init__(self):
        if not SKLEARN_AVAILABLE:
            raise ImportError("scikit-learn not available. Install with: pip install scikit-learn")

        self.preprocessor = None
        self.feature_names = []
        self.target_column = None

    def prepare_for_ml(self,
                      df: pd.DataFrame,
                      target_column: str,
                      categorical_features: Optional[List[str]] = None,
                      numerical_features: Optional[List[str]] = None,
                      handle_missing: str = 'median') -> Tuple[pd.DataFrame, pd.Series]:
        """
        Prepare dataset for machine learning.

        Args:
            df: Input DataFrame
            target_column: Name of target column
            categorical_features: List of categorical feature columns
            numerical_features: List of numerical feature columns
            handle_missing: Strategy for handling missing values

        Returns:
            Tuple of (processed_features, target)
        """
        if target_column not in df.columns:
            raise ValueError(f"Target column '{target_column}' not found")

        # Separate features and target
        X = df.drop(columns=[target_column])
        y = df[target_column]

        # Auto-detect feature types if not provided
        if categorical_features is None and numerical_features is None:
            categorical_features = X.select_dtypes(include=['object', 'category']).columns.tolist()
            numerical_features = X.select_dtypes(include=[np.number]).columns.tolist()

        # Create preprocessing pipeline
        transformers = []

        if numerical_features:
            if handle_missing == 'median':
                num_transformer = StandardScaler()
            else:
                num_transformer = StandardScaler()

            transformers.append(('num', num_transformer, numerical_features))

        if categorical_features:
            cat_transformer = OneHotEncoder(handle_unknown='ignore', sparse=False)
            transformers.append(('cat', cat_transformer, categorical_features))

        if transformers:
            self.preprocessor = ColumnTransformer(transformers=transformers, remainder='drop')

            # Fit and transform
            X_processed = self.preprocessor.fit_transform(X)
            self.feature_names = self._get_feature_names(self.preprocessor, X)

            # Convert to DataFrame
            X_processed = pd.DataFrame(
                X_processed,
                columns=self.feature_names,
                index=X.index
            )
        else:
            X_processed = X.copy()
            self.feature_names = list(X.columns)

        self.target_column = target_column

        return X_processed, y

    def _get_feature_names(self, preprocessor: ColumnTransformer, X: pd.DataFrame) -> List[str]:
        """Get feature names after preprocessing."""
        feature_names = []

        for name, transformer, columns in preprocessor.transformers_:
            if hasattr(transformer, 'get_feature_names_out'):
                if name == 'cat':
                    names = transformer.get_feature_names_out(columns)
                else:
                    names = transformer.get_feature_names_out()
                feature_names.extend(names)
            else:
                feature_names.extend(columns)

        return feature_names

    def transform_new_data(self, df: pd.DataFrame) -> pd.DataFrame:
        """Transform new data using fitted preprocessor."""
        if self.preprocessor is None:
            raise ValueError("Preprocessor not fitted. Call prepare_for_ml first.")

        X_processed = self.preprocessor.transform(df)
        return pd.DataFrame(
            X_processed,
            columns=self.feature_names,
            index=df.index
        )

class AutoMLPipeline:
    """Automated ML pipeline for quick model training and evaluation."""

    def __init__(self,
                 task_type: str = 'auto',
                 max_models: int = 5,
                 cv_folds: int = 5):
        self.task_type = task_type
        self.max_models = max_models
        self.cv_folds = cv_folds
        self.models = {}
        self.best_model = None
        self.best_score = -np.inf

        if not SKLEARN_AVAILABLE:
            raise ImportError("scikit-learn required for AutoML functionality")

    def run_automl(self,
                  X: pd.DataFrame,
                  y: pd.Series,
                  test_size: float = 0.2) -> Dict[str, Any]:
        """
        Run automated ML pipeline.

        Args:
            X: Feature DataFrame
            y: Target series
            test_size: Test set proportion

        Returns:
            Dictionary with results and best model
        """
        # Split data
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=test_size, random_state=42
        )

        # Determine task type
        if self.task_type == 'auto':
            if y.dtype in ['int64', 'object', 'category']:
                unique_values = y.nunique()
                if unique_values == 2:
                    self.task_type = 'binary_classification'
                elif unique_values > 2 and unique_values < 20:
                    self.task_type = 'multiclass_classification'
                else:
                    self.task_type = 'regression'
            else:
                self.task_type = 'regression'

        # Train models
        results = self._train_models(X_train, y_train, X_test, y_test)

        return {
            'task_type': self.task_type,
            'best_model': self.best_model,
            'best_score': self.best_score,
            'model_results': results,
            'feature_importance': self._get_feature_importance(X_train)
        }

    def _train_models(self,
                     X_train: pd.DataFrame,
                     y_train: pd.Series,
                     X_test: pd.DataFrame,
                     y_test: pd.Series) -> Dict[str, Any]:
        """Train multiple models and select the best."""
        results = {}

        # Simple models to try
        models_to_try = [
            ('logistic_regression', self._create_logistic_regression()),
            ('random_forest', self._create_random_forest()),
            ('xgboost', self._create_xgboost()),
            ('lightgbm', self._create_lightgbm()),
        ]

        for model_name, model in models_to_try[:self.max_models]:
            try:
                # Train model
                model.fit(X_train, y_train)

                # Evaluate
                if self.task_type in ['binary_classification', 'multiclass_classification']:
                    y_pred = model.predict(X_test)
                    score = classification_report(y_test, y_pred, output_dict=True)
                    main_score = score['weighted avg']['f1-score']
                else:
                    y_pred = model.predict(X_test)
                    main_score = -mean_squared_error(y_test, y_pred)  # Negative for consistency

                results[model_name] = {
                    'score': main_score,
                    'model': model,
                    'predictions': y_pred
                }

                # Update best model
                if main_score > self.best_score:
                    self.best_score = main_score
                    self.best_model = model

                logger.info(f"Trained {model_name}: {main_score:.4f}")

            except Exception as e:
                logger.error(f"Failed to train {model_name}: {e}")
                results[model_name] = {'error': str(e)}

        return results

    def _create_logistic_regression(self):
        """Create logistic regression model."""
        from sklearn.linear_model import LogisticRegression
        return LogisticRegression(random_state=42, max_iter=1000)

    def _create_random_forest(self):
        """Create random forest model."""
        from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor

        if self.task_type in ['binary_classification', 'multiclass_classification']:
            return RandomForestClassifier(n_estimators=100, random_state=42)
        else:
            return RandomForestRegressor(n_estimators=100, random_state=42)

    def _create_xgboost(self):
        """Create XGBoost model."""
        if not XGBOOST_AVAILABLE:
            raise ImportError("XGBoost not available")

        if self.task_type in ['binary_classification', 'multiclass_classification']:
            return xgb.XGBClassifier(n_estimators=100, random_state=42)
        else:
            return xgb.XGBRegressor(n_estimators=100, random_state=42)

    def _create_lightgbm(self):
        """Create LightGBM model."""
        if not LIGHTGBM_AVAILABLE:
            raise ImportError("LightGBM not available")

        if self.task_type in ['binary_classification', 'multiclass_classification']:
            return lgb.LGBMClassifier(n_estimators=100, random_state=42)
        else:
            return lgb.LGBMRegressor(n_estimators=100, random_state=42)

    def _get_feature_importance(self, X: pd.DataFrame) -> Optional[pd.DataFrame]:
        """Get feature importance from best model."""
        if self.best_model is None or not hasattr(self.best_model, 'feature_importances_'):
            return None

        importance = self.best_model.feature_importances_
        return pd.DataFrame({
            'feature': X.columns,
            'importance': importance
        }).sort_values('importance', ascending=False)

class FeatureStoreManager:
    """Feature store for managing and serving ML features."""

    def __init__(self, store_path: str = './feature_store'):
        self.store_path = Path(store_path)
        self.store_path.mkdir(exist_ok=True)
        self.feature_metadata = {}

        # Load existing metadata
        self._load_metadata()

    def save_features(self,
                     features: pd.DataFrame,
                     feature_set_name: str,
                     metadata: Optional[Dict[str, Any]] = None) -> str:
        """
        Save feature set to store.

        Args:
            features: Feature DataFrame
            feature_set_name: Name of feature set
            metadata: Additional metadata

        Returns:
            Feature set ID
        """
        # Generate unique ID
        feature_hash = hashlib.md5(
            f"{feature_set_name}_{datetime.now().isoformat()}".encode()
        ).hexdigest()[:8]
        feature_id = f"{feature_set_name}_{feature_hash}"

        # Save features
        feature_path = self.store_path / f"{feature_id}.parquet"
        features.to_parquet(feature_path)

        # Save metadata
        feature_metadata = {
            'id': feature_id,
            'name': feature_set_name,
            'created_at': datetime.now().isoformat(),
            'shape': features.shape,
            'columns': list(features.columns),
            'dtypes': features.dtypes.astype(str).to_dict(),
            'metadata': metadata or {}
        }

        self.feature_metadata[feature_id] = feature_metadata
        self._save_metadata()

        logger.info(f"Saved feature set: {feature_id}")
        return feature_id

    def load_features(self, feature_id: str) -> pd.DataFrame:
        """Load feature set from store."""
        if feature_id not in self.feature_metadata:
            raise ValueError(f"Feature set {feature_id} not found")

        feature_path = self.store_path / f"{feature_id}.parquet"
        return pd.read_parquet(feature_path)

    def list_feature_sets(self) -> List[Dict[str, Any]]:
        """List all feature sets in store."""
        return list(self.feature_metadata.values())

    def search_features(self, query: str) -> List[Dict[str, Any]]:
        """Search feature sets by name or metadata."""
        query_lower = query.lower()
        results = []

        for metadata in self.feature_metadata.values():
            if (query_lower in metadata['name'].lower() or
                query_lower in ' '.join(metadata['columns']).lower()):
                results.append(metadata)

        return results

    def _save_metadata(self):
        """Save feature metadata to disk."""
        metadata_path = self.store_path / 'metadata.json'
        with open(metadata_path, 'w') as f:
            json.dump(self.feature_metadata, f, indent=2, default=str)

    def _load_metadata(self):
        """Load feature metadata from disk."""
        metadata_path = self.store_path / 'metadata.json'

        if metadata_path.exists():
            try:
                with open(metadata_path, 'r') as f:
                    self.feature_metadata = json.load(f)
            except Exception as e:
                logger.error(f"Error loading feature metadata: {e}")

class MLPipelineManager:
    """Manager for end-to-end ML pipelines."""

    def __init__(self):
        self.pipelines = {}
        self.pipeline_results = {}

    def create_pipeline(self,
                       name: str,
                       steps: List[Dict[str, Any]]) -> str:
        """
        Create a new ML pipeline.

        Args:
            name: Pipeline name
            steps: List of pipeline steps

        Returns:
            Pipeline ID
        """
        pipeline_id = f"pipeline_{name}_{hashlib.md5(name.encode()).hexdigest()[:8]}"

        self.pipelines[pipeline_id] = {
            'name': name,
            'steps': steps,
            'created_at': datetime.now().isoformat(),
            'status': 'created'
        }

        logger.info(f"Created pipeline: {pipeline_id}")
        return pipeline_id

    def run_pipeline(self,
                    pipeline_id: str,
                    input_data: pd.DataFrame,
                    **kwargs) -> Dict[str, Any]:
        """
        Run ML pipeline.

        Args:
            pipeline_id: Pipeline ID
            input_data: Input DataFrame
            **kwargs: Additional pipeline parameters

        Returns:
            Pipeline execution results
        """
        if pipeline_id not in self.pipelines:
            raise ValueError(f"Pipeline {pipeline_id} not found")

        pipeline = self.pipelines[pipeline_id]
        pipeline['status'] = 'running'

        results = {}
        current_data = input_data.copy()

        try:
            for step in pipeline['steps']:
                step_name = step['name']
                step_type = step['type']
                step_config = step.get('config', {})

                logger.info(f"Running step: {step_name}")

                if step_type == 'data_preparation':
                    preparator = MLDataPreparator()
                    current_data, target = preparator.prepare_for_ml(
                        current_data,
                        step_config.get('target_column', 'target')
                    )
                    results[step_name] = {'data': current_data, 'target': target}

                elif step_type == 'automl':
                    automl = AutoMLPipeline()
                    automl_result = automl.run_automl(
                        current_data,
                        results.get('data_preparation', {}).get('target'),
                        **step_config
                    )
                    results[step_name] = automl_result

                elif step_type == 'feature_store':
                    store_manager = FeatureStoreManager()
                    feature_id = store_manager.save_features(
                        current_data,
                        step_config.get('feature_set_name', 'pipeline_features')
                    )
                    results[step_name] = {'feature_id': feature_id}

                elif step_type == 'custom':
                    # Custom step - would need function registry
                    func_name = step_config.get('function')
                    if func_name in kwargs:
                        func = kwargs[func_name]
                        current_data = func(current_data, **step_config)
                        results[step_name] = {'data': current_data}
                    else:
                        raise ValueError(f"Custom function {func_name} not provided")

            pipeline['status'] = 'completed'
            self.pipeline_results[pipeline_id] = results

            return {
                'status': 'completed',
                'results': results,
                'pipeline': pipeline
            }

        except Exception as e:
            pipeline['status'] = 'failed'
            logger.error(f"Pipeline {pipeline_id} failed: {e}")

            return {
                'status': 'failed',
                'error': str(e),
                'pipeline': pipeline
            }

    def get_pipeline_status(self, pipeline_id: str) -> Dict[str, Any]:
        """Get pipeline execution status."""
        if pipeline_id not in self.pipelines:
            raise ValueError(f"Pipeline {pipeline_id} not found")

        return {
            'pipeline': self.pipelines[pipeline_id],
            'results': self.pipeline_results.get(pipeline_id, {})
        }

# Convenience functions
def create_ml_preparator() -> MLDataPreparator:
    """Create ML data preparator instance."""
    return MLDataPreparator()

def create_automl_pipeline(task_type: str = 'auto') -> AutoMLPipeline:
    """Create AutoML pipeline instance."""
    return AutoMLPipeline(task_type=task_type)

def create_feature_store(store_path: str = './feature_store') -> FeatureStoreManager:
    """Create feature store manager instance."""
    return FeatureStoreManager(store_path)

def create_ml_pipeline_manager() -> MLPipelineManager:
    """Create ML pipeline manager instance."""
    return MLPipelineManager()

def prepare_dataset_for_ml(df: pd.DataFrame,
                          target_column: str,
                          **kwargs) -> Tuple[pd.DataFrame, pd.Series]:
    """
    Convenience function for ML data preparation.

    Args:
        df: Input DataFrame
        target_column: Target column name
        **kwargs: Additional preparation parameters

    Returns:
        Tuple of (processed_features, target)
    """
    preparator = MLDataPreparator()
    return preparator.prepare_for_ml(df, target_column, **kwargs)