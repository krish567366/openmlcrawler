"""
Self-Healing Pipelines Module for openmlcrawler

This module provides self-healing capabilities for data pipelines including:

- Auto-retry failed crawls with exponential backoff
- Automatic fallback to secondary data sources
- Adaptive anomaly thresholds with dynamic model retraining
- Intelligent error recovery and pipeline resilience

Author: openmlcrawler team
"""

import asyncio
import logging
import time
import random
from typing import Dict, List, Optional, Any, Callable, Union, Tuple
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta
from pathlib import Path
import json
import numpy as np
from functools import wraps

logger = logging.getLogger(__name__)


@dataclass
class RetryConfig:
    """Configuration for retry mechanism."""
    max_retries: int = 3
    base_delay: float = 1.0  # seconds
    max_delay: float = 60.0  # seconds
    backoff_factor: float = 2.0
    jitter: bool = True
    retry_on_exceptions: Tuple[type, ...] = (Exception,)


@dataclass
class FallbackConfig:
    """Configuration for fallback data sources."""
    enabled: bool = True
    max_fallbacks: int = 3
    fallback_timeout: float = 30.0  # seconds
    sources: List[Dict[str, Any]] = None

    def __post_init__(self):
        if self.sources is None:
            self.sources = []


@dataclass
class AdaptiveThresholdConfig:
    """Configuration for adaptive anomaly detection."""
    enabled: bool = True
    learning_rate: float = 0.1
    adaptation_window: int = 100  # number of data points
    min_threshold: float = 0.1
    max_threshold: float = 10.0
    retrain_interval: int = 1000  # data points between retraining
    confidence_level: float = 0.95


@dataclass
class SelfHealingConfig:
    """Overall configuration for self-healing pipelines."""
    retry_config: RetryConfig = None
    fallback_config: FallbackConfig = None
    adaptive_config: AdaptiveThresholdConfig = None

    def __post_init__(self):
        if self.retry_config is None:
            self.retry_config = RetryConfig()
        if self.fallback_config is None:
            self.fallback_config = FallbackConfig()
        if self.adaptive_config is None:
            self.adaptive_config = AdaptiveThresholdConfig()


class ExponentialBackoffRetry:
    """Implements exponential backoff retry mechanism."""

    def __init__(self, config: RetryConfig):
        self.config = config
        self.attempts: Dict[str, int] = {}
        self.last_attempt_time: Dict[str, datetime] = {}

    def calculate_delay(self, attempt: int) -> float:
        """Calculate delay for the given attempt number."""
        delay = min(
            self.config.base_delay * (self.config.backoff_factor ** attempt),
            self.config.max_delay
        )

        if self.config.jitter:
            # Add random jitter to prevent thundering herd
            delay *= (0.5 + random.random() * 0.5)

        return delay

    def should_retry(self, operation_id: str, exception: Exception) -> bool:
        """Determine if operation should be retried."""
        # Check if exception type is retryable
        if not isinstance(exception, self.config.retry_on_exceptions):
            return False

        # Check retry count
        current_attempts = self.attempts.get(operation_id, 0)
        if current_attempts >= self.config.max_retries:
            return False

        return True

    def get_retry_delay(self, operation_id: str) -> float:
        """Get delay before next retry attempt."""
        current_attempts = self.attempts.get(operation_id, 0)
        return self.calculate_delay(current_attempts)

    def record_attempt(self, operation_id: str):
        """Record a retry attempt."""
        self.attempts[operation_id] = self.attempts.get(operation_id, 0) + 1
        self.last_attempt_time[operation_id] = datetime.now()

    def reset_attempts(self, operation_id: str):
        """Reset retry attempts for an operation."""
        self.attempts[operation_id] = 0
        if operation_id in self.last_attempt_time:
            del self.last_attempt_time[operation_id]

    def get_attempt_count(self, operation_id: str) -> int:
        """Get current attempt count for an operation."""
        return self.attempts.get(operation_id, 0)


