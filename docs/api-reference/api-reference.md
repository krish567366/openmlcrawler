# API Reference

This section provides comprehensive API documentation for all OpenML Crawler modules, classes, and functions.

## Core API

### `openmlcrawler.load_dataset()`

Load data from various sources using built-in connectors.

```python
def load_dataset(
    source: str,
    **kwargs
) -> pd.DataFrame:
    """
    Load dataset from specified source.

    Parameters
    ----------
    source : str
        Data source identifier. Supported values:
        - 'weather': Weather data
        - 'twitter'/'x': Twitter/X data
        - 'reddit': Reddit data
        - 'facebook': Facebook data
        - 'us_gov': US Government data
        - 'eu_gov': EU Open Data
        - 'uk_gov': UK Government data
        - 'india_gov': Indian Government data
        - URL: Direct web URL
        - File path: Local file path

    **kwargs
        Source-specific parameters

    Returns
    -------
    pd.DataFrame
        Loaded dataset

    Examples
    --------
    >>> # Weather data
    >>> df = load_dataset("weather", location="New York", days=7)
    >>>
    >>> # Social media data
    >>> df = load_dataset("twitter", query="machine learning", max_results=100)
    >>>
    >>> # Government data
    >>> df = load_dataset("us_gov", query="healthcare", limit=50)
    """
```

### `openmlcrawler.crawl_and_prepare()`

Crawl data from web sources and prepare it for analysis.

```python
def crawl_and_prepare(
    source: str,
    type: str = "auto",
    encoding: str = "auto",
    headers: dict = None,
    timeout: int = 30,
    **kwargs
) -> pd.DataFrame:
    """
    Crawl and prepare data from web sources.

    Parameters
    ----------
    source : str
        URL or file path to crawl
    type : str, default "auto"
        Data type: "csv", "json", "html", "xml", "auto"
    encoding : str, default "auto"
        Text encoding, "auto" for automatic detection
    headers : dict, optional
        HTTP headers for requests
    timeout : int, default 30
        Request timeout in seconds
    **kwargs
        Additional parameters for data parsing

    Returns
    -------
    pd.DataFrame
        Processed dataset

    Examples
    --------
    >>> # CSV data
    >>> df = crawl_and_prepare("https://data.example.com/data.csv", type="csv")
    >>>
    >>> # JSON API
    >>> df = crawl_and_prepare("https://api.example.com/data", type="json")
    >>>
    >>> # HTML table
    >>> df = crawl_and_prepare("https://example.com/table.html", type="html", table_index=0)
    """
```

### `openmlcrawler.prepare_for_ml()`

Prepare data for machine learning by cleaning, normalizing, and splitting.

```python
def prepare_for_ml(
    df: pd.DataFrame,
    target_column: str = None,
    test_size: float = 0.2,
    normalize: bool = True,
    handle_missing: str = "auto",
    remove_duplicates: bool = True,
    random_state: int = 42
) -> tuple:
    """
    Prepare dataset for machine learning.

    Parameters
    ----------
    df : pd.DataFrame
        Input dataset
    target_column : str, optional
        Target column for supervised learning
    test_size : float, default 0.2
        Test set proportion
    normalize : bool, default True
        Whether to normalize features
    handle_missing : str, default "auto"
        Missing value strategy: "auto", "drop", "mean", "median", "mode"
    remove_duplicates : bool, default True
        Whether to remove duplicate rows
    random_state : int, default 42
        Random state for reproducibility

    Returns
    -------
    tuple
        (X, y, X_train, X_test, y_train, y_test) for supervised learning
        (X, X_train, X_test) for unsupervised learning

    Examples
    --------
    >>> # Supervised learning
    >>> X, y, X_train, X_test, y_train, y_test = prepare_for_ml(
    ...     df, target_column="price", test_size=0.3
    ... )
    >>>
    >>> # Unsupervised learning
    >>> X, X_train, X_test = prepare_for_ml(df, normalize=True)
    """
```

## Data Quality Module

### `openmlcrawler.assess_data_quality()`

Comprehensive data quality assessment.

