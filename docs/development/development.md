# Development Guide

This guide provides information for developers who want to contribute to OpenML Crawler, understand its architecture, or extend its functionality.

## Getting Started with Development

### Development Environment Setup

#### Prerequisites

```bash
# Required software
Python 3.8+
Git
Docker (optional, for containerized development)
Node.js (optional, for frontend development)

# Install development dependencies
pip install -r requirements-dev.txt
pip install -e .
```

#### Clone and Setup Repository

```bash
# Clone the repository
git clone https://github.com/your-org/openmlcrawler.git
cd openmlcrawler

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install in development mode
pip install -e .[dev]

# Install pre-commit hooks
pre-commit install

# Run initial tests
pytest tests/
```

### Project Structure

```txt
openmlcrawler/
├── core/                    # Core functionality
│   ├── connectors/         # Data connectors
│   │   ├── base.py        # Base connector classes
│   │   ├── weather.py     # Weather data connectors
│   │   ├── social.py      # Social media connectors
│   │   └── registry.py    # Connector registry
│   ├── crawlers/          # Web crawling functionality
│   ├── cleaners/          # Data cleaning utilities
│   ├── quality/           # Data quality assessment
│   ├── privacy/           # Privacy and security
│   ├── search/            # Search and discovery
│   ├── cloud/             # Cloud integration
│   ├── monitoring/        # Monitoring and alerting
│   ├── federated/         # Federated learning
│   ├── self_healing/      # Self-healing pipelines
│   ├── distributed/       # Distributed processing
│   ├── analytics/         # Advanced analytics
│   └── api/               # REST API and GraphQL
├── cli/                    # Command-line interface
├── docs/                   # Documentation
├── tests/                  # Test suite
│   ├── unit/              # Unit tests
│   ├── integration/       # Integration tests
│   └── fixtures/          # Test data
├── examples/               # Example scripts
├── scripts/                # Development scripts
└── docker/                 # Docker configurations
```

## Architecture Overview

### Core Architecture Principles

OpenML Crawler follows these architectural principles:

1. **Modular Design**: Each component is self-contained and can be used independently
2. **Extensibility**: Easy to add new connectors, processors, and integrations
3. **Scalability**: Support for distributed processing and cloud deployment
4. **Privacy-First**: Built-in privacy and security features
5. **Observability**: Comprehensive monitoring and logging

### Component Architecture

#### Connector System

```python
# Base connector interface
class BaseConnector(ABC):
    """Abstract base class for all data connectors."""

    def __init__(self):
        self.session = requests.Session()
        self.logger = logging.getLogger(self.__class__.__name__)

    @abstractmethod
    def fetch_data(self, **params) -> pd.DataFrame:
        """Fetch data from source."""
        pass

    def validate_connection(self) -> bool:
        """Validate connection to data source."""
        pass

    def get_metadata(self) -> dict:
        """Get connector metadata."""
        pass
```

#### Pipeline System

```python
# Pipeline execution engine
class PipelineEngine:
    """Workflow orchestration engine."""

    def __init__(self):
        self.steps = []
        self.context = {}

    def add_step(self, step: PipelineStep):
        """Add step to pipeline."""
        self.steps.append(step)

    def execute(self, **kwargs) -> dict:
        """Execute pipeline."""
        results = {}
        for step in self.steps:
            try:
                result = step.execute(self.context)
                self.context.update(result)
                results[step.name] = {"status": "success", "result": result}
            except Exception as e:
                results[step.name] = {"status": "failed", "error": str(e)}
                if not step.continue_on_error:
                    break
        return results
```

#### Distributed Processing

```python
# Distributed processing abstraction
class DistributedProcessor:
    """Abstract distributed processing interface."""

    def __init__(self, backend: str = "ray"):
        self.backend = backend
        self.cluster = self._initialize_cluster()

    def process_distributed(
        self,
        data: Any,
        operation: callable,
        **kwargs
    ) -> Any:
        """Process data using distributed backend."""
        if self.backend == "ray":
            return self._process_ray(data, operation, **kwargs)
        elif self.backend == "dask":
            return self._process_dask(data, operation, **kwargs)
        else:
            raise ValueError(f"Unsupported backend: {self.backend}")
```

## Contributing Guidelines

### Code Style and Standards

#### Python Code Style

We follow PEP 8 with some modifications:

