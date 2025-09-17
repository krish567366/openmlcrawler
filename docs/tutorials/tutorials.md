# Tutorials

This section contains step-by-step tutorials for common OpenML Crawler use cases and workflows.

## Getting Started Tutorial

### Tutorial 1: Basic Data Loading and Analysis

This tutorial covers the basics of loading data and performing initial analysis.

#### Step 1: Install and Import

```python
# Install OpenML Crawler
!pip install openmlcrawler

# Import required modules
import pandas as pd
from openmlcrawler import load_dataset, assess_data_quality
import matplotlib.pyplot as plt
```

#### Step 2: Load Weather Data

```python
# Load current weather and forecast data
weather_df = load_dataset("weather", location="New York", days=7)

print("Weather data shape:", weather_df.shape)
print("\nColumns:", list(weather_df.columns))
print("\nFirst 5 rows:")
print(weather_df.head())
```

#### Step 3: Assess Data Quality

```python
# Assess data quality
quality_report = assess_data_quality(weather_df)

print("Data Quality Report:")
print("=" * 50)
print(f"Completeness Score: {quality_report['completeness_score']:.2%}")
print(f"Missing Rate: {quality_report['missing_rate']:.2%}")
print(f"Duplicate Rate: {quality_report['duplicate_rate']:.2%}")
print(f"Data Types: {quality_report['data_types']}")
```

#### Step 4: Basic Data Visualization

```python
# Create temperature plot
plt.figure(figsize=(12, 6))
plt.plot(weather_df['timestamp'], weather_df['temperature'], marker='o')
plt.title('7-Day Temperature Forecast - New York')
plt.xlabel('Date')
plt.ylabel('Temperature (°C)')
plt.xticks(rotation=45)
plt.grid(True)
plt.tight_layout()
plt.show()

# Summary statistics
print("\nTemperature Statistics:")
print(weather_df['temperature'].describe())
```

#### Step 5: Export Results

```python
# Export processed data
weather_df.to_csv('nyc_weather_forecast.csv', index=False)
print("Data exported to nyc_weather_forecast.csv")
```

### Tutorial 2: Social Media Data Analysis

Learn how to collect and analyze social media data.

#### Step 1: Load Social Media Data

```python
from openmlcrawler import load_dataset
import pandas as pd

# Load Twitter data
twitter_df = load_dataset(
    "twitter",
    query="machine learning",
    max_results=100,
    lang="en"
)

print("Twitter data shape:", twitter_df.shape)
print("\nAvailable columns:")
print(list(twitter_df.columns))
```

#### Step 2: Data Cleaning and Preparation

```python
from openmlcrawler import prepare_for_ml

# Clean and prepare the data
clean_twitter_df = prepare_for_ml(
    twitter_df,
    handle_missing="drop",
    remove_duplicates=True
)

print("Cleaned data shape:", clean_twitter_df.shape)
```

#### Step 3: Sentiment Analysis

```python
# Add sentiment analysis
from textblob import TextBlob

def get_sentiment(text):
    """Get sentiment polarity of text."""
    return TextBlob(text).sentiment.polarity

# Apply sentiment analysis
clean_twitter_df['sentiment'] = clean_twitter_df['text'].apply(get_sentiment)

# Categorize sentiment
clean_twitter_df['sentiment_category'] = pd.cut(
    clean_twitter_df['sentiment'],
    bins=[-1, -0.1, 0.1, 1],
    labels=['negative', 'neutral', 'positive']
)

print("Sentiment distribution:")
print(clean_twitter_df['sentiment_category'].value_counts())
```

#### Step 4: Hashtag Analysis

```python
import re
from collections import Counter

# Extract hashtags
def extract_hashtags(text):
    """Extract hashtags from text."""
    hashtags = re.findall(r'#\w+', text)
    return [tag.lower() for tag in hashtags]

# Apply hashtag extraction
clean_twitter_df['hashtags'] = clean_twitter_df['text'].apply(extract_hashtags)

# Count hashtag frequency
all_hashtags = [tag for tags in clean_twitter_df['hashtags'] for tag in tags]
hashtag_counts = Counter(all_hashtags)

print("Top 10 hashtags:")
for hashtag, count in hashtag_counts.most_common(10):
    print(f"{hashtag}: {count}")
```