```python
def assess_data_quality(
    df: pd.DataFrame,
    detailed: bool = True,
    performance_metrics: bool = True
) -> dict:
    """
    Assess overall data quality.

    Parameters
    ----------
    df : pd.DataFrame
        Dataset to assess
    detailed : bool, default True
        Include detailed metrics
    performance_metrics : bool, default True
        Include performance-related metrics

    Returns
    -------
    dict
        Quality assessment results

    Examples
    --------
    >>> quality = assess_data_quality(df)
    >>> print(f"Completeness: {quality['completeness_score']:.2%}")
    >>> print(f"Missing rate: {quality['missing_rate']:.2%}")
    >>> print(f"Duplicate rate: {quality['duplicate_rate']:.2%}")
    """
```

### `DataCleaner` Class

Advanced data cleaning utilities.

```python
class DataCleaner:
    """
    Advanced data cleaning and preprocessing utilities.
    """

    def __init__(self, config: dict = None):
        """
        Initialize data cleaner.

        Parameters
        ----------
        config : dict, optional
            Configuration parameters
        """

    def handle_missing(
        self,
        df: pd.DataFrame,
        strategy: str = "auto",
        columns: list = None
    ) -> pd.DataFrame:
        """
        Handle missing values in dataset.

        Parameters
        ----------
        df : pd.DataFrame
            Input dataset
        strategy : str, default "auto"
            Strategy: "auto", "drop", "mean", "median", "mode", "interpolate"
        columns : list, optional
            Specific columns to process

        Returns
        -------
        pd.DataFrame
            Dataset with handled missing values
        """

    def remove_outliers(
        self,
        df: pd.DataFrame,
        method: str = "iqr",
        threshold: float = 1.5,
        columns: list = None
    ) -> pd.DataFrame:
        """
        Remove outliers from dataset.

        Parameters
        ----------
        df : pd.DataFrame
            Input dataset
        method : str, default "iqr"
            Method: "iqr", "zscore", "isolation_forest"
        threshold : float, default 1.5
            Outlier threshold
        columns : list, optional
            Specific columns to process

        Returns
        -------
        pd.DataFrame
            Dataset with outliers removed
        """

    def clean_text_columns(
        self,
        df: pd.DataFrame,
        columns: list = None,
        operations: list = None
    ) -> pd.DataFrame:
        """
        Clean text columns.

        Parameters
        ----------
        df : pd.DataFrame
            Input dataset
        columns : list, optional
            Text columns to clean
        operations : list, optional
            Cleaning operations to apply

        Returns
        -------
        pd.DataFrame
            Dataset with cleaned text columns
        """

    def standardize_formats(
        self,
        df: pd.DataFrame,
        date_columns: list = None,
        numeric_columns: list = None
    ) -> pd.DataFrame:
        """
        Standardize data formats.

        Parameters
        ----------
        df : pd.DataFrame
            Input dataset
        date_columns : list, optional
            Date columns to standardize
        numeric_columns : list, optional
            Numeric columns to standardize

        Returns
        -------
        pd.DataFrame
            Dataset with standardized formats
        """
```

## Privacy & Security Module

### `openmlcrawler.detect_pii()`

Detect personally identifiable information.

```python
def detect_pii(
    df: pd.DataFrame,
    columns: list = None,
    sensitivity: str = "medium"
) -> dict:
    """
    Detect personally identifiable information (PII).

    Parameters
    ----------
    df : pd.DataFrame
        Dataset to scan
    columns : list, optional
        Specific columns to scan
    sensitivity : str, default "medium"
        Detection sensitivity: "low", "medium", "high"

    Returns
    -------
    dict
        PII detection results by column

    Examples
    --------
    >>> pii_results = detect_pii(df)
    >>> for column, pii_types in pii_results.items():
    ...     if pii_types:
    ...         print(f"{column}: {', '.join(pii_types)}")
    """
```

### `openmlcrawler.anonymize_data()`

Anonymize sensitive data.