```python
# Good: Clear, readable code
def process_weather_data(location: str, days: int = 7) -> pd.DataFrame:
    """
    Process weather data for given location and time period.

    Parameters
    ----------
    location : str
        Location name or coordinates
    days : int, default 7
        Number of days to process

    Returns
    -------
    pd.DataFrame
        Processed weather data
    """
    # Validate inputs
    if not location:
        raise ValueError("Location must be provided")

    # Fetch data
    raw_data = fetch_weather_data(location, days)

    # Process and clean
    processed_data = clean_weather_data(raw_data)

    return processed_data

# Bad: Unclear, violates conventions
def proc_weather(loc,d=7):
    if not loc: raise ValueError("no loc")
    raw=fetch_weather(loc,d)
    return clean_weather(raw)
```

#### Type Hints

Use type hints for all function parameters and return values:

```python
from typing import Dict, List, Optional, Union, Any
import pandas as pd

def load_dataset(
    source: str,
    **kwargs: Any
) -> pd.DataFrame:
    """Load dataset from source."""
    pass

def process_data(
    df: pd.DataFrame,
    operations: List[str],
    config: Optional[Dict[str, Any]] = None
) -> pd.DataFrame:
    """Process dataframe with given operations."""
    pass
```

#### Documentation Standards

Use Google-style docstrings:

```python
def assess_data_quality(
    df: pd.DataFrame,
    detailed: bool = True,
    performance_metrics: bool = True
) -> Dict[str, Any]:
    """
    Assess overall data quality of a dataset.

    This function performs comprehensive quality assessment including
    completeness, consistency, accuracy, and performance metrics.

    Parameters
    ----------
    df : pd.DataFrame
        The dataset to assess
    detailed : bool, default True
        Whether to include detailed metrics
    performance_metrics : bool, default True
        Whether to include performance-related metrics

    Returns
    -------
    Dict[str, Any]
        Quality assessment results containing:
        - completeness_score: float between 0 and 1
        - missing_rate: float between 0 and 1
        - duplicate_rate: float between 0 and 1
        - data_types: dict of column types
        - outlier_count: int (if detailed=True)

    Examples
    --------
    >>> df = pd.DataFrame({'A': [1, 2, None], 'B': [4, 5, 6]})
    >>> quality = assess_data_quality(df)
    >>> print(f"Completeness: {quality['completeness_score']:.2%}")
    Completeness: 88.89%

    Raises
    ------
    ValueError
        If input is not a pandas DataFrame
    """
    if not isinstance(df, pd.DataFrame):
        raise ValueError("Input must be a pandas DataFrame")

    # Implementation here
    pass
```

### Testing Standards

#### Unit Tests

```python
import pytest
import pandas as pd
from unittest.mock import Mock, patch
from openmlcrawler.core.connectors.weather import WeatherConnector

class TestWeatherConnector:
    """Test cases for WeatherConnector."""

    @pytest.fixture
    def connector(self):
        """Create test connector instance."""
        return WeatherConnector(api_key="test_key")

    @pytest.fixture
    def sample_weather_data(self):
        """Sample weather data for testing."""
        return pd.DataFrame({
            "date": ["2024-01-01", "2024-01-02"],
            "temperature": [20.5, 22.1],
            "humidity": [65, 70]
        })

    def test_initialization(self, connector):
        """Test connector initialization."""
        assert connector.api_key == "test_key"
        assert connector.base_url is not None

    @patch('requests.Session.get')
    def test_fetch_weather_data_success(self, mock_get, connector, sample_weather_data):
        """Test successful weather data fetching."""
        # Mock API response
        mock_response = Mock()
        mock_response.json.return_value = {
            "forecast": [
                {"date": "2024-01-01", "temp": 20.5, "humidity": 65},
                {"date": "2024-01-02", "temp": 22.1, "humidity": 70}
            ]
        }
        mock_get.return_value = mock_response

        # Test the method
        result = connector.fetch_weather_data("New York", days=2)

        # Assertions
        assert isinstance(result, pd.DataFrame)
        assert len(result) == 2
        assert list(result.columns) == ["date", "temperature", "humidity"]

    def test_fetch_weather_data_invalid_location(self, connector):
        """Test error handling for invalid location."""
        with pytest.raises(ValueError, match="Location not found"):
            connector.fetch_weather_data("", days=1)

    @pytest.mark.parametrize("days,expected_length", [
        (1, 1),
        (7, 7),
        (30, 30)
    ])
    def test_fetch_weather_data_different_days(self, connector, days, expected_length):
        """Test fetching data for different time periods."""
        with patch('requests.Session.get') as mock_get:
            # Mock response with variable length
            mock_response = Mock()
            mock_response.json.return_value = {
                "forecast": [
                    {"date": f"2024-01-{i+1:02d}", "temp": 20 + i, "humidity": 60 + i}
                    for i in range(days)
                ]
            }
            mock_get.return_value = mock_response

            result = connector.fetch_weather_data("London", days=days)
            assert len(result) == expected_length
```