class FallbackDataSourceManager:
    """Manages fallback data sources for resilient data fetching."""

    def __init__(self, config: FallbackConfig):
        self.config = config
        self.source_health: Dict[str, Dict[str, Any]] = {}
        self.current_source_index: Dict[str, int] = {}

    def add_fallback_source(self, operation_id: str, source_config: Dict[str, Any]):
        """Add a fallback source for an operation."""
        if operation_id not in self.source_health:
            self.source_health[operation_id] = {}
            self.current_source_index[operation_id] = 0

        source_id = source_config.get('id', f"source_{len(self.source_health[operation_id])}")
        self.source_health[operation_id][source_id] = {
            'config': source_config,
            'health_score': 1.0,  # Start with perfect health
            'last_success': None,
            'last_failure': None,
            'success_count': 0,
            'failure_count': 0
        }

    def record_success(self, operation_id: str, source_id: str):
        """Record successful data fetch from a source."""
        if operation_id in self.source_health and source_id in self.source_health[operation_id]:
            health = self.source_health[operation_id][source_id]
            health['last_success'] = datetime.now()
            health['success_count'] += 1
            # Increase health score more significantly on success
            health['health_score'] = min(1.0, health['health_score'] + 0.2)

    def record_failure(self, operation_id: str, source_id: str):
        """Record failed data fetch from a source."""
        if operation_id in self.source_health and source_id in self.source_health[operation_id]:
            health = self.source_health[operation_id][source_id]
            health['last_failure'] = datetime.now()
            health['failure_count'] += 1
            health['health_score'] = max(0.0, health['health_score'] - 0.2)

    def get_best_source(self, operation_id: str) -> Optional[Dict[str, Any]]:
        """Get the best available source for an operation."""
        if operation_id not in self.source_health:
            return None

        # Sort sources by health score (descending)
        sources = self.source_health[operation_id]
        sorted_sources = sorted(
            sources.items(),
            key=lambda x: x[1]['health_score'],
            reverse=True
        )

        if not sorted_sources:
            return None

        # Return the healthiest source
        best_source_id, best_source_data = sorted_sources[0]
        return {
            'id': best_source_id,
            **best_source_data['config']
        }

    def get_fallback_sources(self, operation_id: str, exclude_source: Optional[str] = None) -> List[Dict[str, Any]]:
        """Get fallback sources for an operation, excluding the specified source."""
        if operation_id not in self.source_health:
            return []

        sources = []
        for source_id, source_data in self.source_health[operation_id].items():
            if exclude_source and source_id == exclude_source:
                continue

            if source_data['health_score'] > 0.3:  # Only include reasonably healthy sources
                sources.append({
                    'id': source_id,
                    **source_data['config']
                })

        # Sort by health score
        sources.sort(key=lambda x: self.source_health[operation_id][x['id']]['health_score'], reverse=True)
        return sources[:self.config.max_fallbacks]

    def get_source_health_report(self, operation_id: str) -> Dict[str, Any]:
        """Get health report for all sources of an operation."""
        if operation_id not in self.source_health:
            return {}

        report = {}
        for source_id, health_data in self.source_health[operation_id].items():
            report[source_id] = {
                'health_score': health_data['health_score'],
                'success_count': health_data['success_count'],
                'failure_count': health_data['failure_count'],
                'last_success': health_data['last_success'].isoformat() if health_data['last_success'] else None,
                'last_failure': health_data['last_failure'].isoformat() if health_data['last_failure'] else None
            }

        return report