#### Step 5: Time Series Analysis

```python
# Convert timestamp to datetime
clean_twitter_df['created_at'] = pd.to_datetime(clean_twitter_df['created_at'])

# Group by hour
hourly_sentiment = clean_twitter_df.groupby(
    clean_twitter_df['created_at'].dt.hour
)['sentiment'].mean()

# Plot sentiment over time
plt.figure(figsize=(10, 6))
hourly_sentiment.plot(kind='bar')
plt.title('Average Sentiment by Hour')
plt.xlabel('Hour of Day')
plt.ylabel('Average Sentiment')
plt.tight_layout()
plt.show()
```

## Advanced Tutorials

### Tutorial 3: Building a Data Processing Pipeline

Create a complete data processing pipeline with error handling.

#### Step 1: Define Pipeline Configuration

```yaml
# pipeline.yaml
version: "1.0"

name: "Social Media Analytics Pipeline"
description: "Complete pipeline for social media data analysis"

steps:
  - name: "collect_twitter_data"
    type: "connector"
    connector: "twitter"
    params:
      query: "artificial intelligence"
      max_results: 500
      lang: "en"
    output: "raw_twitter_data.csv"

  - name: "assess_quality"
    type: "validator"
    input: "raw_twitter_data.csv"
    rules:
      completeness: 0.9
      max_missing_rate: 0.1
    output: "quality_report.json"

  - name: "clean_data"
    type: "processor"
    operation: "clean"
    input: "raw_twitter_data.csv"
    params:
      remove_duplicates: true
      handle_missing: "drop"
    output: "clean_twitter_data.csv"

  - name: "sentiment_analysis"
    type: "processor"
    operation: "custom"
    input: "clean_twitter_data.csv"
    function: "add_sentiment_analysis"
    output: "sentiment_data.csv"

  - name: "generate_report"
    type: "exporter"
    input: "sentiment_data.csv"
    format: "html"
    template: "social_media_report.html"
    output: "analysis_report.html"
```

#### Step 2: Implement Custom Processing Function

```python
from openmlcrawler.core.pipeline import PipelineProcessor
from textblob import TextBlob

def add_sentiment_analysis(df):
    """Add sentiment analysis to dataframe."""
    df = df.copy()

    # Calculate sentiment
    df['sentiment'] = df['text'].apply(
        lambda x: TextBlob(x).sentiment.polarity
    )

    # Categorize sentiment
    df['sentiment_category'] = pd.cut(
        df['sentiment'],
        bins=[-1, -0.1, 0.1, 1],
        labels=['negative', 'neutral', 'positive']
    )

    return df

# Register custom function
PipelineProcessor.register_function("add_sentiment_analysis", add_sentiment_analysis)
```

#### Step 3: Execute Pipeline

```python
from openmlcrawler import execute_workflow_from_file

# Execute the pipeline
result = execute_workflow_from_file("pipeline.yaml")

print(f"Pipeline status: {result['status']}")
print(f"Execution time: {result['execution_time']:.2f} seconds")

# Check step results
for step_result in result['step_results']:
    print(f"Step '{step_result['name']}': {step_result['status']}")
    if step_result['status'] == 'failed':
        print(f"  Error: {step_result['error']}")
```

#### Step 4: Review Results

```python
import pandas as pd

# Load processed data
processed_df = pd.read_csv("sentiment_data.csv")

print("Processed data shape:", processed_df.shape)
print("\nSentiment distribution:")
print(processed_df['sentiment_category'].value_counts(normalize=True))

# Generate summary statistics
summary = {
    "total_tweets": len(processed_df),
    "avg_sentiment": processed_df['sentiment'].mean(),
    "sentiment_distribution": processed_df['sentiment_category'].value_counts().to_dict(),
    "date_range": {
        "start": processed_df['created_at'].min(),
        "end": processed_df['created_at'].max()
    }
}

print("\nSummary:")
for key, value in summary.items():
    print(f"{key}: {value}")
```