```python
def anonymize_data(
    df: pd.DataFrame,
    methods: dict = None,
    **kwargs
) -> pd.DataFrame:
    """
    Anonymize sensitive data in dataset.

    Parameters
    ----------
    df : pd.DataFrame
        Dataset to anonymize
    methods : dict, optional
        Anonymization methods by column
    **kwargs
        Additional anonymization parameters

    Returns
    -------
    pd.DataFrame
        Anonymized dataset

    Examples
    --------
    >>> # General anonymization
    >>> anon_df = anonymize_data(df, method="hash")
    >>>
    >>> # Column-specific methods
    >>> anon_df = anonymize_data(df, methods={
    ...     "email": "mask",
    ...     "phone": "redact",
    ...     "name": "pseudonymize"
    ... })
    """
```

### `DataEncryptor` Class

Data encryption utilities.

```python
class DataEncryptor:
    """
    Data encryption and decryption utilities.
    """

    def __init__(
        self,
        algorithm: str = "AES-256-GCM",
        key_rotation_days: int = 30
    ):
        """
        Initialize data encryptor.

        Parameters
        ----------
        algorithm : str, default "AES-256-GCM"
            Encryption algorithm
        key_rotation_days : int, default 30
            Key rotation interval in days
        """

    def encrypt_dataframe(
        self,
        df: pd.DataFrame,
        columns: list,
        key_id: str = None
    ) -> pd.DataFrame:
        """
        Encrypt specified columns in dataframe.

        Parameters
        ----------
        df : pd.DataFrame
            Dataset to encrypt
        columns : list
            Columns to encrypt
        key_id : str, optional
            Encryption key identifier

        Returns
        -------
        pd.DataFrame
            Dataset with encrypted columns
        """

    def decrypt_dataframe(
        self,
        encrypted_data_path: str,
        key_id: str
    ) -> pd.DataFrame:
        """
        Decrypt encrypted dataframe.

        Parameters
        ----------
        encrypted_data_path : str
            Path to encrypted data
        key_id : str
            Decryption key identifier

        Returns
        -------
        pd.DataFrame
            Decrypted dataset
        """
```

## Search & Discovery Module

### `openmlcrawler.search_open_data()`

Search across multiple open data platforms.

```python
def search_open_data(
    query: str,
    max_results: int = 20,
    sources: list = None,
    **kwargs
) -> list:
    """
    Search for open datasets across multiple platforms.

    Parameters
    ----------
    query : str
        Search query
    max_results : int, default 20
        Maximum results to return
    sources : list, optional
        Specific sources to search
    **kwargs
        Source-specific parameters

    Returns
    -------
    list
        List of search results

    Examples
    --------
    >>> results = search_open_data("climate change", max_results=10)
    >>> for result in results:
    ...     print(f"{result['title']} - {result['source']}")
    ...     print(f"URL: {result['url']}")
    """
```

### `SmartSearchEngine` Class

AI-powered dataset search and discovery.

```python
class SmartSearchEngine:
    """
    AI-powered search engine for datasets.
    """

    def __init__(self, config: dict = None):
        """
        Initialize smart search engine.

        Parameters
        ----------
        config : dict, optional
            Configuration parameters
        """

    def index_dataset(
        self,
        df: pd.DataFrame,
        dataset_id: str,
        metadata: dict = None
    ):
        """
        Index dataset for search.

        Parameters
        ----------
        df : pd.DataFrame
            Dataset to index
        dataset_id : str
            Unique dataset identifier
        metadata : dict, optional
            Additional metadata
        """

    def search_datasets(
        self,
        query: str,
        top_k: int = 5,
        filters: dict = None
    ) -> list:
        """
        Search for datasets using natural language.

        Parameters
        ----------
        query : str
            Natural language search query
        top_k : int, default 5
            Number of results to return
        filters : dict, optional
            Search filters

        Returns
        -------
        list
            Search results with similarity scores
        """
```

## Cloud Integration Module

### Cloud Connector Functions

```python
def create_aws_connector(bucket_name: str, **kwargs) -> AWSConnector:
    """
    Create AWS S3 connector.

    Parameters
    ----------
    bucket_name : str
        S3 bucket name
    **kwargs
        Additional AWS configuration

    Returns
    -------
    AWSConnector
        Configured AWS connector
    """

def create_gcs_connector(bucket_name: str, **kwargs) -> GCSConnector:
    """
    Create Google Cloud Storage connector.

    Parameters
    ----------
    bucket_name : str
        GCS bucket name
    **kwargs
        Additional GCS configuration

    Returns
    -------
    GCSConnector
        Configured GCS connector
    """

def create_azure_connector(container_name: str, **kwargs) -> AzureConnector:
    """
    Create Azure Blob Storage connector.

    Parameters
    ----------
    container_name : str
        Azure container name
    **kwargs
        Additional Azure configuration

    Returns
    -------
    AzureConnector
        Configured Azure connector
    """
```