class AdaptiveAnomalyDetector:
    """Adaptive anomaly detection with dynamic threshold adjustment."""

    def __init__(self, config: AdaptiveThresholdConfig):
        self.config = config
        self.baseline_model = None
        self.current_threshold = 1.0
        self.data_window: List[float] = []
        self.anomaly_scores: List[float] = []
        self.data_point_count = 0
        self.last_retrain_time = datetime.now()

    def update_baseline(self, new_data: np.ndarray):
        """Update the baseline model with new data."""
        try:
            from sklearn.ensemble import IsolationForest

            # Add new data to window
            if len(self.data_window) >= self.config.adaptation_window:
                self.data_window.pop(0)

            # Convert data to features for anomaly detection
            if new_data.ndim == 1:
                features = new_data.reshape(-1, 1)
            else:
                features = new_data

            # Store data for retraining
            self.data_window.extend(features.flatten())

            # Retrain model if needed
            should_retrain = (
                self.baseline_model is None or
                len(self.data_window) >= self.config.retrain_interval or
                (datetime.now() - self.last_retrain_time).seconds > 3600  # Retrain every hour
            )

            if should_retrain and len(self.data_window) >= 10:
                # Train IsolationForest on recent data
                window_data = np.array(self.data_window[-self.config.adaptation_window:]).reshape(-1, 1)
                self.baseline_model = IsolationForest(
                    contamination=0.1,
                    random_state=42,
                    n_estimators=50
                )
                self.baseline_model.fit(window_data)
                self.last_retrain_time = datetime.now()

                # Update threshold based on training data
                scores = self.baseline_model.decision_function(window_data)
                self.current_threshold = np.percentile(-scores, (1 - self.config.confidence_level) * 100)

                # Ensure threshold is within bounds
                self.current_threshold = np.clip(
                    self.current_threshold,
                    self.config.min_threshold,
                    self.config.max_threshold
                )

                logger.info(f"Retrained anomaly detector. New threshold: {self.current_threshold:.3f}")

        except ImportError:
            logger.warning("scikit-learn not available for adaptive anomaly detection")
        except Exception as e:
            logger.error(f"Error updating baseline model: {e}")

    def detect_anomaly(self, data_point: Union[float, np.ndarray]) -> Tuple[bool, float]:
        """Detect if a data point is anomalous."""
        if self.baseline_model is None:
            # No model trained yet, use simple threshold
            score = abs(float(data_point)) if np.isscalar(data_point) else np.linalg.norm(data_point)
            is_anomaly = score > self.current_threshold
            return is_anomaly, score

        try:
            # Use trained model for anomaly detection
            if np.isscalar(data_point):
                features = np.array([[float(data_point)]])
            else:
                features = data_point.reshape(1, -1)

            # Get anomaly score (negative = anomaly)
            score = self.baseline_model.decision_function(features)[0]

            # Convert to positive score (higher = more anomalous)
            anomaly_score = -score

            # Check against adaptive threshold
            is_anomaly = anomaly_score > self.current_threshold

            # Store score for threshold adaptation
            self.anomaly_scores.append(anomaly_score)
            if len(self.anomaly_scores) > self.config.adaptation_window:
                self.anomaly_scores.pop(0)

            # Adapt threshold based on recent scores
            if len(self.anomaly_scores) >= 10:
                recent_scores = np.array(self.anomaly_scores[-10:])
                adaptive_factor = np.std(recent_scores) * self.config.learning_rate

                if np.mean(recent_scores) > self.current_threshold:
                    self.current_threshold += adaptive_factor
                else:
                    self.current_threshold -= adaptive_factor * 0.5

                # Ensure threshold stays within bounds
                self.current_threshold = np.clip(
                    self.current_threshold,
                    self.config.min_threshold,
                    self.config.max_threshold
                )

            return is_anomaly, anomaly_score

        except Exception as e:
            logger.error(f"Error in anomaly detection: {e}")
            # Fallback to simple threshold
            score = abs(float(data_point)) if np.isscalar(data_point) else np.linalg.norm(data_point)
            return score > self.current_threshold, score

    def get_detection_stats(self) -> Dict[str, Any]:
        """Get statistics about anomaly detection performance."""
        return {
            'current_threshold': self.current_threshold,
            'data_points_processed': len(self.data_window),
            'model_trained': self.baseline_model is not None,
            'last_retrain': self.last_retrain_time.isoformat(),
            'recent_scores_count': len(self.anomaly_scores),
            'config': asdict(self.config)
        }