### Tutorial 4: Real-Time Data Monitoring

Set up real-time monitoring for data quality and performance.

#### Step 1: Configure Monitoring

```python
from openmlcrawler.core.monitoring import RealTimeMonitor, MetricsCollector

# Create monitor and metrics collector
monitor = RealTimeMonitor()
metrics = MetricsCollector()

# Register custom metrics
metrics.register_metric(
    name="data_freshness",
    type="gauge",
    description="Time since last data update (seconds)"
)

metrics.register_metric(
    name="processing_latency",
    type="histogram",
    description="Data processing latency"
)

metrics.register_metric(
    name="error_rate",
    type="counter",
    description="Rate of processing errors"
)
```

#### Step 2: Define Monitoring Callbacks

```python
@monitor.on_data_received
def process_data_batch(data_batch):
    """Process incoming data batch with monitoring."""
    start_time = time.time()

    try:
        # Process the data
        processed_data = clean_data(data_batch)
        quality_score = assess_data_quality(processed_data)

        # Update metrics
        processing_time = time.time() - start_time
        metrics.record_histogram("processing_latency", processing_time)
        metrics.set_gauge("data_freshness", 0)  # Reset freshness

        # Check quality thresholds
        if quality_score['completeness_score'] < 0.8:
            monitor.alert(
                "Data quality dropped below threshold",
                quality_score=quality_score['completeness_score'],
                severity="warning"
            )

        print(f"Processed {len(data_batch)} records in {processing_time:.2f}s")

    except Exception as e:
        # Record error
        metrics.increment_counter("error_rate")
        monitor.alert(f"Processing error: {str(e)}", severity="error")
        print(f"Error processing batch: {e}")

@monitor.on_quality_alert
def handle_quality_alert(alert_data):
    """Handle quality alerts."""
    print(f"Quality Alert: {alert_data['message']}")
    print(f"Quality Score: {alert_data['quality_score']}")

    # Implement recovery actions
    if alert_data['quality_score'] < 0.5:
        print("Critical quality issue - switching to backup data source")
        # Switch to backup data source
    elif alert_data['quality_score'] < 0.8:
        print("Moderate quality issue - applying additional cleaning")
        # Apply additional cleaning steps
```

#### Step 3: Start Monitoring

```python
# Start real-time monitoring
monitor.start_stream_monitoring(
    source="kafka://data-stream:9092",
    topic="social_media_data",
    batch_size=50,
    interval_seconds=30
)

print("Real-time monitoring started...")
print("Press Ctrl+C to stop")

try:
    # Keep monitoring running
    while True:
        time.sleep(1)

        # Update freshness metric
        metrics.set_gauge("data_freshness", metrics.get_gauge("data_freshness") + 1)

except KeyboardInterrupt:
    print("\nStopping monitoring...")
    monitor.stop_monitoring()

# Get final metrics
final_metrics = metrics.get_metrics()
print("\nFinal Metrics:")
for name, value in final_metrics.items():
    print(f"{name}: {value}")
```

### Tutorial 5: Federated Learning Setup

Implement privacy-preserving federated learning across multiple data sources.

#### Step 1: Set Up Federated Server

```python
from openmlcrawler.core.federated import FederatedServer
import numpy as np

# Create federated server
server = FederatedServer(
    num_clients=3,
    min_clients_per_round=2,
    rounds=10
)

# Configure model for federated learning
server.configure_model(
    model_type="neural_network",
    input_shape=(784,),  # MNIST-like data
    num_classes=10,
    learning_rate=0.01
)

print("Federated server configured")
print(f"Expected clients: {server.num_clients}")
print(f"Minimum clients per round: {server.min_clients_per_round}")
```

#### Step 2: Create Client Data (Simulated)

