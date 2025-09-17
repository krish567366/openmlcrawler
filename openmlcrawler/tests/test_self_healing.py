"""
Tests for Self-Healing Pipelines Module

This module contains comprehensive tests for the self-healing pipeline functionality,
including retry mechanisms, fallback data sources, and adaptive anomaly detection.
"""

import pytest
import asyncio
import time
import numpy as np
from unittest.mock import Mock, patch, AsyncMock
from datetime import datetime, timedelta

from openmlcrawler.core.self_healing import (
    SelfHealingPipeline, ExponentialBackoffRetry, FallbackDataSourceManager,
    AdaptiveAnomalyDetector, SelfHealingConfig, RetryConfig, FallbackConfig,
    AdaptiveThresholdConfig, create_self_healing_pipeline,
    create_default_self_healing_config, load_self_healing_config,
    with_self_healing
)


class TestRetryConfig:
    """Test retry configuration."""

    def test_default_config(self):
        """Test default retry configuration."""
        config = RetryConfig()
        assert config.max_retries == 3
        assert config.base_delay == 1.0
        assert config.max_delay == 60.0
        assert config.backoff_factor == 2.0
        assert config.jitter is True
        assert config.retry_on_exceptions == (Exception,)

    def test_custom_config(self):
        """Test custom retry configuration."""
        config = RetryConfig(
            max_retries=5,
            base_delay=2.0,
            max_delay=120.0,
            backoff_factor=1.5,
            jitter=False
        )
        assert config.max_retries == 5
        assert config.base_delay == 2.0
        assert config.max_delay == 120.0
        assert config.backoff_factor == 1.5
        assert config.jitter is False


class TestFallbackConfig:
    """Test fallback configuration."""

    def test_default_config(self):
        """Test default fallback configuration."""
        config = FallbackConfig()
        assert config.enabled is True
        assert config.max_fallbacks == 3
        assert config.fallback_timeout == 30.0
        assert config.sources == []

    def test_custom_config(self):
        """Test custom fallback configuration."""
        sources = [{'id': 'source1', 'url': 'http://example.com'}]
        config = FallbackConfig(
            enabled=False,
            max_fallbacks=5,
            fallback_timeout=60.0,
            sources=sources
        )
        assert config.enabled is False
        assert config.max_fallbacks == 5
        assert config.fallback_timeout == 60.0
        assert config.sources == sources


class TestAdaptiveThresholdConfig:
    """Test adaptive threshold configuration."""

    def test_default_config(self):
        """Test default adaptive threshold configuration."""
        config = AdaptiveThresholdConfig()
        assert config.enabled is True
        assert config.learning_rate == 0.1
        assert config.adaptation_window == 100
        assert config.min_threshold == 0.1
        assert config.max_threshold == 10.0
        assert config.retrain_interval == 1000
        assert config.confidence_level == 0.95


class TestSelfHealingConfig:
    """Test self-healing configuration."""

    def test_default_config(self):
        """Test default self-healing configuration."""
        config = SelfHealingConfig()
        assert isinstance(config.retry_config, RetryConfig)
        assert isinstance(config.fallback_config, FallbackConfig)
        assert isinstance(config.adaptive_config, AdaptiveThresholdConfig)


class TestExponentialBackoffRetry:
    """Test exponential backoff retry mechanism."""

    def test_initialization(self):
        """Test retry mechanism initialization."""
        config = RetryConfig(max_retries=3, base_delay=1.0)
        retry = ExponentialBackoffRetry(config)
        assert retry.config == config
        assert retry.attempts == {}
        assert retry.last_attempt_time == {}

    def test_calculate_delay(self):
        """Test delay calculation."""
        config = RetryConfig(base_delay=1.0, backoff_factor=2.0, max_delay=10.0)
        retry = ExponentialBackoffRetry(config)

        # First attempt
        delay = retry.calculate_delay(0)
        assert 0.5 <= delay <= 1.5  # With jitter

        # Second attempt
        delay = retry.calculate_delay(1)
        assert 1.0 <= delay <= 3.0  # 2.0 * jitter

        # High attempt with max delay
        delay = retry.calculate_delay(10)
        assert delay <= 10.0

    def test_should_retry(self):
        """Test retry decision logic."""
        config = RetryConfig(max_retries=2)
        retry = ExponentialBackoffRetry(config)

        # Should retry on first attempt
        assert retry.should_retry("op1", ValueError("test")) is True
        retry.record_attempt("op1")

        # Should retry on second attempt
        assert retry.should_retry("op1", ValueError("test")) is True
        retry.record_attempt("op1")

        # Should not retry on third attempt
        assert retry.should_retry("op1", ValueError("test")) is False

    def test_should_not_retry_on_non_retryable_exception(self):
        """Test that non-retryable exceptions are not retried."""
        config = RetryConfig(retry_on_exceptions=(ValueError,))
        retry = ExponentialBackoffRetry(config)

        # Should not retry on non-retryable exception
        assert retry.should_retry("op1", RuntimeError("test")) is False

    def test_get_attempt_count(self):
        """Test attempt count tracking."""
        retry = ExponentialBackoffRetry(RetryConfig())

        assert retry.get_attempt_count("op1") == 0

        retry.record_attempt("op1")
        assert retry.get_attempt_count("op1") == 1

        retry.record_attempt("op1")
        assert retry.get_attempt_count("op1") == 2

    def test_reset_attempts(self):
        """Test attempt reset."""
        retry = ExponentialBackoffRetry(RetryConfig())

        retry.record_attempt("op1")
        assert retry.get_attempt_count("op1") == 1

        retry.reset_attempts("op1")
        assert retry.get_attempt_count("op1") == 0