### `CloudManager` Class

Unified cloud storage management.

```python
class CloudManager:
    """
    Unified cloud storage manager.
    """

    def __init__(self, config: dict = None):
        """
        Initialize cloud manager.

        Parameters
        ----------
        config : dict, optional
            Cloud configuration
        """

    def upload_to_providers(
        self,
        df: pd.DataFrame,
        providers: list,
        object_name: str,
        **kwargs
    ) -> dict:
        """
        Upload dataset to multiple cloud providers.

        Parameters
        ----------
        df : pd.DataFrame
            Dataset to upload
        providers : list
            List of cloud providers
        object_name : str
            Object name/key
        **kwargs
            Provider-specific parameters

        Returns
        -------
        dict
            Upload results by provider
        """

    def transfer_between_providers(
        self,
        source_provider: str,
        source_path: str,
        dest_provider: str,
        dest_path: str
    ):
        """
        Transfer data between cloud providers.

        Parameters
        ----------
        source_provider : str
            Source cloud provider
        source_path : str
            Source object path
        dest_provider : str
            Destination cloud provider
        dest_path : str
            Destination object path
        """
```

## Workflow Orchestration Module

### `openmlcrawler.execute_workflow_from_file()`

Execute workflow from YAML configuration.

```python
def execute_workflow_from_file(
    workflow_path: str,
    parameters: dict = None,
    **kwargs
) -> dict:
    """
    Execute workflow from YAML file.

    Parameters
    ----------
    workflow_path : str
        Path to workflow YAML file
    parameters : dict, optional
        Workflow parameters
    **kwargs
        Additional execution options

    Returns
    -------
    dict
        Workflow execution results

    Examples
    --------
    >>> result = execute_workflow_from_file("workflow.yaml")
    >>> print(f"Status: {result['status']}")
    >>> print(f"Execution time: {result['execution_time']:.2f}s")
    """
```

### `WorkflowEngine` Class

Advanced workflow orchestration.

```python
class WorkflowEngine:
    """
    Advanced workflow orchestration engine.
    """

    def __init__(self, config: dict = None):
        """
        Initialize workflow engine.

        Parameters
        ----------
        config : dict, optional
            Engine configuration
        """

    def load_workflow(self, workflow_path: str):
        """
        Load workflow from file.

        Parameters
        ----------
        workflow_path : str
            Path to workflow definition
        """

    def execute_workflow(
        self,
        parameters: dict = None,
        async_execution: bool = False
    ) -> dict:
        """
        Execute loaded workflow.

        Parameters
        ----------
        parameters : dict, optional
            Execution parameters
        async_execution : bool, default False
            Execute asynchronously

        Returns
        -------
        dict
            Execution results
        """

    def get_workflow_status(self, execution_id: str) -> dict:
        """
        Get workflow execution status.

        Parameters
        ----------
        execution_id : str
            Execution identifier

        Returns
        -------
        dict
            Status information
        """
```

## Monitoring Module

### `RealTimeMonitor` Class

Real-time data monitoring and alerting.

```python
class RealTimeMonitor:
    """
    Real-time data monitoring and alerting system.
    """

    def __init__(self, config: dict = None):
        """
        Initialize real-time monitor.

        Parameters
        ----------
        config : dict, optional
            Monitoring configuration
        """

    def start_stream_monitoring(
        self,
        source: str,
        topic: str = None,
        batch_size: int = 100,
        interval_seconds: int = 30
    ):
        """
        Start real-time stream monitoring.

        Parameters
        ----------
        source : str
            Data source URL
        topic : str, optional
            Topic/channel to monitor
        batch_size : int, default 100
            Batch size for processing
        interval_seconds : int, default 30
            Monitoring interval
        """

    def update_metrics(self, metrics: dict):
        """
        Update monitoring metrics.

        Parameters
        ----------
        metrics : dict
            Metrics to update
        """

    def alert(self, message: str, severity: str = "warning", **kwargs):
        """
        Send alert notification.

        Parameters
        ----------
        message : str
            Alert message
        severity : str, default "warning"
            Alert severity
        **kwargs
            Additional alert data
        """
```