```python
def create_client_data(client_id, num_samples=1000):
    """Create simulated client data."""
    np.random.seed(client_id)  # Different seed per client

    # Simulate MNIST-like data
    X = np.random.randn(num_samples, 784)
    y = np.random.randint(0, 10, num_samples)

    return X, y

# Create data for each client
client_datasets = {}
for client_id in range(3):
    X, y = create_client_data(client_id)
    client_datasets[client_id] = (X, y)
    print(f"Client {client_id}: {len(X)} samples")
```

#### Step 3: Implement Federated Clients

```python
from openmlcrawler.core.federated import FederatedLearner
import tensorflow as tf
from sklearn.metrics import accuracy_score

class SimpleNN:
    """Simple neural network for demonstration."""
    def __init__(self, input_shape, num_classes):
        self.model = tf.keras.Sequential([
            tf.keras.layers.Dense(128, activation='relu', input_shape=input_shape),
            tf.keras.layers.Dense(64, activation='relu'),
            tf.keras.layers.Dense(num_classes, activation='softmax')
        ])
        self.model.compile(
            optimizer='adam',
            loss='sparse_categorical_crossentropy',
            metrics=['accuracy']
        )

def train_client_model(client_id, global_model_weights, local_data, epochs=5):
    """Train client model on local data."""
    X, y = local_data

    # Create local model
    local_model = SimpleNN((784,), 10)
    local_model.model.set_weights(global_model_weights)

    # Train on local data
    local_model.model.fit(X, y, epochs=epochs, verbose=0)

    return local_model.model.get_weights()

# Simulate federated learning rounds
global_weights = SimpleNN((784,), 10).model.get_weights()

for round_num in range(5):
    print(f"\nRound {round_num + 1}/5")

    # Collect updates from clients
    client_updates = []
    participating_clients = np.random.choice(3, size=2, replace=False)  # Random 2 clients

    for client_id in participating_clients:
        print(f"Training client {client_id}...")
        local_weights = train_client_model(
            client_id,
            global_weights,
            client_datasets[client_id]
        )
        client_updates.append(local_weights)

    # Aggregate updates (simple averaging)
    new_weights = []
    for layer_idx in range(len(global_weights)):
        layer_updates = [update[layer_idx] for update in client_updates]
        averaged_layer = np.mean(layer_updates, axis=0)
        new_weights.append(averaged_layer)

    global_weights = new_weights
    print(f"Round {round_num + 1} completed")
```

#### Step 4: Evaluate Federated Model

```python
# Create test data
X_test, y_test = create_client_data(999, 500)  # Different seed for test data

# Create final model with aggregated weights
final_model = SimpleNN((784,), 10)
final_model.model.set_weights(global_weights)

# Evaluate
predictions = final_model.model.predict(X_test)
pred_classes = np.argmax(predictions, axis=1)
accuracy = accuracy_score(y_test, pred_classes)

print("
Federated Learning Results:")
print(f"Final model accuracy: {accuracy:.3f}")
print(f"Training completed in {5} rounds")
print(f"Participating clients per round: 2 out of 3")
```

### Tutorial 6: Cloud-Native Data Processing

Deploy and run data processing pipelines in the cloud.

#### Step 1: Configure Cloud Environment

```python
from openmlcrawler import create_aws_connector, create_gcs_connector
import os

# Configure AWS
aws_conn = create_aws_connector(
    bucket_name="openmlcrawler-data",
    region="us-east-1"
)

# Configure Google Cloud Storage
gcs_conn = create_gcs_connector(
    bucket_name="openmlcrawler-data",
    project_id="my-gcp-project"
)

print("Cloud connectors configured")
```

#### Step 2: Upload Data to Cloud

```python
# Load local data
from openmlcrawler import load_dataset

weather_df = load_dataset("weather", location="London", days=30)

# Upload to multiple cloud providers
upload_results = {}

# Upload to AWS S3
aws_result = aws_conn.upload_dataset(
    weather_df,
    "weather_london_30days.csv",
    metadata={"source": "openmlcrawler", "processed": "true"}
)
upload_results['aws'] = aws_result

# Upload to Google Cloud Storage
gcs_result = gcs_conn.upload_dataset(
    weather_df,
    "weather_london_30days.csv",
    metadata={"source": "openmlcrawler", "processed": "true"}
)
upload_results['gcs'] = gcs_result

print("Data uploaded to cloud:")
for provider, result in upload_results.items():
    print(f"{provider}: {result['url']}")
```