class TestFallbackDataSourceManager:
    """Test fallback data source manager."""

    def test_initialization(self):
        """Test manager initialization."""
        config = FallbackConfig()
        manager = FallbackDataSourceManager(config)
        assert manager.config == config
        assert manager.source_health == {}
        assert manager.current_source_index == {}

    def test_add_fallback_source(self):
        """Test adding fallback sources."""
        manager = FallbackDataSourceManager(FallbackConfig())

        source_config = {
            'id': 'source1',
            'url': 'http://example.com',
            'type': 'api'
        }

        manager.add_fallback_source("op1", source_config)

        assert "op1" in manager.source_health
        assert "source1" in manager.source_health["op1"]
        health = manager.source_health["op1"]["source1"]
        assert health['config'] == source_config
        assert health['health_score'] == 1.0
        assert health['success_count'] == 0
        assert health['failure_count'] == 0

    def test_record_success(self):
        """Test recording successful operations."""
        manager = FallbackDataSourceManager(FallbackConfig())

        source_config = {'id': 'source1', 'url': 'http://example.com'}
        manager.add_fallback_source("op1", source_config)

        # Record success
        manager.record_success("op1", "source1")

        health = manager.source_health["op1"]["source1"]
        assert health['success_count'] == 1
        assert health['health_score'] == 1.0  # Should stay at max (1.0)
        assert health['last_success'] is not None

    def test_record_failure(self):
        """Test recording failed operations."""
        manager = FallbackDataSourceManager(FallbackConfig())

        source_config = {'id': 'source1', 'url': 'http://example.com'}
        manager.add_fallback_source("op1", source_config)

        # Record failure
        manager.record_failure("op1", "source1")

        health = manager.source_health["op1"]["source1"]
        assert health['failure_count'] == 1
        assert health['health_score'] < 1.0  # Should decrease
        assert health['last_failure'] is not None

    def test_get_best_source(self):
        """Test getting best available source."""
        manager = FallbackDataSourceManager(FallbackConfig())

        # Add multiple sources
        manager.add_fallback_source("op1", {'id': 'source1', 'url': 'http://example1.com'})
        manager.add_fallback_source("op1", {'id': 'source2', 'url': 'http://example2.com'})

        # Record different performance
        manager.record_success("op1", "source1")
        manager.record_success("op1", "source1")
        manager.record_failure("op1", "source2")

        best_source = manager.get_best_source("op1")
        assert best_source['id'] == 'source1'  # Should prefer source with better health

    def test_get_fallback_sources(self):
        """Test getting fallback sources."""
        manager = FallbackDataSourceManager(FallbackConfig(max_fallbacks=2))

        # Add sources
        manager.add_fallback_source("op1", {'id': 'source1', 'url': 'http://example1.com'})
        manager.add_fallback_source("op1", {'id': 'source2', 'url': 'http://example2.com'})
        manager.add_fallback_source("op1", {'id': 'source3', 'url': 'http://example3.com'})

        # Record performance
        manager.record_success("op1", "source1")
        manager.record_failure("op1", "source2")
        manager.record_failure("op1", "source3")
        manager.record_failure("op1", "source3")

        fallbacks = manager.get_fallback_sources("op1")
        assert len(fallbacks) <= 2  # Limited by max_fallbacks
        assert fallbacks[0]['id'] == 'source1'  # Best source first