### `PerformanceMonitor` Class

System performance monitoring.

```python
class PerformanceMonitor:
    """
    System performance monitoring utilities.
    """

    def __init__(self):
        """Initialize performance monitor."""

    def track_operation(self, operation_name: str):
        """
        Context manager for tracking operation performance.

        Parameters
        ----------
        operation_name : str
            Name of operation to track

        Examples
        --------
        >>> with perf_monitor.track_operation("data_processing"):
        ...     result = process_data(data)
        """

    def get_metrics(self) -> dict:
        """
        Get current performance metrics.

        Returns
        -------
        dict
            Performance metrics
        """
```

## Federated Learning Module

### `FederatedLearner` Class

Federated learning client.

```python
class FederatedLearner:
    """
    Federated learning client for distributed training.
    """

    def __init__(
        self,
        server_address: str,
        client_id: str = None,
        privacy_budget: float = 1.0
    ):
        """
        Initialize federated learner.

        Parameters
        ----------
        server_address : str
            Federated server address
        client_id : str, optional
            Unique client identifier
        privacy_budget : float, default 1.0
            Privacy budget for differential privacy
        """

    def join_federation(self, client_id: str = None):
        """
        Join federated learning network.

        Parameters
        ----------
        client_id : str, optional
            Client identifier
        """

    def get_global_model(self):
        """
        Get current global model from server.

        Returns
        -------
        model
            Current global model
        """

    def train_local_model(
        self,
        global_model,
        local_data,
        epochs: int = 5,
        batch_size: int = 32
    ):
        """
        Train local model on private data.

        Parameters
        ----------
        global_model
            Global model to start from
        local_data
            Local training data
        epochs : int, default 5
            Training epochs
        batch_size : int, default 32
            Batch size

        Returns
        -------
        model
            Trained local model
        """

    def send_model_update(self, local_model):
        """
        Send local model update to server.

        Parameters
        ----------
        local_model
            Trained local model
        """
```

### `FederatedServer` Class

Federated learning server.

```python
class FederatedServer:
    """
    Federated learning server for coordinating distributed training.
    """

    def __init__(
        self,
        num_clients: int = 10,
        min_clients_per_round: int = 5,
        rounds: int = 100
    ):
        """
        Initialize federated server.

        Parameters
        ----------
        num_clients : int, default 10
            Expected number of clients
        min_clients_per_round : int, default 5
            Minimum clients per training round
        rounds : int, default 100
            Total training rounds
        """

    def configure_model(
        self,
        model_type: str = "neural_network",
        **kwargs
    ):
        """
        Configure global model architecture.

        Parameters
        ----------
        model_type : str, default "neural_network"
            Type of model to use
        **kwargs
            Model-specific parameters
        """

    def start_federated_training(self):
        """
        Start federated training process.
        """

    def aggregate_updates(self, client_updates: list):
        """
        Aggregate model updates from clients.

        Parameters
        ----------
        client_updates : list
            List of client model updates

        Returns
        -------
        model
            Aggregated global model
        """
```

## Self-Healing Module

### `SelfHealingPipeline` Class

Self-healing data processing pipeline.

```python
class SelfHealingPipeline:
    """
    Self-healing data processing pipeline with automatic error recovery.
    """

    def __init__(self, config: dict = None):
        """
        Initialize self-healing pipeline.

        Parameters
        ----------
        config : dict, optional
            Pipeline configuration
        """

    def add_recovery_strategy(
        self,
        failure_type: str,
        strategy: str,
        **kwargs
    ):
        """
        Add recovery strategy for specific failure type.

        Parameters
        ----------
        failure_type : str
            Type of failure to handle
        strategy : str
            Recovery strategy
        **kwargs
            Strategy-specific parameters
        """

    def execute_with_recovery(self, **kwargs) -> dict:
        """
        Execute pipeline with automatic error recovery.

        Parameters
        ----------
        **kwargs
            Execution parameters

        Returns
        -------
        dict
            Execution results
        """
```