#### Step 3: Create Cloud Processing Pipeline

```yaml
# cloud_pipeline.yaml
version: "1.0"

name: "Cloud Data Processing Pipeline"
description: "Process data in the cloud with distributed computing"

steps:
  - name: "download_data"
    type: "cloud_download"
    source: "s3://openmlcrawler-data/weather_london_30days.csv"
    destination: "local_weather_data.csv"

  - name: "distributed_processing"
    type: "distributed_processor"
    input: "local_weather_data.csv"
    operations:
      - type: "clean"
        params: {remove_duplicates: true}
      - type: "normalize"
        params: {method: "standard"}
      - type: "feature_engineering"
        params: {add_time_features: true}
    output: "processed_weather_data.csv"
    distributed: true
    num_workers: 4

  - name: "upload_results"
    type: "cloud_upload"
    input: "processed_weather_data.csv"
    destinations:
      - "s3://openmlcrawler-data/processed_weather_london.csv"
      - "gs://openmlcrawler-data/processed_weather_london.csv"

  - name: "generate_report"
    type: "cloud_processor"
    operation: "generate_report"
    input: "processed_weather_data.csv"
    template: "weather_analysis_report.html"
    output: "s3://openmlcrawler-data/weather_report.html"
```

#### Step 4: Execute Cloud Pipeline

```python
from openmlcrawler.core.distributed import CloudPipelineExecutor

# Create cloud pipeline executor
cloud_executor = CloudPipelineExecutor()

# Configure cloud resources
cloud_executor.configure_resources(
    compute_engine="aws_batch",  # or "kubernetes", "cloud_run"
    storage_providers=["aws_s3", "gcs"],
    monitoring_enabled=True
)

# Execute pipeline in cloud
execution_result = cloud_executor.execute_pipeline(
    pipeline_file="cloud_pipeline.yaml",
    cloud_region="us-east-1",
    instance_type="c5.xlarge",
    max_runtime_hours=2
)

print("Cloud pipeline execution:")
print(f"Status: {execution_result['status']}")
print(f"Execution time: {execution_result['execution_time']:.2f} seconds")
print(f"Cloud cost: ${execution_result['estimated_cost']:.2f}")

# Get results
if execution_result['status'] == 'completed':
    results = cloud_executor.get_results()

    print("\nProcessing Results:")
    for result in results:
        print(f"Output: {result['name']} -> {result['cloud_url']}")
```

#### Step 5: Monitor Cloud Resources

```python
from openmlcrawler.core.monitoring import CloudMonitor

# Create cloud monitor
cloud_monitor = CloudMonitor()

# Monitor cloud resources
cloud_metrics = cloud_monitor.get_metrics(
    providers=["aws", "gcp"],
    time_range_hours=24
)

print("Cloud Resource Usage (Last 24h):")
print(f"AWS S3 Storage: {cloud_metrics['aws']['s3_storage_gb']:.2f} GB")
print(f"AWS Data Transfer: {cloud_metrics['aws']['data_transfer_gb']:.2f} GB")
print(f"GCP Storage: {cloud_metrics['gcp']['storage_gb']:.2f} GB")
print(f"Estimated Cost: ${cloud_metrics['total_cost']:.2f}")

# Set up cost alerts
cloud_monitor.create_cost_alert(
    threshold=50.0,  # $50
    notification_email="admin@company.com"
)

# Clean up resources
cleanup_result = cloud_executor.cleanup_resources()
print(f"Resources cleaned up: {cleanup_result['deleted_resources']}")
```

### Tutorial 7: Custom Connector Development

Create a custom data connector for proprietary data sources.

#### Step 1: Define Custom Connector Class