class TestAdaptiveAnomalyDetector:
    """Test adaptive anomaly detector."""

    def test_initialization(self):
        """Test detector initialization."""
        config = AdaptiveThresholdConfig()
        detector = AdaptiveAnomalyDetector(config)
        assert detector.config == config
        assert detector.baseline_model is None
        assert detector.current_threshold == 1.0
        assert detector.data_window == []
        assert detector.anomaly_scores == []
        assert detector.data_point_count == 0

    def test_update_baseline(self):
        """Test baseline model update."""
        detector = AdaptiveAnomalyDetector(AdaptiveThresholdConfig())
        data = np.array([[1.0], [2.0], [3.0]])

        # Test without sklearn - should handle gracefully
        detector.update_baseline(data)

        # Should store data even without sklearn
        assert len(detector.data_window) == 3
        assert detector.data_window == [1.0, 2.0, 3.0]
        assert detector.baseline_model is None  # No model without sklearn

    def test_detect_anomaly_without_model(self):
        """Test anomaly detection without trained model."""
        detector = AdaptiveAnomalyDetector(AdaptiveThresholdConfig())

        is_anomaly, score = detector.detect_anomaly(5.0)
        assert isinstance(is_anomaly, bool)
        assert isinstance(score, (int, float))

    @patch('sklearn.ensemble.IsolationForest')
    def test_detect_anomaly_with_model(self, mock_isolation_forest):
        """Test anomaly detection with trained model."""
        mock_model = Mock()
        mock_isolation_forest.return_value = mock_model
        mock_model.decision_function.return_value = np.array([-2.0])  # Anomalous (more negative = more anomalous)

        detector = AdaptiveAnomalyDetector(AdaptiveThresholdConfig())
        detector.baseline_model = mock_model

        # Test anomaly detection
        is_anomaly, score = detector.detect_anomaly(np.array([10.0]))

        assert is_anomaly == True
        assert score == 2.0  # Negated score
        mock_model.decision_function.assert_called_once()

    def test_get_detection_stats(self):
        """Test getting detection statistics."""
        detector = AdaptiveAnomalyDetector(AdaptiveThresholdConfig())

        stats = detector.get_detection_stats()
        assert 'current_threshold' in stats
        assert 'data_points_processed' in stats
        assert 'model_trained' in stats
        assert 'recent_scores_count' in stats
        assert 'config' in stats


class TestSelfHealingPipeline:
    """Test self-healing pipeline."""

    def test_initialization(self):
        """Test pipeline initialization."""
        config = SelfHealingConfig()
        pipeline = SelfHealingPipeline(config)

        assert pipeline.config == config
        assert isinstance(pipeline.retry_manager, ExponentialBackoffRetry)
        assert isinstance(pipeline.fallback_manager, FallbackDataSourceManager)
        assert isinstance(pipeline.anomaly_detector, AdaptiveAnomalyDetector)
        assert pipeline.operation_history == {}

    @pytest.mark.asyncio
    async def test_execute_with_success(self):
        """Test successful operation execution."""
        pipeline = SelfHealingPipeline(SelfHealingConfig())

        async def success_func():
            return "success"

        result = await pipeline.execute_with_healing("test_op", success_func)
        assert result == "success"

        # Check operation history
        assert "test_op" in pipeline.operation_history
        history = pipeline.operation_history["test_op"]
        assert len(history) == 1
        assert history[0]['status'] == 'success'

    @pytest.mark.asyncio
    async def test_execute_with_retry_success(self):
        """Test operation that succeeds after retries."""
        pipeline = SelfHealingPipeline(SelfHealingConfig())

        call_count = 0

        async def failing_then_success_func():
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise ValueError("Temporary failure")
            return "success"

        result = await pipeline.execute_with_healing("test_op", failing_then_success_func)
        assert result == "success"
        assert call_count == 3  # Should have been called 3 times

    @pytest.mark.asyncio
    async def test_execute_with_retry_exhaustion(self):
        """Test operation that exhausts all retries."""
        config = SelfHealingConfig()
        config.retry_config.max_retries = 2
        pipeline = SelfHealingPipeline(config)

        async def always_failing_func():
            raise ValueError("Persistent failure")

        with pytest.raises(ValueError, match="Persistent failure"):
            await pipeline.execute_with_healing("test_op", always_failing_func)

    @pytest.mark.asyncio
    async def test_execute_with_fallback_success(self):
        """Test operation that succeeds with fallback."""
        pipeline = SelfHealingPipeline(SelfHealingConfig())

        # Add fallback source
        pipeline.add_fallback_source("test_op", {
            'id': 'fallback1',
            'url': 'http://fallback.example.com'
        })

        async def primary_failing_func():
            raise ValueError("Primary failed")

        # Mock the fallback execution to succeed
        with patch.object(pipeline, '_try_fallback_sources', new_callable=AsyncMock) as mock_fallback:
            mock_fallback.return_value = "fallback_success"

            result = await pipeline.execute_with_healing("test_op", primary_failing_func)
            assert result == "fallback_success"
            mock_fallback.assert_called_once()

    def test_add_fallback_source(self):
        """Test adding fallback sources."""
        pipeline = SelfHealingPipeline(SelfHealingConfig())

        source_config = {
            'id': 'test_source',
            'url': 'http://example.com',
            'type': 'api'
        }

        pipeline.add_fallback_source("test_op", source_config)

        # Check that source was added to fallback manager
        sources = pipeline.fallback_manager.get_fallback_sources("test_op")
        assert len(sources) == 1
        assert sources[0]['id'] == 'test_source'

    def test_update_anomaly_baseline(self):
        """Test updating anomaly baseline."""
        pipeline = SelfHealingPipeline(SelfHealingConfig())

        data = np.array([[1.0, 2.0], [3.0, 4.0], [5.0, 6.0]])
        pipeline.update_anomaly_baseline(data)

        # Check that detector was updated
        assert len(pipeline.anomaly_detector.data_window) > 0

    def test_detect_anomaly(self):
        """Test anomaly detection."""
        pipeline = SelfHealingPipeline(SelfHealingConfig())

        is_anomaly, score = pipeline.detect_anomaly(5.0)
        assert isinstance(is_anomaly, bool)
        assert isinstance(score, (int, float))

    def test_get_pipeline_health_report(self):
        """Test getting pipeline health report."""
        pipeline = SelfHealingPipeline(SelfHealingConfig())

        report = pipeline.get_pipeline_health_report()

        assert 'retry_stats' in report
        assert 'fallback_health' in report
        assert 'anomaly_detection' in report
        assert 'operation_history' in report