#### Integration Tests

```python
import pytest
import docker
from openmlcrawler.core.connectors.weather import WeatherConnector

class TestWeatherConnectorIntegration:
    """Integration tests for WeatherConnector."""

    @pytest.fixture(scope="class")
    def docker_compose(self):
        """Set up test environment with Docker Compose."""
        client = docker.from_env()

        # Start mock weather API service
        containers = client.containers.run(
            "mock-weather-api:latest",
            detach=True,
            ports={"8080/tcp": 8080}
        )

        yield containers

        # Cleanup
        containers.stop()
        containers.remove()

    def test_real_api_integration(self, docker_compose):
        """Test integration with real API (mocked)."""
        connector = WeatherConnector(api_key="integration_test_key")

        # This would test against a real (mocked) API
        result = connector.fetch_weather_data("New York", days=3)

        assert isinstance(result, pd.DataFrame)
        assert len(result) == 3
        assert "temperature" in result.columns
        assert "humidity" in result.columns

    def test_error_handling_integration(self, docker_compose):
        """Test error handling in integration scenario."""
        connector = WeatherConnector(api_key="invalid_key")

        with pytest.raises(Exception):  # Should raise appropriate exception
            connector.fetch_weather_data("Invalid City", days=1)
```

#### Test Coverage

Maintain test coverage above 80%:

```bash
# Run tests with coverage
pytest --cov=openmlcrawler --cov-report=html --cov-report=term

# Generate coverage report
coverage html
open htmlcov/index.html
```

### Pull Request Process

#### Before Submitting

1. **Run Tests**: Ensure all tests pass

   ```bash
   pytest tests/
   ```

2. **Check Code Quality**: Run linting and formatting

   ```bash
   flake8 openmlcrawler/
   black openmlcrawler/
   isort openmlcrawler/
   ```

3. **Update Documentation**: Add docstrings and update docs if needed

   ```bash
   python -m sphinx docs/ build/html
   ```

4. **Run Security Checks**: Check for security vulnerabilities

   ```bash
   bandit -r openmlcrawler/
   safety check
   ```

#### Pull Request Template

```markdown
## Description
Brief description of the changes made.

## Type of Change
- [ ] Bug fix (non-breaking change)
- [ ] New feature (non-breaking change)
- [ ] Breaking change
- [ ] Documentation update
- [ ] Refactoring

## Testing
- [ ] Unit tests added/updated
- [ ] Integration tests added/updated
- [ ] Manual testing performed
- [ ] All tests pass

## Checklist
- [ ] Code follows style guidelines
- [ ] Documentation updated
- [ ] Tests cover new functionality
- [ ] No security vulnerabilities introduced
- [ ] Backward compatibility maintained

## Additional Notes
Any additional information or context.
```

## Extending OpenML Crawler

### Adding New Connectors

#### 1. Create Connector Class

```python
from openmlcrawler.core.connectors.base import BaseConnector
import pandas as pd
from typing import Dict, Any, Optional

class CustomDataConnector(BaseConnector):
    """
    Connector for custom data source.
    """

    def __init__(self, api_key: str, base_url: str = "https://api.custom.com"):
        super().__init__()
        self.api_key = api_key
        self.base_url = base_url

        # Configure authentication
        self.session.headers.update({
            "Authorization": f"Bearer {api_key}",
            "User-Agent": "OpenMLCrawler/1.0"
        })

    def fetch_data(self, endpoint: str, **params) -> pd.DataFrame:
        """
        Fetch data from custom API.

        Parameters
        ----------
        endpoint : str
            API endpoint
        **params
            Query parameters

        Returns
        -------
        pd.DataFrame
            Fetched data
        """
        url = f"{self.base_url}/{endpoint}"

        response = self.session.get(url, params=params)
        response.raise_for_status()

        data = response.json()

        # Convert to DataFrame
        return pd.DataFrame(data['results'])

    def validate_connection(self) -> bool:
        """Validate connection to data source."""
        try:
            response = self.session.get(f"{self.base_url}/health")
            return response.status_code == 200
        except:
            return False

    def get_metadata(self) -> Dict[str, Any]:
        """Get connector metadata."""
        return {
            "name": "Custom Data Connector",
            "version": "1.0.0",
            "description": "Connector for custom data API",
            "supported_endpoints": ["users", "products", "orders"],
            "authentication": "API Key",
            "rate_limit": "1000 requests/hour"
        }
```