```python
from openmlcrawler.core.connectors.base import BaseConnector
import requests
import pandas as pd
from typing import Dict, Any, Optional

class CustomAPIConnector(BaseConnector):
    """
    Custom connector for proprietary API data source.
    """

    def __init__(
        self,
        api_key: str,
        base_url: str = "https://api.customservice.com",
        timeout: int = 30
    ):
        """
        Initialize custom API connector.

        Parameters
        ----------
        api_key : str
            API authentication key
        base_url : str
            Base URL for the API
        timeout : int
            Request timeout in seconds
        """
        super().__init__()
        self.api_key = api_key
        self.base_url = base_url
        self.timeout = timeout

        # Configure session
        self.session.headers.update({
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": "OpenMLCrawler/1.0"
        })

    def fetch_data(
        self,
        endpoint: str,
        method: str = "GET",
        params: Optional[Dict[str, Any]] = None,
        data: Optional[Dict[str, Any]] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Fetch data from custom API.

        Parameters
        ----------
        endpoint : str
            API endpoint
        method : str
            HTTP method
        params : dict, optional
            Query parameters
        data : dict, optional
            Request body data
        **kwargs
            Additional request parameters

        Returns
        -------
        dict
            API response data
        """
        url = f"{self.base_url}/{endpoint.lstrip('/')}"

        try:
            response = self.session.request(
                method=method,
                url=url,
                params=params,
                json=data,
                timeout=self.timeout,
                **kwargs
            )
            response.raise_for_status()

            return response.json()

        except requests.exceptions.RequestException as e:
            self.logger.error(f"API request failed: {e}")
            raise

    def get_weather_data(
        self,
        location: str,
        days: int = 7
    ) -> pd.DataFrame:
        """
        Get weather data from custom API.

        Parameters
        ----------
        location : str
            Location for weather data
        days : int
            Number of days of forecast

        Returns
        -------
        pd.DataFrame
            Weather data
        """
        # Get location coordinates
        location_data = self.fetch_data(
            "geocode",
            params={"q": location}
        )

        if not location_data:
            raise ValueError(f"Location not found: {location}")

        lat, lon = location_data[0]["lat"], location_data[0]["lon"]

        # Get weather forecast
        weather_data = self.fetch_data(
            "forecast",
            params={
                "lat": lat,
                "lon": lon,
                "days": days
            }
        )

        # Convert to DataFrame
        records = []
        for day in weather_data["forecast"]:
            records.append({
                "date": day["date"],
                "temperature_max": day["temp_max"],
                "temperature_min": day["temp_min"],
                "humidity": day["humidity"],
                "precipitation": day["precipitation"],
                "wind_speed": day["wind_speed"],
                "condition": day["condition"]
            })

        return pd.DataFrame(records)

    def get_social_media_data(
        self,
        query: str,
        max_results: int = 100
    ) -> pd.DataFrame:
        """
        Get social media data from custom API.

        Parameters
        ----------
        query : str
            Search query
        max_results : int
            Maximum results to return

        Returns
        -------
        pd.DataFrame
            Social media data
        """
        social_data = self.fetch_data(
            "social/search",
            params={
                "q": query,
                "limit": max_results
            }
        )

        # Convert to DataFrame
        records = []
        for post in social_data["posts"]:
            records.append({
                "id": post["id"],
                "text": post["content"],
                "author": post["author"]["username"],
                "created_at": post["created_at"],
                "likes": post["likes_count"],
                "shares": post["shares_count"],
                "platform": "custom_social"
            })

        return pd.DataFrame(records)
```

#### Step 2: Register Custom Connector

```python
from openmlcrawler.core.connectors.registry import register_connector

# Register the custom connector
register_connector("custom_api", CustomAPIConnector)

print("Custom connector registered successfully")
```

#### Step 3: Create Configuration

```python
# Create connector configuration
custom_config = {
    "api_key": "your_api_key_here",
    "base_url": "https://api.customservice.com",
    "timeout": 30,
    "rate_limit": 100,  # requests per minute
    "retry_attempts": 3,
    "backoff_factor": 2
}

# Save configuration
import json
with open("custom_connector_config.json", "w") as f:
    json.dump(custom_config, f, indent=2)

print("Configuration saved to custom_connector_config.json")
```