class TestConvenienceFunctions:
    """Test convenience functions."""

    def test_create_self_healing_pipeline(self):
        """Test pipeline creation function."""
        config = SelfHealingConfig()
        pipeline = create_self_healing_pipeline(config)
        assert isinstance(pipeline, SelfHealingPipeline)
        assert pipeline.config == config

    def test_create_default_self_healing_config(self):
        """Test default config creation."""
        config = create_default_self_healing_config()
        assert isinstance(config, SelfHealingConfig)
        assert isinstance(config.retry_config, RetryConfig)
        assert isinstance(config.fallback_config, FallbackConfig)
        assert isinstance(config.adaptive_config, AdaptiveThresholdConfig)

    @patch('builtins.open')
    @patch('json.load')
    @patch('pathlib.Path.exists')
    @patch('openmlcrawler.core.self_healing.SelfHealingConfig')
    def test_load_self_healing_config(self, mock_config_class, mock_exists, mock_json_load, mock_open):
        """Test config loading from file."""
        mock_exists.return_value = True
        mock_config_data = {
            'retry_config': {'max_retries': 5},
            'fallback_config': {'enabled': False},
            'adaptive_config': {'enabled': True}
        }
        mock_json_load.return_value = mock_config_data

        mock_config_instance = Mock()
        mock_config_class.return_value = mock_config_instance

        config = load_self_healing_config("test_config.json")

        mock_config_class.assert_called_once_with(**mock_config_data)
        assert config == mock_config_instance

    def test_load_self_healing_config_file_not_found(self):
        """Test config loading with missing file."""
        with pytest.raises(FileNotFoundError):
            load_self_healing_config("nonexistent_config.json")


class TestDecorator:
    """Test self-healing decorator."""

    @pytest.mark.asyncio
    async def test_with_self_healing_decorator(self):
        """Test decorator functionality."""
        pipeline = SelfHealingPipeline(SelfHealingConfig())

        @with_self_healing(pipeline)
        async def test_func():
            return "decorated_success"

        result = await test_func()
        assert result == "decorated_success"

    @pytest.mark.asyncio
    async def test_decorator_with_retry(self):
        """Test decorator with retry logic."""
        pipeline = SelfHealingPipeline(SelfHealingConfig())

        call_count = 0

        @with_self_healing(pipeline)
        async def failing_then_success_func():
            nonlocal call_count
            call_count += 1
            if call_count < 2:
                raise ValueError("Decorated failure")
            return "decorated_success"

        result = await failing_then_success_func()
        assert result == "decorated_success"
        assert call_count == 2


if __name__ == '__main__':
    pytest.main([__file__])