class SelfHealingPipeline:
    """Main self-healing pipeline orchestrator."""

    def __init__(self, config: SelfHealingConfig):
        self.config = config
        self.retry_manager = ExponentialBackoffRetry(config.retry_config)
        self.fallback_manager = FallbackDataSourceManager(config.fallback_config)
        self.anomaly_detector = AdaptiveAnomalyDetector(config.adaptive_config)
        self.operation_history: Dict[str, List[Dict[str, Any]]] = {}

    async def execute_with_healing(self, operation_id: str, operation_func: Callable,
                                 *args, **kwargs) -> Any:
        """
        Execute an operation with self-healing capabilities.

        Args:
            operation_id: Unique identifier for the operation
            operation_func: The function to execute
            *args, **kwargs: Arguments for the operation function

        Returns:
            Result of the operation if successful
        """
        primary_result = None
        primary_exception = None

        # Try primary execution with retries
        try:
            primary_result = await self._execute_with_retry(operation_id, operation_func, *args, **kwargs)
            self._record_operation_success(operation_id, "primary", primary_result)
            return primary_result

        except Exception as e:
            primary_exception = e
            logger.warning(f"Primary operation {operation_id} failed: {e}")
            self._record_operation_failure(operation_id, "primary", e)

        # Try fallback sources if enabled
        if self.config.fallback_config.enabled:
            fallback_result = await self._try_fallback_sources(operation_id, operation_func, *args, **kwargs)
            if fallback_result is not None:
                return fallback_result

        # If all attempts failed, raise the original exception
        raise primary_exception

    async def _execute_with_retry(self, operation_id: str, operation_func: Callable,
                                *args, **kwargs) -> Any:
        """Execute operation with retry logic."""
        last_exception = None

        while True:
            try:
                # Reset retry state for new operations
                if self.retry_manager.get_attempt_count(operation_id) == 0:
                    self.retry_manager.reset_attempts(operation_id)

                # Execute the operation
                result = await operation_func(*args, **kwargs)

                # Success - reset retry count
                self.retry_manager.reset_attempts(operation_id)
                return result

            except Exception as e:
                last_exception = e

                if not self.retry_manager.should_retry(operation_id, e):
                    # No more retries
                    break

                # Record attempt and wait
                self.retry_manager.record_attempt(operation_id)
                delay = self.retry_manager.get_retry_delay(operation_id)

                logger.info(f"Retrying operation {operation_id} in {delay:.2f} seconds "
                          f"(attempt {self.retry_manager.get_attempt_count(operation_id)})")

                await asyncio.sleep(delay)

        # All retries exhausted
        raise last_exception

    async def _try_fallback_sources(self, operation_id: str, operation_func: Callable,
                                  *args, **kwargs) -> Optional[Any]:
        """Try fallback data sources."""
        fallback_sources = self.fallback_manager.get_fallback_sources(operation_id)

        for source_config in fallback_sources:
            try:
                logger.info(f"Trying fallback source {source_config['id']} for operation {operation_id}")

                # Modify kwargs to use fallback source
                fallback_kwargs = kwargs.copy()
                fallback_kwargs.update(source_config)

                # Execute with fallback source
                result = await asyncio.wait_for(
                    operation_func(*args, **fallback_kwargs),
                    timeout=self.config.fallback_config.fallback_timeout
                )

                # Record success
                self.fallback_manager.record_success(operation_id, source_config['id'])
                self._record_operation_success(operation_id, f"fallback_{source_config['id']}", result)

                logger.info(f"Fallback source {source_config['id']} succeeded for operation {operation_id}")
                return result

            except Exception as e:
                logger.warning(f"Fallback source {source_config['id']} failed: {e}")
                self.fallback_manager.record_failure(operation_id, source_config['id'])
                self._record_operation_failure(operation_id, f"fallback_{source_config['id']}", e)

        return None

    def add_fallback_source(self, operation_id: str, source_config: Dict[str, Any]):
        """Add a fallback source for an operation."""
        self.fallback_manager.add_fallback_source(operation_id, source_config)

    def update_anomaly_baseline(self, data: np.ndarray):
        """Update anomaly detection baseline with new data."""
        self.anomaly_detector.update_baseline(data)

    def detect_anomaly(self, data_point: Union[float, np.ndarray]) -> Tuple[bool, float]:
        """Detect anomalies in data."""
        return self.anomaly_detector.detect_anomaly(data_point)

    def _record_operation_success(self, operation_id: str, source_type: str, result: Any):
        """Record successful operation."""
        if operation_id not in self.operation_history:
            self.operation_history[operation_id] = []

        self.operation_history[operation_id].append({
            'timestamp': datetime.now(),
            'status': 'success',
            'source_type': source_type,
            'result_type': type(result).__name__,
            'attempts': self.retry_manager.get_attempt_count(operation_id)
        })

    def _record_operation_failure(self, operation_id: str, source_type: str, exception: Exception):
        """Record failed operation."""
        if operation_id not in self.operation_history:
            self.operation_history[operation_id] = []

        self.operation_history[operation_id].append({
            'timestamp': datetime.now(),
            'status': 'failure',
            'source_type': source_type,
            'exception_type': type(exception).__name__,
            'exception_message': str(exception),
            'attempts': self.retry_manager.get_attempt_count(operation_id)
        })

    def get_pipeline_health_report(self) -> Dict[str, Any]:
        """Get comprehensive health report for the pipeline."""
        return {
            'retry_stats': {
                operation_id: {
                    'attempts': self.retry_manager.get_attempt_count(operation_id),
                    'last_attempt': self.retry_manager.last_attempt_time.get(operation_id)
                }
                for operation_id in self.retry_manager.attempts.keys()
            },
            'fallback_health': {
                operation_id: self.fallback_manager.get_source_health_report(operation_id)
                for operation_id in self.fallback_manager.source_health.keys()
            },
            'anomaly_detection': self.anomaly_detector.get_detection_stats(),
            'operation_history': {
                operation_id: len(history)
                for operation_id, history in self.operation_history.items()
            }
        }


# Decorator for easy application of self-healing
def with_self_healing(pipeline: SelfHealingPipeline):
    """Decorator to apply self-healing to any async function."""
    def decorator(func: Callable):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            operation_id = f"{func.__name__}_{hash(str(args) + str(kwargs))}"
            return await pipeline.execute_with_healing(operation_id, func, *args, **kwargs)
        return wrapper
    return decorator


# Convenience functions
def create_self_healing_pipeline(config: SelfHealingConfig) -> SelfHealingPipeline:
    """Create a self-healing pipeline with given configuration."""
    return SelfHealingPipeline(config)


def create_default_self_healing_config() -> SelfHealingConfig:
    """Create default self-healing configuration."""
    return SelfHealingConfig()


def load_self_healing_config(config_path: Union[str, Path]) -> SelfHealingConfig:
    """Load self-healing configuration from file."""
    config_path = Path(config_path)
    if not config_path.exists():
        raise FileNotFoundError(f"Configuration file not found: {config_path}")

    with open(config_path, 'r') as f:
        config_data = json.load(f)

    return SelfHealingConfig(**config_data)