#### Step 4: Test Custom Connector

```python
# Load configuration
with open("custom_connector_config.json", "r") as f:
    config = json.load(f)

# Create connector instance
custom_connector = CustomAPIConnector(**config)

# Test weather data
try:
    weather_df = custom_connector.get_weather_data("New York", days=3)
    print("Weather data retrieved successfully:")
    print(weather_df.head())
except Exception as e:
    print(f"Error retrieving weather data: {e}")

# Test social media data
try:
    social_df = custom_connector.get_social_media_data("machine learning", max_results=10)
    print("\nSocial media data retrieved successfully:")
    print(social_df.head())
except Exception as e:
    print(f"Error retrieving social media data: {e}")
```

#### Step 5: Integrate with OpenML Crawler

```python
from openmlcrawler import load_dataset

# Now you can use the custom connector through the standard interface
weather_df = load_dataset(
    "custom_api",
    endpoint="weather",
    location="London",
    days=5
)

social_df = load_dataset(
    "custom_api",
    endpoint="social",
    query="artificial intelligence",
    max_results=50
)

print("Custom connector integrated successfully!")
print(f"Weather data shape: {weather_df.shape}")
print(f"Social data shape: {social_df.shape}")
```

### Tutorial 8: Advanced Analytics and Machine Learning

Build an end-to-end ML pipeline with OpenML Crawler.

#### Step 1: Data Collection and Preparation

```python
from openmlcrawler import load_dataset, prepare_for_ml
from sklearn.model_selection import train_test_split
import pandas as pd

# Collect data from multiple sources
print("Collecting data from multiple sources...")

# Weather data for feature engineering
weather_df = load_dataset("weather", location="New York", days=365)
print(f"Weather data: {weather_df.shape}")

# Social media sentiment data
twitter_df = load_dataset("twitter", query="climate change", max_results=1000)
print(f"Twitter data: {twitter_df.shape}")

# Government environmental data
gov_df = load_dataset("us_gov", query="environmental", limit=500)
print(f"Government data: {gov_df.shape}")

# Combine datasets
combined_df = pd.concat([weather_df, twitter_df, gov_df], ignore_index=True)
print(f"Combined data: {combined_df.shape}")
```

#### Step 2: Advanced Feature Engineering

```python
from openmlcrawler.core.analytics import FeatureEngineer
import numpy as np

# Create feature engineer
feature_engineer = FeatureEngineer()

# Add time-based features
combined_df = feature_engineer.add_time_features(
    combined_df,
    time_column="timestamp",
    features=["hour", "day_of_week", "month", "season"]
)

# Add rolling statistics
combined_df = feature_engineer.add_rolling_features(
    combined_df,
    value_column="temperature",
    windows=[7, 30],  # 7-day and 30-day rolling
    operations=["mean", "std", "min", "max"]
)

# Add lag features
combined_df = feature_engineer.add_lag_features(
    combined_df,
    value_column="temperature",
    lags=[1, 7, 30]  # 1-day, 1-week, 1-month lags
)

# Text features from social media
if 'text' in combined_df.columns:
    combined_df = feature_engineer.add_text_features(
        combined_df,
        text_column="text",
        features=["sentiment", "readability", "word_count"]
    )

print(f"After feature engineering: {combined_df.shape}")
print("New features added:")
new_features = [col for col in combined_df.columns if col not in ['timestamp', 'text']]
print(new_features[:10])  # Show first 10 new features
```

#### Step 3: Automated Machine Learning