#### 2. Register Connector

```python
from openmlcrawler.core.connectors.registry import register_connector

# Register the connector
register_connector("custom_data", CustomDataConnector)
```

#### 3. Add Configuration

```python
# In configuration file
connectors:
  custom_data:
    api_key: "your_api_key"
    base_url: "https://api.custom.com"
    timeout: 30
    retry_attempts: 3
```

#### 4. Create Tests

```python
import pytest
from openmlcrawler.core.connectors.custom import CustomDataConnector

class TestCustomDataConnector:
    """Test cases for CustomDataConnector."""

    @pytest.fixture
    def connector(self):
        return CustomDataConnector(api_key="test_key")

    def test_fetch_data(self, connector):
        """Test data fetching."""
        with patch('requests.Session.get') as mock_get:
            mock_response = Mock()
            mock_response.json.return_value = {
                "results": [
                    {"id": 1, "name": "Item 1"},
                    {"id": 2, "name": "Item 2"}
                ]
            }
            mock_get.return_value = mock_response

            result = connector.fetch_data("items")

            assert isinstance(result, pd.DataFrame)
            assert len(result) == 2
            assert list(result.columns) == ["id", "name"]
```

### Adding New Processors

#### 1. Create Processor Class

```python
from openmlcrawler.core.processors.base import BaseProcessor
import pandas as pd
from typing import Dict, Any, Optional

class SentimentAnalysisProcessor(BaseProcessor):
    """
    Processor for sentiment analysis.
    """

    def __init__(self, model_name: str = "vader"):
        super().__init__()
        self.model_name = model_name
        self.model = self._load_model()

    def _load_model(self):
        """Load sentiment analysis model."""
        if self.model_name == "vader":
            from nltk.sentiment.vader import SentimentIntensityAnalyzer
            return SentimentIntensityAnalyzer()
        elif self.model_name == "textblob":
            from textblob import TextBlob
            return TextBlob
        else:
            raise ValueError(f"Unsupported model: {self.model_name}")

    def process(self, df: pd.DataFrame, text_column: str = "text") -> pd.DataFrame:
        """
        Add sentiment analysis to dataframe.

        Parameters
        ----------
        df : pd.DataFrame
            Input dataframe
        text_column : str, default "text"
            Column containing text to analyze

        Returns
        -------
        pd.DataFrame
            Dataframe with sentiment columns added
        """
        if text_column not in df.columns:
            raise ValueError(f"Column '{text_column}' not found in dataframe")

        df = df.copy()

        # Apply sentiment analysis
        sentiments = []
        for text in df[text_column]:
            if pd.isna(text):
                sentiment = {"compound": 0, "pos": 0, "neu": 0, "neg": 0}
            else:
                if self.model_name == "vader":
                    sentiment = self.model.polarity_scores(str(text))
                elif self.model_name == "textblob":
                    blob = self.model(str(text))
                    sentiment = {
                        "compound": blob.sentiment.polarity,
                        "pos": max(0, blob.sentiment.polarity),
                        "neu": 1 - abs(blob.sentiment.polarity),
                        "neg": max(0, -blob.sentiment.polarity)
                    }

            sentiments.append(sentiment)

        # Add sentiment columns
        sentiment_df = pd.DataFrame(sentiments)
        df = pd.concat([df, sentiment_df], axis=1)

        # Add sentiment category
        df['sentiment_category'] = pd.cut(
            df['compound'],
            bins=[-1, -0.1, 0.1, 1],
            labels=['negative', 'neutral', 'positive']
        )

        return df

    def get_metadata(self) -> Dict[str, Any]:
        """Get processor metadata."""
        return {
            "name": "Sentiment Analysis Processor",
            "version": "1.0.0",
            "description": "Adds sentiment analysis to text data",
            "supported_models": ["vader", "textblob"],
            "input_columns": ["text"],
            "output_columns": ["compound", "pos", "neu", "neg", "sentiment_category"]
        }
```

#### 2. Register Processor

```python
from openmlcrawler.core.processors.registry import register_processor

# Register the processor
register_processor("sentiment_analysis", SentimentAnalysisProcessor)
```

#### 3. Add to Pipeline

```yaml
# In pipeline configuration
steps:
  - name: "sentiment_analysis"
    type: "processor"
    processor: "sentiment_analysis"
    params:
      text_column: "tweet_text"
      model_name: "vader"
```

### Adding New Analytics Modules

#### 1. Create Analytics Class