### `ErrorDetector` Class

Intelligent error detection and classification.

```python
class ErrorDetector:
    """
    Intelligent error detection and classification system.
    """

    def __init__(self, config: dict = None):
        """
        Initialize error detector.

        Parameters
        ----------
        config : dict, optional
            Detection configuration
        """

    def add_error_pattern(
        self,
        name: str,
        pattern: str,
        severity: str = "warning",
        auto_recover: bool = False,
        recovery_action: str = None
    ):
        """
        Add error pattern for detection.

        Parameters
        ----------
        name : str
            Error pattern name
        pattern : str
            Error pattern (regex or text)
        severity : str, default "warning"
            Error severity
        auto_recover : bool, default False
            Enable automatic recovery
        recovery_action : str, optional
            Recovery action to take
        """

    def start_monitoring(self):
        """
        Start error monitoring.
        """

    def suggest_recovery(self, error_message: str) -> str:
        """
        Suggest recovery action for error.

        Parameters
        ----------
        error_message : str
            Error message

        Returns
        -------
        str
            Suggested recovery action
        """
```

## Distributed Processing Module

### `RayProcessor` Class

Ray-based distributed processing.

```python
class RayProcessor:
    """
    Distributed data processing using Ray.
    """

    def __init__(self, config: dict = None):
        """
        Initialize Ray processor.

        Parameters
        ----------
        config : dict, optional
            Ray configuration
        """

    def process_distributed(
        self,
        data,
        operations: list,
        num_workers: int = None
    ):
        """
        Process data using distributed workers.

        Parameters
        ----------
        data
            Data to process
        operations : list
            List of operations to apply
        num_workers : int, optional
            Number of workers to use

        Returns
        -------
        processed_data
            Processed data
        """
```

### `DaskProcessor` Class

Dask-based distributed processing.

```python
class DaskProcessor:
    """
    Distributed data processing using Dask.
    """

    def __init__(self, cluster: str = "local", **kwargs):
        """
        Initialize Dask processor.

        Parameters
        ----------
        cluster : str, default "local"
            Dask cluster type
        **kwargs
            Cluster-specific parameters
        """

    def clean_distributed(self, ddf: dd.DataFrame) -> dd.DataFrame:
        """
        Clean data using distributed processing.

        Parameters
        ----------
        ddf : dd.DataFrame
            Dask DataFrame to clean

        Returns
        -------
        dd.DataFrame
            Cleaned DataFrame
        """

    def process_distributed(
        self,
        ddf: dd.DataFrame,
        operations: list
    ) -> dd.DataFrame:
        """
        Process data with distributed operations.

        Parameters
        ----------
        ddf : dd.DataFrame
            Dask DataFrame to process
        operations : list
            List of operations to apply

        Returns
        -------
        dd.DataFrame
            Processed DataFrame
        """
```

## CLI Module

### Command Line Interface

```bash
# Load data
openmlcrawler load [OPTIONS] SOURCE [PARAMETERS]...

# Assess quality
openmlcrawler quality [OPTIONS] DATASET

# Export data
openmlcrawler export [OPTIONS] INPUT OUTPUT

# Run workflow
openmlcrawler workflow run [OPTIONS] WORKFLOW_FILE

# Monitor system
openmlcrawler monitor [OPTIONS] COMMAND

Options:
  --help  Show help message and exit
  --version  Show version information
  --config FILE  Configuration file path
  --verbose  Enable verbose output
  --quiet  Suppress output
```

### CLI Commands

#### `load` Command

```bash
openmlcrawler load [OPTIONS] SOURCE [PARAMETERS]...

Load data from various sources

Arguments:
  SOURCE        Data source (weather, twitter, reddit, etc.)
  PARAMETERS    Source-specific parameters

Options:
  -o, --output FILE     Output file path
  -f, --format FORMAT   Output format (csv, json, parquet)
  --limit INTEGER       Maximum records to load
  --help                Show help
```

#### `quality` Command

