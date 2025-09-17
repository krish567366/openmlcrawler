"""
Advanced ML Model Training Pipelines for OpenML Crawler
"""

import os
import json
import time
import logging
from typing import Dict, List, Any, Optional, Tuple, Union
from pathlib import Path
from datetime import datetime
import pickle
import joblib

import pandas as pd
import numpy as np
from sklearn.model_selection import (
    train_test_split, cross_val_score, GridSearchCV, RandomizedSearchCV,
    StratifiedKFold, TimeSeriesSplit
)
from sklearn.metrics import (
    accuracy_score, precision_score, recall_score, f1_score,
    mean_squared_error, mean_absolute_error, r2_score,
    classification_report, confusion_matrix, roc_auc_score
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler, MinMaxScaler, RobustScaler
from sklearn.preprocessing import LabelEncoder, OneHotEncoder
from sklearn.impute import SimpleImputer
from sklearn.feature_selection import SelectKBest, f_classif, f_regression, RFE
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.ensemble import GradientBoostingClassifier, GradientBoostingRegressor
from sklearn.linear_model import LogisticRegression, LinearRegression, Ridge, Lasso
from sklearn.svm import SVC, SVR
from sklearn.neighbors import KNeighborsClassifier, KNeighborsRegressor
from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor
from sklearn.naive_bayes import GaussianNB
import xgboost as xgb
import lightgbm as lgb

from ..core.quality import assess_data_quality
from ..core.schema import detect_schema, prepare_for_ml


logger = logging.getLogger(__name__)


class ModelTrainingPipeline:
    """Advanced ML model training pipeline with hyperparameter optimization"""

    def __init__(self, task_type: str = 'auto', random_state: int = 42):
        self.task_type = task_type  # 'classification', 'regression', or 'auto'
        self.random_state = random_state
        self.models = {}
        self.best_model = None
        self.best_params = {}
        self.feature_importance = {}
        self.training_history = []
        self.pipeline = None
        self.label_encoder = None

        # Setup preprocessing pipeline
        self._setup_preprocessing_pipeline()

    def _setup_preprocessing_pipeline(self):
        """Setup the preprocessing pipeline"""
        self.preprocessing_steps = [
            ('imputer', SimpleImputer(strategy='median')),
            ('scaler', StandardScaler()),
            ('feature_selection', SelectKBest(score_func=f_classif, k='all'))
        ]

    def _detect_task_type(self, y: pd.Series) -> str:
        """Detect task type from target variable"""
        if self.task_type != 'auto':
            return self.task_type

        # Check if target is categorical
        if y.dtype == 'object' or y.dtype.name == 'category':
            return 'classification'

        # Check number of unique values
        unique_values = y.nunique()
        if unique_values <= 20 and y.dtype in ['int64', 'int32']:
            return 'classification'

        return 'regression'

    def _get_base_models(self, task_type: str) -> Dict[str, Any]:
        """Get base models for the task type"""
        if task_type == 'classification':
            return {
                'logistic_regression': LogisticRegression(random_state=self.random_state),
                'random_forest': RandomForestClassifier(random_state=self.random_state),
                'gradient_boosting': GradientBoostingClassifier(random_state=self.random_state),
                'svm': SVC(random_state=self.random_state, probability=True),
                'knn': KNeighborsClassifier(),
                'decision_tree': DecisionTreeClassifier(random_state=self.random_state),
                'naive_bayes': GaussianNB(),
                'xgboost': xgb.XGBClassifier(random_state=self.random_state, eval_metric='logloss'),
                'lightgbm': lgb.LGBMClassifier(random_state=self.random_state, verbose=-1)
            }
        else:  # regression
            return {
                'linear_regression': LinearRegression(),
                'ridge': Ridge(random_state=self.random_state),
                'lasso': Lasso(random_state=self.random_state),
                'random_forest': RandomForestRegressor(random_state=self.random_state),
                'gradient_boosting': GradientBoostingRegressor(random_state=self.random_state),
                'svm': SVR(),
                'knn': KNeighborsRegressor(),
                'decision_tree': DecisionTreeRegressor(random_state=self.random_state),
                'xgboost': xgb.XGBRegressor(random_state=self.random_state),
                'lightgbm': lgb.LGBMRegressor(random_state=self.random_state, verbose=-1)
            }

    def _get_hyperparameter_grids(self, task_type: str) -> Dict[str, Dict]:
        """Get hyperparameter grids for optimization"""
        if task_type == 'classification':
            return {
                'logistic_regression': {
                    'C': [0.1, 1.0, 10.0, 100.0],
                    'penalty': ['l1', 'l2'],
                    'solver': ['liblinear', 'saga']
                },
                'random_forest': {
                    'n_estimators': [50, 100, 200],
                    'max_depth': [None, 10, 20, 30],
                    'min_samples_split': [2, 5, 10],
                    'min_samples_leaf': [1, 2, 4]
                },
                'gradient_boosting': {
                    'n_estimators': [50, 100, 200],
                    'learning_rate': [0.01, 0.1, 0.2],
                    'max_depth': [3, 5, 7],
                    'subsample': [0.8, 0.9, 1.0]
                },
                'xgboost': {
                    'n_estimators': [50, 100, 200],
                    'learning_rate': [0.01, 0.1, 0.2],
                    'max_depth': [3, 5, 7],
                    'subsample': [0.8, 0.9, 1.0],
                    'colsample_bytree': [0.8, 0.9, 1.0]
                },
                'lightgbm': {
                    'n_estimators': [50, 100, 200],
                    'learning_rate': [0.01, 0.1, 0.2],
                    'max_depth': [3, 5, 7],
                    'subsample': [0.8, 0.9, 1.0],
                    'colsample_bytree': [0.8, 0.9, 1.0]
                }
            }
        else:  # regression
            return {
                'ridge': {
                    'alpha': [0.1, 1.0, 10.0, 100.0]
                },
                'lasso': {
                    'alpha': [0.001, 0.01, 0.1, 1.0]
                },
                'random_forest': {
                    'n_estimators': [50, 100, 200],
                    'max_depth': [None, 10, 20, 30],
                    'min_samples_split': [2, 5, 10],
                    'min_samples_leaf': [1, 2, 4]
                },
                'gradient_boosting': {
                    'n_estimators': [50, 100, 200],
                    'learning_rate': [0.01, 0.1, 0.2],
                    'max_depth': [3, 5, 7],
                    'subsample': [0.8, 0.9, 1.0]
                },
                'xgboost': {
                    'n_estimators': [50, 100, 200],
                    'learning_rate': [0.01, 0.1, 0.2],
                    'max_depth': [3, 5, 7],
                    'subsample': [0.8, 0.9, 1.0],
                    'colsample_bytree': [0.8, 0.9, 1.0]
                },
                'lightgbm': {
                    'n_estimators': [50, 100, 200],
                    'learning_rate': [0.01, 0.1, 0.2],
                    'max_depth': [3, 5, 7],
                    'subsample': [0.8, 0.9, 1.0],
                    'colsample_bytree': [0.8, 0.9, 1.0]
                }
            }

    def _encode_target(self, y: pd.Series) -> Tuple[pd.Series, Optional[LabelEncoder]]:
        """Encode target variable if needed"""
        if self.task_type == 'classification' and y.dtype == 'object':
            self.label_encoder = LabelEncoder()
            y_encoded = self.label_encoder.fit_transform(y)
            return pd.Series(y_encoded, index=y.index), self.label_encoder
        return y, None

    def _preprocess_data(self, X: pd.DataFrame, y: pd.Series, fit: bool = True) -> Tuple[pd.DataFrame, pd.Series]:
        """Preprocess data with the pipeline"""
        if fit:
            # Fit preprocessing pipeline
            self.pipeline = Pipeline(self.preprocessing_steps)
            X_processed = self.pipeline.fit_transform(X, y)
        else:
            # Transform with existing pipeline
            X_processed = self.pipeline.transform(X)

        # Convert back to DataFrame
        if hasattr(X_processed, 'toarray'):  # sparse matrix
            X_processed = pd.DataFrame(X_processed.toarray(), columns=X.columns[:X_processed.shape[1]], index=X.index)
        else:
            X_processed = pd.DataFrame(X_processed, columns=X.columns[:X_processed.shape[1]], index=X.index)

        return X_processed, y

    def train_models(self, X: pd.DataFrame, y: pd.Series,
                    test_size: float = 0.2, cv_folds: int = 5,
                    optimize_hyperparams: bool = True) -> Dict[str, Any]:
        """Train multiple models and find the best one"""

        # Detect task type
        self.task_type = self._detect_task_type(y)
        logger.info(f"Detected task type: {self.task_type}")

        # Encode target if needed
        y_encoded, _ = self._encode_target(y)

        # Split data
        X_train, X_test, y_train, y_test = train_test_split(
            X, y_encoded, test_size=test_size, random_state=self.random_state,
            stratify=y_encoded if self.task_type == 'classification' else None
        )

        # Preprocess data
        X_train_processed, y_train_processed = self._preprocess_data(X_train, y_train, fit=True)
        X_test_processed, y_test_processed = self._preprocess_data(X_test, y_test, fit=False)

        # Get base models
        base_models = self._get_base_models(self.task_type)
        hyperparam_grids = self._get_hyperparameter_grids(self.task_type)

        results = {}
        best_score = -np.inf if self.task_type == 'classification' else np.inf
        best_model_name = None

        for model_name, model in base_models.items():
            try:
                logger.info(f"Training {model_name}...")

                start_time = time.time()

                if optimize_hyperparams and model_name in hyperparam_grids:
                    # Hyperparameter optimization
                    param_grid = hyperparam_grids[model_name]

                    if self.task_type == 'classification':
                        search_cv = GridSearchCV(
                            model, param_grid, cv=cv_folds,
                            scoring='accuracy', n_jobs=-1
                        )
                    else:
                        search_cv = GridSearchCV(
                            model, param_grid, cv=cv_folds,
                            scoring='neg_mean_squared_error', n_jobs=-1
                        )

                    search_cv.fit(X_train_processed, y_train_processed)
                    best_model = search_cv.best_estimator_
                    best_params = search_cv.best_params_
                else:
                    # Train without optimization
                    best_model = model.fit(X_train_processed, y_train_processed)
                    best_params = {}

                # Evaluate model
                if self.task_type == 'classification':
                    y_pred = best_model.predict(X_test_processed)
                    y_pred_proba = best_model.predict_proba(X_test_processed) if hasattr(best_model, 'predict_proba') else None

                    metrics = {
                        'accuracy': accuracy_score(y_test_processed, y_pred),
                        'precision': precision_score(y_test_processed, y_pred, average='weighted'),
                        'recall': recall_score(y_test_processed, y_pred, average='weighted'),
                        'f1': f1_score(y_test_processed, y_pred, average='weighted'),
                        'roc_auc': roc_auc_score(y_test_processed, y_pred_proba[:, 1]) if y_pred_proba is not None and len(np.unique(y_test_processed)) == 2 else None
                    }
                else:
                    y_pred = best_model.predict(X_test_processed)

                    metrics = {
                        'mse': mean_squared_error(y_test_processed, y_pred),
                        'mae': mean_absolute_error(y_test_processed, y_pred),
                        'r2': r2_score(y_test_processed, y_pred),
                        'rmse': np.sqrt(mean_squared_error(y_test_processed, y_pred))
                    }

                training_time = time.time() - start_time

                # Store results
                model_result = {
                    'model': best_model,
                    'params': best_params,
                    'metrics': metrics,
                    'training_time': training_time,
                    'feature_importance': self._get_feature_importance(best_model, X_train_processed.columns)
                }

                results[model_name] = model_result
                self.models[model_name] = model_result

                # Track best model
                score = metrics['accuracy'] if self.task_type == 'classification' else -metrics['mse']
                if score > best_score:
                    best_score = score
                    best_model_name = model_name
                    self.best_model = best_model
                    self.best_params = best_params

                logger.info(f"{model_name} completed in {training_time:.2f}s - "
                           f"Score: {metrics['accuracy'] if self.task_type == 'classification' else metrics['r2']:.4f}")

            except Exception as e:
                logger.error(f"Error training {model_name}: {e}")
                continue

        # Store training history
        self.training_history.append({
            'timestamp': datetime.now(),
            'task_type': self.task_type,
            'models_trained': len(results),
            'best_model': best_model_name,
            'best_score': best_score,
            'results': results
        })

        logger.info(f"Training completed. Best model: {best_model_name}")
        return results

    def _get_feature_importance(self, model, feature_names) -> Optional[Dict[str, float]]:
        """Get feature importance from trained model"""
        try:
            if hasattr(model, 'feature_importances_'):
                return dict(zip(feature_names, model.feature_importances_))
            elif hasattr(model, 'coef_'):
                # For linear models
                if len(model.coef_.shape) > 1:
                    # Multi-class
                    importance = np.abs(model.coef_).max(axis=0)
                else:
                    importance = np.abs(model.coef_)
                return dict(zip(feature_names, importance))
            else:
                return None
        except Exception:
            return None

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        """Make predictions with the best model"""
        if self.best_model is None:
            raise ValueError("No trained model available. Call train_models() first.")

        # Preprocess data
        X_processed, _ = self._preprocess_data(X, pd.Series([0] * len(X)), fit=False)

        # Make predictions
        predictions = self.best_model.predict(X_processed)

        # Decode predictions if needed
        if self.label_encoder is not None:
            predictions = self.label_encoder.inverse_transform(predictions.astype(int))

        return predictions

    def predict_proba(self, X: pd.DataFrame) -> Optional[np.ndarray]:
        """Make probability predictions"""
        if self.best_model is None or not hasattr(self.best_model, 'predict_proba'):
            return None

        # Preprocess data
        X_processed, _ = self._preprocess_data(X, pd.Series([0] * len(X)), fit=False)

        return self.best_model.predict_proba(X_processed)

    def get_model_report(self) -> Dict[str, Any]:
        """Get comprehensive model training report"""
        if not self.models:
            return {"error": "No models trained yet"}

        report = {
            'task_type': self.task_type,
            'best_model': type(self.best_model).__name__ if self.best_model else None,
            'best_params': self.best_params,
            'models_summary': {},
            'training_history': len(self.training_history),
            'feature_importance': self.feature_importance
        }

        for model_name, model_info in self.models.items():
            report['models_summary'][model_name] = {
                'metrics': model_info['metrics'],
                'training_time': model_info['training_time'],
                'params': model_info['params']
            }

        return report

    def save_model(self, filepath: str):
        """Save the trained model and pipeline"""
        if self.best_model is None:
            raise ValueError("No trained model to save")

        model_data = {
            'model': self.best_model,
            'pipeline': self.pipeline,
            'label_encoder': self.label_encoder,
            'task_type': self.task_type,
            'best_params': self.best_params,
            'feature_importance': self.feature_importance,
            'training_history': self.training_history
        }

        with open(filepath, 'wb') as f:
            pickle.dump(model_data, f)

        logger.info(f"Model saved to {filepath}")

    def load_model(self, filepath: str):
        """Load a trained model and pipeline"""
        with open(filepath, 'rb') as f:
            model_data = pickle.load(f)

        self.best_model = model_data['model']
        self.pipeline = model_data['pipeline']
        self.label_encoder = model_data['label_encoder']
        self.task_type = model_data['task_type']
        self.best_params = model_data['best_params']
        self.feature_importance = model_data['feature_importance']
        self.training_history = model_data['training_history']

        logger.info(f"Model loaded from {filepath}")


class AutoMLPipeline:
    """Automated ML pipeline with advanced features"""

    def __init__(self, time_budget: int = 3600, random_state: int = 42):
        self.time_budget = time_budget  # seconds
        self.random_state = random_state
        self.trainer = ModelTrainingPipeline(random_state=random_state)
        self.best_pipeline = None
        self.optimization_results = {}

    def run_automl(self, X: pd.DataFrame, y: pd.Series,
                   test_size: float = 0.2) -> Dict[str, Any]:
        """Run automated ML pipeline"""

        start_time = time.time()

        logger.info("Starting AutoML pipeline...")

        # Data quality assessment
        quality_report = assess_data_quality(X)
        logger.info(f"Data quality score: {quality_report['completeness_score']:.2f}")

        # Schema detection
        schema = detect_schema(X)
        logger.info(f"Detected {len(schema['features'])} features, target: {schema['target']}")

        # Train models
        results = self.trainer.train_models(X, y, test_size=test_size)

        # Find best model
        best_model_name = None
        best_score = -np.inf if self.trainer.task_type == 'classification' else np.inf

        for model_name, model_info in results.items():
            if self.trainer.task_type == 'classification':
                score = model_info['metrics']['accuracy']
            else:
                score = -model_info['metrics']['mse']  # negative for minimization

            if score > best_score:
                best_score = score
                best_model_name = model_name

        # Store results
        self.optimization_results = {
            'task_type': self.trainer.task_type,
            'best_model': best_model_name,
            'best_score': best_score,
            'all_results': results,
            'data_quality': quality_report,
            'schema': schema,
            'training_time': time.time() - start_time,
            'timestamp': datetime.now()
        }

        logger.info(f"AutoML completed in {self.optimization_results['training_time']:.2f}s")
        logger.info(f"Best model: {best_model_name} (score: {best_score:.4f})")

        return self.optimization_results

    def get_best_model(self):
        """Get the best trained model"""
        return self.trainer.best_model

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        """Make predictions with the best model"""
        return self.trainer.predict(X)

    def save_results(self, filepath: str):
        """Save AutoML results"""
        with open(filepath, 'w') as f:
            # Convert non-serializable objects
            results_copy = self.optimization_results.copy()
            results_copy['all_results'] = {
                model_name: {
                    k: v for k, v in model_info.items()
                    if k not in ['model']  # Remove non-serializable model objects
                }
                for model_name, model_info in results_copy['all_results'].items()
            }

            json.dump(results_copy, f, indent=2, default=str)

        logger.info(f"AutoML results saved to {filepath}")

    def get_summary_report(self) -> str:
        """Get a summary report of the AutoML run"""
        if not self.optimization_results:
            return "No AutoML results available"

        results = self.optimization_results

        report = f"""
AutoML Summary Report
=====================

Task Type: {results['task_type']}
Best Model: {results['best_model']}
Best Score: {results['best_score']:.4f}
Training Time: {results['training_time']:.2f}s

Data Quality:
- Completeness Score: {results['data_quality']['completeness_score']:.2f}
- Missing Rate: {results['data_quality']['missing_rate']:.2%}
- Duplicate Rate: {results['data_quality']['duplicate_rate']:.2%}

Top Models:
"""

        # Sort models by performance
        sorted_models = sorted(
            results['all_results'].items(),
            key=lambda x: x[1]['metrics']['accuracy' if results['task_type'] == 'classification' else 'r2'],
            reverse=True
        )

        for i, (model_name, model_info) in enumerate(sorted_models[:5]):
            if results['task_type'] == 'classification':
                score = model_info['metrics']['accuracy']
                metric_name = 'Accuracy'
            else:
                score = model_info['metrics']['r2']
                metric_name = 'R² Score'

            report += f"{i+1}. {model_name}: {metric_name} = {score:.4f}\n"

        return report


# Utility functions
def create_model_training_pipeline(task_type: str = 'auto', random_state: int = 42) -> ModelTrainingPipeline:
    """Create a model training pipeline"""
    return ModelTrainingPipeline(task_type=task_type, random_state=random_state)


def create_automl_pipeline(time_budget: int = 3600, random_state: int = 42) -> AutoMLPipeline:
    """Create an AutoML pipeline"""
    return AutoMLPipeline(time_budget=time_budget, random_state=random_state)


def compare_models(results: Dict[str, Any], task_type: str) -> pd.DataFrame:
    """Compare model performance results"""
    comparison_data = []

    for model_name, model_info in results.items():
        row = {'Model': model_name}
        row.update(model_info['metrics'])
        row['Training_Time'] = model_info['training_time']
        comparison_data.append(row)

    df = pd.DataFrame(comparison_data)

    # Sort by primary metric
    if task_type == 'classification':
        df = df.sort_values('accuracy', ascending=False)
    else:
        df = df.sort_values('r2', ascending=False)

    return df


if __name__ == "__main__":
    # Example usage
    from sklearn.datasets import load_iris, load_boston

    # Classification example
    print("Classification Example:")
    iris = load_iris()
    X_cls = pd.DataFrame(iris.data, columns=iris.feature_names)
    y_cls = pd.Series(iris.target)

    automl_cls = create_automl_pipeline()
    results_cls = automl_cls.run_automl(X_cls, y_cls)
    print(automl_cls.get_summary_report())

    # Regression example
    print("\nRegression Example:")
    try:
        boston = load_boston()
        X_reg = pd.DataFrame(boston.data, columns=boston.feature_names)
        y_reg = pd.Series(boston.target)

        automl_reg = create_automl_pipeline()
        results_reg = automl_reg.run_automl(X_reg, y_reg)
        print(automl_reg.get_summary_report())
    except ImportError:
        print("Boston housing dataset not available in this scikit-learn version")