```python
from openmlcrawler.core.analytics.base import BaseAnalytics
import pandas as pd
import numpy as np
from typing import Dict, Any, Optional
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler

class AnomalyDetectionAnalytics(BaseAnalytics):
    """
    Anomaly detection analytics module.
    """

    def __init__(self, method: str = "isolation_forest", **kwargs):
        super().__init__()
        self.method = method
        self.model = None
        self.scaler = StandardScaler()
        self.kwargs = kwargs

    def fit(self, df: pd.DataFrame, feature_columns: list = None) -> 'AnomalyDetectionAnalytics':
        """
        Fit anomaly detection model.

        Parameters
        ----------
        df : pd.DataFrame
            Training data
        feature_columns : list, optional
            Columns to use for anomaly detection

        Returns
        -------
        AnomalyDetectionAnalytics
            Fitted model
        """
        if feature_columns is None:
            # Use numeric columns
            feature_columns = df.select_dtypes(include=[np.number]).columns.tolist()

        X = df[feature_columns].dropna()

        # Scale features
        X_scaled = self.scaler.fit_transform(X)

        # Fit anomaly detection model
        if self.method == "isolation_forest":
            self.model = IsolationForest(
                contamination=0.1,
                random_state=42,
                **self.kwargs
            )
        else:
            raise ValueError(f"Unsupported method: {self.method}")

        self.model.fit(X_scaled)
        return self

    def predict(self, df: pd.DataFrame, feature_columns: list = None) -> pd.Series:
        """
        Predict anomalies in data.

        Parameters
        ----------
        df : pd.DataFrame
            Data to analyze
        feature_columns : list, optional
            Columns to use for prediction

        Returns
        -------
        pd.Series
            Anomaly predictions (-1 for anomaly, 1 for normal)
        """
        if self.model is None:
            raise ValueError("Model must be fitted before prediction")

        if feature_columns is None:
            feature_columns = df.select_dtypes(include=[np.number]).columns.tolist()

        X = df[feature_columns].dropna()
        X_scaled = self.scaler.transform(X)

        predictions = self.model.predict(X_scaled)

        # Return series with same index as input
        result = pd.Series(index=df.index, dtype=int)
        result.loc[X.index] = predictions

        return result

    def detect_anomalies(
        self,
        df: pd.DataFrame,
        feature_columns: list = None,
        threshold: float = 0.5
    ) -> pd.DataFrame:
        """
        Detect anomalies with confidence scores.

        Parameters
        ----------
        df : pd.DataFrame
            Data to analyze
        feature_columns : list, optional
            Columns to use
        threshold : float, default 0.5
            Confidence threshold

        Returns
        -------
        pd.DataFrame
            DataFrame with anomaly information
        """
        if self.method == "isolation_forest":
            # Get anomaly scores
            X = df[feature_columns].dropna() if feature_columns else df.select_dtypes(include=[np.number]).dropna()
            X_scaled = self.scaler.transform(X)

            # Decision function gives anomaly score
            scores = self.model.decision_function(X_scaled)
            predictions = self.model.predict(X_scaled)

            result_df = df.copy()
            result_df['anomaly_score'] = np.nan
            result_df['is_anomaly'] = False

            result_df.loc[X.index, 'anomaly_score'] = -scores  # Convert to anomaly score
            result_df.loc[X.index, 'is_anomaly'] = predictions == -1

            return result_df

        else:
            raise ValueError(f"Anomaly scoring not supported for method: {self.method}")

    def get_metadata(self) -> Dict[str, Any]:
        """Get analytics module metadata."""
        return {
            "name": "Anomaly Detection Analytics",
            "version": "1.0.0",
            "description": "Detects anomalies in multivariate data",
            "supported_methods": ["isolation_forest"],
            "parameters": self.kwargs
        }
```

#### 2. Register Analytics Module

```python
from openmlcrawler.core.analytics.registry import register_analytics

# Register the analytics module
register_analytics("anomaly_detection", AnomalyDetectionAnalytics)
```

#### 3. Use in Analysis Pipeline

```python
from openmlcrawler.core.analytics import AnalyticsPipeline

# Create analytics pipeline
pipeline = AnalyticsPipeline()

# Add anomaly detection
pipeline.add_analytics(
    "anomaly_detection",
    method="isolation_forest",
    contamination=0.05
)

# Fit on training data
pipeline.fit(training_data, feature_columns=["feature1", "feature2", "feature3"])

# Detect anomalies in new data
results = pipeline.analyze(new_data)

# Get anomaly information
anomalies = results["anomaly_detection"]
print(f"Detected {anomalies['is_anomaly'].sum()} anomalies")
print(f"Average anomaly score: {anomalies['anomaly_score'].mean():.3f}")
```