```bash
openmlcrawler quality [OPTIONS] DATASET

Assess data quality

Arguments:
  DATASET       Path to dataset file

Options:
  -o, --output FILE     Output file for quality report
  -f, --format FORMAT   Report format (json, yaml, text)
  --detailed            Include detailed metrics
  --help                Show help
```

#### `workflow` Command

```bash
openmlcrawler workflow [OPTIONS] COMMAND [ARGS]...

Workflow management commands

Commands:
  run     Run workflow from file
  list    List available workflows
  create  Create new workflow template
  validate Validate workflow file

Options:
  --help  Show help
```

## Configuration

### Configuration File Format

```yaml
# OpenML Crawler Configuration
version: "1.0"

# Core settings
core:
  cache_enabled: true
  max_workers: 8
  timeout_seconds: 30
  retry_attempts: 3

# Data sources
data_sources:
  weather:
    providers: ["open-meteo", "openweather", "noaa"]
    cache_ttl_hours: 24
  social_media:
    rate_limits:
      twitter: 300
      reddit: 600
      facebook: 200

# Quality settings
quality:
  completeness_threshold: 0.9
  max_missing_rate: 0.05
  outlier_detection: "iqr"

# Privacy settings
privacy:
  pii_detection_enabled: true
  anonymization_method: "hash"
  encryption_algorithm: "AES-256-GCM"

# Monitoring
monitoring:
  enabled: true
  metrics_interval_seconds: 30
  alert_channels: ["email", "slack"]

# Cloud integration
cloud:
  default_provider: "aws"
  aws:
    region: "us-east-1"
    bucket: "openmlcrawler-data"
  gcp:
    project: "my-project"
    bucket: "openmlcrawler-data"
```

### Environment Variables

```bash
# API Keys
OPENMLCRAWLER_WEATHER_API_KEY=your_weather_api_key
OPENMLCRAWLER_TWITTER_API_KEY=your_twitter_api_key
OPENMLCRAWLER_REDDIT_CLIENT_ID=your_reddit_client_id
OPENMLCRAWLER_REDDIT_CLIENT_SECRET=your_reddit_client_secret

# Cloud Credentials
AWS_ACCESS_KEY_ID=your_aws_access_key
AWS_SECRET_ACCESS_KEY=your_aws_secret_key
GOOGLE_APPLICATION_CREDENTIALS=/path/to/gcp/credentials.json
AZURE_STORAGE_CONNECTION_STRING=your_azure_connection_string

# Database
OPENMLCRAWLER_DATABASE_URL=postgresql://user:pass@localhost/db

# Monitoring
OPENMLCRAWLER_SLACK_WEBHOOK_URL=your_slack_webhook
OPENMLCRAWLER_EMAIL_SMTP_SERVER=smtp.gmail.com
```

## Error Handling

### Exception Hierarchy

```python
class OpenMLCrawlerError(Exception):
    """Base exception for OpenML Crawler."""
    pass

class DataSourceError(OpenMLCrawlerError):
    """Error related to data source access."""
    pass

class DataQualityError(OpenMLCrawlerError):
    """Error related to data quality issues."""
    pass

class PrivacyError(OpenMLCrawlerError):
    """Error related to privacy and security."""
    pass

class ConfigurationError(OpenMLCrawlerError):
    """Error related to configuration issues."""
    pass

class WorkflowError(OpenMLCrawlerError):
    """Error related to workflow execution."""
    pass
```

### Error Handling Examples

```python
from openmlcrawler.core.exceptions import (
    DataSourceError,
    DataQualityError,
    PrivacyError
)

try:
    df = load_dataset("weather", location="Invalid City")
except DataSourceError as e:
    print(f"Data source error: {e}")
    # Handle data source issues

try:
    quality = assess_data_quality(df)
    if quality['completeness_score'] < 0.8:
        raise DataQualityError("Data quality too low")
except DataQualityError as e:
    print(f"Quality error: {e}")
    # Handle quality issues

try:
    anonymized = anonymize_data(df)
except PrivacyError as e:
    print(f"Privacy error: {e}")
    # Handle privacy issues
```

This API reference covers the main modules and functions. For more detailed information about specific methods and advanced usage, refer to the inline documentation and examples in the source code.