```python
from openmlcrawler.core.analytics import AutoMLPipeline
from sklearn.metrics import classification_report, confusion_matrix

# Prepare target variable (example: predict weather impact on social sentiment)
# This is a simplified example - in practice you'd define a more meaningful target
combined_df['target'] = (combined_df['temperature'] > 20).astype(int)  # Binary classification

# Prepare features and target
feature_columns = [col for col in combined_df.columns
                  if col not in ['timestamp', 'text', 'target']]

X = combined_df[feature_columns]
y = combined_df['target']

# Split data
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42, stratify=y
)

print(f"Training data: {X_train.shape}")
print(f"Test data: {X_test.shape}")

# Create AutoML pipeline
automl = AutoMLPipeline()

# Run automated model selection
print("Running AutoML...")
results = automl.run_automl(
    X_train, y_train,
    task="classification",
    time_limit=600,  # 10 minutes
    metric="f1",
    algorithms=["rf", "xgb", "lgbm", "svm"]  # Specify algorithms to try
)

print("
AutoML Results:")
print(f"Best algorithm: {results['best_algorithm']}")
print(f"Best score: {results['best_score']:.3f}")
print(f"Training time: {results['training_time']:.2f} seconds")
```

#### Step 4: Model Evaluation and Interpretation

```python
# Make predictions
y_pred = automl.predict(X_test)
y_pred_proba = automl.predict_proba(X_test)

# Detailed evaluation
print("\nModel Evaluation:")
print("=" * 50)
print(classification_report(y_test, y_pred))

# Confusion matrix
cm = confusion_matrix(y_test, y_pred)
print("\nConfusion Matrix:")
print(cm)

# Feature importance
feature_importance = automl.get_feature_importance()
print("\nTop 10 Important Features:")
for feature, importance in feature_importance[:10]:
    print(f"{feature}: {importance:.4f}")

# Model interpretation
interpretation = automl.interpret_model(
    X_test.iloc[:5],  # First 5 test samples
    method="shap"
)

print("\nModel Interpretation (SHAP values for first test sample):")
for feature, shap_value in interpretation[0][:5]:
    print(f"{feature}: {shap_value:.4f}")
```

#### Step 5: Model Deployment and Monitoring

```python
from openmlcrawler.core.analytics import ModelDeployer

# Create model deployer
deployer = ModelDeployer()

# Deploy model to production
deployment_info = deployer.deploy_model(
    model=automl.best_model,
    model_name="weather_sentiment_predictor",
    version="v1.0",
    environment="production"
)

print("Model Deployment:")
print(f"Model name: {deployment_info['model_name']}")
print(f"Version: {deployment_info['version']}")
print(f"Endpoint: {deployment_info['endpoint']}")
print(f"Deployment time: {deployment_info['deployment_time']}")

# Set up monitoring
deployer.setup_monitoring(
    model_name="weather_sentiment_predictor",
    metrics=["accuracy", "precision", "recall", "f1"],
    alert_thresholds={
        "accuracy_drop": 0.05,  # Alert if accuracy drops by 5%
        "data_drift": 0.1       # Alert on data drift
    }
)

print("Model monitoring configured")

# Test deployment
test_sample = X_test.iloc[0:1]  # Single test sample
prediction = deployer.predict_live(test_sample)
print(f"\nLive prediction test: {prediction}")
```

#### Step 6: Create Model Report

```python
from openmlcrawler.core.analytics import ModelReporter

# Create model report
reporter = ModelReporter()

# Generate comprehensive report
report = reporter.generate_report(
    model=automl.best_model,
    X_train=X_train,
    X_test=X_test,
    y_train=y_train,
    y_test=y_test,
    feature_names=feature_columns,
    model_name="Weather-Sentiment Predictor"
)

# Save report
reporter.save_report(report, "model_report.html")
print("Model report saved to model_report.html")

# Key insights from report
print("\nKey Model Insights:")
print(f"Model type: {report['model_info']['type']}")
print(f"Training score: {report['performance']['train_score']:.3f}")
print(f"Test score: {report['performance']['test_score']:.3f}")
print(f"Cross-validation score: {report['performance']['cv_score']:.3f}")
print(f"Model size: {report['model_info']['size_mb']:.2f} MB")

if report['data_drift']['detected']:
    print("⚠️  Data drift detected!")
    print(f"Drift score: {report['data_drift']['score']:.3f}")
else:
    print("✅ No significant data drift detected")
```

These tutorials provide comprehensive guidance for using OpenML Crawler in various scenarios, from basic data loading to advanced machine learning pipelines and cloud deployments.