## Performance Optimization

### Profiling and Benchmarking

#### Code Profiling

```python
import cProfile
import pstats
from io import StringIO

def profile_function(func, *args, **kwargs):
    """Profile a function's performance."""
    pr = cProfile.Profile()
    pr.enable()

    result = func(*args, **kwargs)

    pr.disable()
    s = StringIO()
    sortby = 'cumulative'
    ps = pstats.Stats(pr, stream=s).sort_stats(sortby)
    ps.print_stats()
    print(s.getvalue())

    return result

# Profile data loading
profile_function(load_dataset, "weather", location="New York", days=30)
```

#### Memory Profiling

```python
from memory_profiler import profile, memory_usage
import gc

@profile
def load_large_dataset():
    """Load and process large dataset with memory profiling."""
    df = load_dataset("large_dataset_source")
    processed_df = clean_data(df)
    return processed_df

# Monitor memory usage
mem_usage = memory_usage(load_large_dataset, interval=0.1)
print(f"Peak memory usage: {max(mem_usage):.2f} MB")

# Force garbage collection
gc.collect()
```

#### Benchmarking

```python
import time
from openmlcrawler.core.benchmark import BenchmarkSuite

# Create benchmark suite
benchmark = BenchmarkSuite()

@benchmark.benchmark(name="data_loading", iterations=5)
def benchmark_data_loading():
    """Benchmark data loading performance."""
    return load_dataset("weather", location="New York", days=30)

@benchmark.benchmark(name="data_cleaning", iterations=5)
def benchmark_data_cleaning():
    """Benchmark data cleaning performance."""
    df = load_dataset("weather", location="New York", days=30)
    return clean_data(df)

# Run benchmarks
results = benchmark.run_all()

# Print results
for name, result in results.items():
    print(f"{name}:")
    print(f"  Average time: {result['avg_time']:.3f}s")
    print(f"  Min time: {result['min_time']:.3f}s")
    print(f"  Max time: {result['max_time']:.3f}s")
    print(f"  Standard deviation: {result['std_time']:.3f}s")
```

### Optimization Techniques

#### Vectorization

```python
import numpy as np
import pandas as pd

# Bad: Iterating over rows
def slow_processing(df):
    results = []
    for idx, row in df.iterrows():
        result = row['value1'] * row['value2'] + row['value3']
        results.append(result)
    return pd.Series(results)

# Good: Vectorized operations
def fast_processing(df):
    return df['value1'] * df['value2'] + df['value3']

# Even better: Using numpy
def numpy_processing(df):
    values = df[['value1', 'value2', 'value3']].values
    return np.sum(values[:, :2] * values[:, 2:], axis=1)
```

#### Memory Optimization

```python
import pandas as pd

# Use appropriate dtypes
def optimize_dataframe(df):
    """Optimize dataframe memory usage."""
    df = df.copy()

    # Convert object columns to category if appropriate
    for col in df.select_dtypes(include=['object']):
        if df[col].nunique() / len(df) < 0.5:  # Less than 50% unique values
            df[col] = df[col].astype('category')

    # Use smaller numeric dtypes
    for col in df.select_dtypes(include=['int64']):
        if df[col].min() >= 0:
            if df[col].max() < 2**8:
                df[col] = df[col].astype('uint8')
            elif df[col].max() < 2**16:
                df[col] = df[col].astype('uint16')
            elif df[col].max() < 2**32:
                df[col] = df[col].astype('uint32')

    for col in df.select_dtypes(include=['float64']):
        # Check if float32 is sufficient
        if (df[col].astype('float32') == df[col]).all():
            df[col] = df[col].astype('float32')

    return df

# Chunked processing for large files
def process_large_file(file_path, chunk_size=10000):
    """Process large files in chunks."""
    results = []

    for chunk in pd.read_csv(file_path, chunksize=chunk_size):
        # Process chunk
        processed_chunk = process_data(chunk)
        results.append(processed_chunk)

        # Clear memory
        del chunk
        gc.collect()

    return pd.concat(results, ignore_index=True)
```

#### Parallel Processing

```python
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
import multiprocessing as mp

def parallel_processing(df, func, num_workers=None):
    """Process dataframe in parallel."""
    if num_workers is None:
        num_workers = mp.cpu_count()

    # Split dataframe into chunks
    chunks = np.array_split(df, num_workers)

    with ProcessPoolExecutor(max_workers=num_workers) as executor:
        # Process chunks in parallel
        futures = [executor.submit(func, chunk) for chunk in chunks]

        # Collect results
        results = [future.result() for future in futures]

    return pd.concat(results, ignore_index=True)

# Example usage
def process_chunk(chunk):
    """Process a chunk of data."""
    # Your processing logic here
    return clean_data(chunk)

# Process in parallel
result = parallel_processing(large_df, process_chunk, num_workers=4)
```

## Security Best Practices

### Secure Coding Guidelines

#### Input Validation

```python
from typing import Any, Dict
import re

def validate_api_key(api_key: str) -> bool:
    """Validate API key format."""
    if not isinstance(api_key, str):
        return False

    # Check length
    if len(api_key) < 20 or len(api_key) > 100:
        return False

    # Check format (alphanumeric + special chars)
    pattern = r'^[a-zA-Z0-9\-_\.]+$'
    return bool(re.match(pattern, api_key))

def sanitize_sql_query(query: str, allowed_tables: list) -> str:
    """Sanitize SQL query to prevent injection."""
    # Use parameterized queries instead of string formatting
    # This is a simplified example - use proper ORM or prepared statements
    pass

def validate_url(url: str) -> bool:
    """Validate URL format and safety."""
    from urllib.parse import urlparse

    try:
        parsed = urlparse(url)

        # Check scheme
        if parsed.scheme not in ['http', 'https']:
            return False

        # Check for suspicious patterns
        suspicious_patterns = [
            r'\.\.',  # Directory traversal
            r'<script',  # XSS attempts
            r'union.*select',  # SQL injection
        ]

        for pattern in suspicious_patterns:
            if re.search(pattern, url, re.IGNORECASE):
                return False

        return True

    except:
        return False
```

#### Secure Configuration

```python
import os
from pathlib import Path
import json
from cryptography.fernet import Fernet

class SecureConfig:
    """Secure configuration management."""

    def __init__(self, config_path: str, key_path: str = None):
        self.config_path = Path(config_path)
        self.key_path = Path(key_path) if key_path else None
        self.cipher = None

        if self.key_path and self.key_path.exists():
            with open(self.key_path, 'rb') as f:
                key = f.read()
            self.cipher = Fernet(key)
        elif self.key_path:
            # Generate new key
            key = Fernet.generate_key()
            with open(self.key_path, 'wb') as f:
                f.write(key)
            self.cipher = Fernet(key)

    def save_config(self, config: Dict[str, Any], encrypt_sensitive: bool = True):
        """Save configuration securely."""
        config_to_save = config.copy()

        if encrypt_sensitive and self.cipher:
            sensitive_fields = ['api_key', 'password', 'secret', 'token']

            for key, value in config_to_save.items():
                if any(field in key.lower() for field in sensitive_fields):
                    if isinstance(value, str):
                        config_to_save[key] = self.cipher.encrypt(value.encode()).decode()

        with open(self.config_path, 'w') as f:
            json.dump(config_to_save, f, indent=2)

    def load_config(self) -> Dict[str, Any]:
        """Load configuration securely."""
        with open(self.config_path, 'r') as f:
            config = json.load(f)

        if self.cipher:
            sensitive_fields = ['api_key', 'password', 'secret', 'token']

            for key, value in config.items():
                if any(field in key.lower() for field in sensitive_fields):
                    if isinstance(value, str):
                        try:
                            config[key] = self.cipher.decrypt(value.encode()).decode()
                        except:
                            # If decryption fails, keep original value
                            pass

        return config
```

#### Secure API Design

```python
from flask import Flask, request, jsonify
import jwt
import datetime
from functools import wraps
import hashlib
import secrets

app = Flask(__name__)
app.config['SECRET_KEY'] = secrets.token_hex(32)

# Rate limiting
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

limiter = Limiter(
    app=app,
    key_func=get_remote_address,
    default_limits=["200 per day", "50 per hour"]
)

def token_required(f):
    """Decorator for token-based authentication."""
    @wraps(f)
    def decorated(*args, **kwargs):
        token = request.headers.get('Authorization')

        if not token:
            return jsonify({'message': 'Token is missing'}), 401

        try:
            # Remove 'Bearer ' prefix
            token = token.replace('Bearer ', '')
            data = jwt.decode(token, app.config['SECRET_KEY'], algorithms=['HS256'])
        except jwt.ExpiredSignatureError:
            return jsonify({'message': 'Token has expired'}), 401
        except jwt.InvalidTokenError:
            return jsonify({'message': 'Token is invalid'}), 401

        return f(*args, **kwargs)
    return decorated

def generate_api_key(user_id: str) -> str:
    """Generate secure API key."""
    # Use cryptographically secure random generation
    random_part = secrets.token_hex(16)
    user_hash = hashlib.sha256(user_id.encode()).hexdigest()[:8]

    return f"{user_hash}_{random_part}"

@app.route('/api/data', methods=['GET'])
@limiter.limit("10 per minute")
@token_required
def get_data():
    """Secure API endpoint for data retrieval."""
    # Validate and sanitize inputs
    source = request.args.get('source', '')
    if not validate_url(source):
        return jsonify({'error': 'Invalid source URL'}), 400

    limit = request.args.get('limit', 100, type=int)
    if limit < 1 or limit > 1000:
        return jsonify({'error': 'Limit must be between 1 and 1000'}), 400

    try:
        # Process request
        df = load_dataset(source)
        result = df.head(limit).to_dict('records')

        return jsonify({
            'data': result,
            'count': len(result),
            'timestamp': datetime.datetime.utcnow().isoformat()
        })

    except Exception as e:
        app.logger.error(f"Error processing request: {e}")
        return jsonify({'error': 'Internal server error'}), 500

@app.route('/api/auth/login', methods=['POST'])
@limiter.limit("5 per minute")
def login():
    """User authentication endpoint."""
    data = request.get_json()

    if not data or not data.get('username') or not data.get('password'):
        return jsonify({'message': 'Missing credentials'}), 400

    # Validate credentials (implement proper authentication)
    user = authenticate_user(data['username'], data['password'])

    if user:
        token = jwt.encode({
            'user_id': user['id'],
            'username': user['username'],
            'exp': datetime.datetime.utcnow() + datetime.timedelta(hours=24)
        }, app.config['SECRET_KEY'], algorithm='HS256')

        return jsonify({'token': token})

    return jsonify({'message': 'Invalid credentials'}), 401

if __name__ == '__main__':
    app.run(ssl_context='adhoc')  # Use HTTPS in production
```

## Release Process

### Version Management

We use semantic versioning (MAJOR.MINOR.PATCH):

- **MAJOR**: Breaking changes
- **MINOR**: New features, backward compatible
- **PATCH**: Bug fixes, backward compatible

```bash
# Update version
bump2version patch  # For bug fixes
bump2version minor  # For new features
bump2version major  # For breaking changes

# Create release
git tag v1.2.3
git push origin v1.2.3

# Build and publish
python setup.py sdist bdist_wheel
twine upload dist/*
```

### Release Checklist

- [ ] All tests pass
- [ ] Code coverage > 80%
- [ ] No security vulnerabilities
- [ ] Documentation updated
- [ ] Changelog updated
- [ ] Version bumped
- [ ] Release notes written
- [ ] CI/CD pipeline passes
- [ ] Manual testing completed
- [ ] Backward compatibility verified

### Continuous Integration

```yaml
# .github/workflows/ci.yml
name: CI

on:
  push:
    branches: [ main, develop ]
  pull_request:
    branches: [ main ]

jobs:
  test:
    runs-on: ubuntu-latest
    strategy:
      matrix:
        python-version: [3.8, 3.9, "3.10", "3.11"]

    steps:
    - uses: actions/checkout@v3
    - name: Set up Python ${{ matrix.python-version }}
      uses: actions/setup-python@v4
      with:
        python-version: ${{ matrix.python-version }}

    - name: Install dependencies
      run: |
        python -m pip install --upgrade pip
        pip install -r requirements-dev.txt
        pip install -e .

    - name: Run tests
      run: |
        pytest --cov=openmlcrawler --cov-report=xml

    - name: Upload coverage
      uses: codecov/codecov-action@v3
      with:
        file: ./coverage.xml

  lint:
    runs-on: ubuntu-latest
    steps:
    - uses: actions/checkout@v3
    - name: Set up Python
      uses: actions/setup-python@v4
      with:
        python-version: '3.10'

    - name: Install linting tools
      run: |
        pip install flake8 black isort mypy

    - name: Run linters
      run: |
        flake8 openmlcrawler/
        black --check openmlcrawler/
        isort --check-only openmlcrawler/
        mypy openmlcrawler/

  security:
    runs-on: ubuntu-latest
    steps:
    - uses: actions/checkout@v3
    - name: Set up Python
      uses: actions/setup-python@v4
      with:
        python-version: '3.10'

    - name: Run security checks
      run: |
        pip install bandit safety
        bandit -r openmlcrawler/
        safety check
```

This development guide provides comprehensive information for contributing to and extending OpenML Crawler. The framework is designed to be modular and extensible, making it easy for developers to add new functionality while maintaining code quality and security standards.
