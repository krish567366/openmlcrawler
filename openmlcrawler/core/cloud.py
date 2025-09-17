"""
Cloud Integration Module for openmlcrawler.

Provides seamless integration with cloud storage services for dataset management.
"""

import pandas as pd
import json
import logging
from typing import Dict, Any, List, Optional, Union, BinaryIO
from pathlib import Path
import tempfile
import os
from abc import ABC, abstractmethod
import boto3
from botocore.exceptions import ClientError

try:
    from google.cloud import storage as gcs_storage
    GOOGLE_CLOUD_AVAILABLE = True
except ImportError:
    GOOGLE_CLOUD_AVAILABLE = False
    gcs_storage = None

try:
    from azure.storage.blob import BlobServiceClient
    from azure.core.exceptions import AzureError
    AZURE_AVAILABLE = True
except ImportError:
    AZURE_AVAILABLE = False
    BlobServiceClient = None
    AzureError = None

import requests

logger = logging.getLogger(__name__)

class CloudStorageConnector(ABC):
    """Abstract base class for cloud storage connectors."""

    @abstractmethod
    def upload_dataset(self,
                      df: pd.DataFrame,
                      dataset_id: str,
                      format: str = 'parquet',
                      **kwargs) -> str:
        """Upload dataset to cloud storage."""
        pass

    @abstractmethod
    def download_dataset(self,
                        dataset_path: str,
                        format: str = 'auto') -> pd.DataFrame:
        """Download dataset from cloud storage."""
        pass

    @abstractmethod
    def list_datasets(self, prefix: str = '') -> List[str]:
        """List available datasets in storage."""
        pass

    @abstractmethod
    def delete_dataset(self, dataset_path: str) -> bool:
        """Delete dataset from storage."""
        pass

class AWSConnector(CloudStorageConnector):
    """AWS S3 connector for dataset storage."""

    def __init__(self,
                 bucket_name: str,
                 region: str = 'us-east-1',
                 access_key: Optional[str] = None,
                 secret_key: Optional[str] = None):
        self.bucket_name = bucket_name
        self.region = region

        # Initialize S3 client
        if access_key and secret_key:
            self.s3_client = boto3.client(
                's3',
                aws_access_key_id=access_key,
                aws_secret_access_key=secret_key,
                region_name=region
            )
        else:
            # Use IAM roles or environment variables
            self.s3_client = boto3.client('s3', region_name=region)

        # Ensure bucket exists
        self._ensure_bucket_exists()

    def _ensure_bucket_exists(self):
        """Create bucket if it doesn't exist."""
        try:
            self.s3_client.head_bucket(Bucket=self.bucket_name)
        except ClientError as e:
            if e.response['Error']['Code'] == '404':
                logger.info(f"Creating S3 bucket: {self.bucket_name}")
                self.s3_client.create_bucket(
                    Bucket=self.bucket_name,
                    CreateBucketConfiguration={'LocationConstraint': self.region}
                )
            else:
                raise

    def upload_dataset(self,
                      df: pd.DataFrame,
                      dataset_id: str,
                      format: str = 'parquet',
                      **kwargs) -> str:
        """Upload dataset to S3."""
        try:
            # Generate file path
            file_name = f"{dataset_id}.{format}"
            s3_key = f"datasets/{file_name}"

            # Save to temporary file
            with tempfile.NamedTemporaryFile(suffix=f'.{format}', delete=False) as tmp:
                if format == 'parquet':
                    df.to_parquet(tmp.name, index=False)
                elif format == 'csv':
                    df.to_csv(tmp.name, index=False)
                elif format == 'json':
                    df.to_json(tmp.name, orient='records')
                else:
                    raise ValueError(f"Unsupported format: {format}")

                # Upload to S3
                self.s3_client.upload_file(tmp.name, self.bucket_name, s3_key)

                # Clean up
                os.unlink(tmp.name)

            # Generate public URL if requested
            if kwargs.get('public', False):
                url = f"https://{self.bucket_name}.s3.{self.region}.amazonaws.com/{s3_key}"
            else:
                url = f"s3://{self.bucket_name}/{s3_key}"

            logger.info(f"Uploaded dataset to: {url}")
            return url

        except Exception as e:
            logger.error(f"Error uploading to S3: {e}")
            raise

    def download_dataset(self,
                        dataset_path: str,
                        format: str = 'auto') -> pd.DataFrame:
        """Download dataset from S3."""
        try:
            # Parse S3 path
            if dataset_path.startswith('s3://'):
                bucket, key = dataset_path[5:].split('/', 1)
            else:
                key = dataset_path
                bucket = self.bucket_name

            # Download to temporary file
            with tempfile.NamedTemporaryFile(delete=False) as tmp:
                self.s3_client.download_file(bucket, key, tmp.name)

                # Determine format
                if format == 'auto':
                    if key.endswith('.parquet'):
                        format = 'parquet'
                    elif key.endswith('.csv'):
                        format = 'csv'
                    elif key.endswith('.json'):
                        format = 'json'
                    else:
                        raise ValueError(f"Cannot determine format for: {key}")

                # Load DataFrame
                if format == 'parquet':
                    df = pd.read_parquet(tmp.name)
                elif format == 'csv':
                    df = pd.read_csv(tmp.name)
                elif format == 'json':
                    df = pd.read_json(tmp.name)
                else:
                    raise ValueError(f"Unsupported format: {format}")

                # Clean up
                os.unlink(tmp.name)

            logger.info(f"Downloaded dataset from: {dataset_path}")
            return df

        except Exception as e:
            logger.error(f"Error downloading from S3: {e}")
            raise

    def list_datasets(self, prefix: str = '') -> List[str]:
        """List datasets in S3 bucket."""
        try:
            response = self.s3_client.list_objects_v2(
                Bucket=self.bucket_name,
                Prefix=f"datasets/{prefix}"
            )

            datasets = []
            if 'Contents' in response:
                for obj in response['Contents']:
                    datasets.append(f"s3://{self.bucket_name}/{obj['Key']}")

            return datasets

        except Exception as e:
            logger.error(f"Error listing S3 datasets: {e}")
            return []

    def delete_dataset(self, dataset_path: str) -> bool:
        """Delete dataset from S3."""
        try:
            if dataset_path.startswith('s3://'):
                bucket, key = dataset_path[5:].split('/', 1)
            else:
                key = dataset_path
                bucket = self.bucket_name

            self.s3_client.delete_object(Bucket=bucket, Key=key)
            logger.info(f"Deleted dataset: {dataset_path}")
            return True

        except Exception as e:
            logger.error(f"Error deleting from S3: {e}")
            return False

class GCSConnector(CloudStorageConnector):
    """Google Cloud Storage connector for dataset storage."""

    def __init__(self,
                 bucket_name: str,
                 project_id: Optional[str] = None,
                 credentials_path: Optional[str] = None):
        if not GOOGLE_CLOUD_AVAILABLE:
            raise ImportError("Google Cloud Storage dependencies not available. Install with: pip install google-cloud-storage")

        self.bucket_name = bucket_name

        # Set credentials if provided
        if credentials_path:
            os.environ['GOOGLE_APPLICATION_CREDENTIALS'] = credentials_path

        # Initialize GCS client
        self.gcs_client = gcs_storage.Client(project=project_id)
        self.bucket = self.gcs_client.bucket(bucket_name)

        # Ensure bucket exists
        if not self.bucket.exists():
            logger.info(f"Creating GCS bucket: {bucket_name}")
            self.bucket.create()

    def upload_dataset(self,
                      df: pd.DataFrame,
                      dataset_id: str,
                      format: str = 'parquet',
                      **kwargs) -> str:
        """Upload dataset to GCS."""
        try:
            # Generate file path
            file_name = f"{dataset_id}.{format}"
            blob_name = f"datasets/{file_name}"

            # Save to temporary file
            with tempfile.NamedTemporaryFile(suffix=f'.{format}', delete=False) as tmp:
                if format == 'parquet':
                    df.to_parquet(tmp.name, index=False)
                elif format == 'csv':
                    df.to_csv(tmp.name, index=False)
                elif format == 'json':
                    df.to_json(tmp.name, orient='records')
                else:
                    raise ValueError(f"Unsupported format: {format}")

                # Upload to GCS
                blob = self.bucket.blob(blob_name)
                blob.upload_from_filename(tmp.name)

                # Clean up
                os.unlink(tmp.name)

            # Generate public URL if requested
            if kwargs.get('public', False):
                blob.make_public()
                url = blob.public_url
            else:
                url = f"gs://{self.bucket_name}/{blob_name}"

            logger.info(f"Uploaded dataset to: {url}")
            return url

        except Exception as e:
            logger.error(f"Error uploading to GCS: {e}")
            raise

    def download_dataset(self,
                        dataset_path: str,
                        format: str = 'auto') -> pd.DataFrame:
        """Download dataset from GCS."""
        try:
            # Parse GCS path
            if dataset_path.startswith('gs://'):
                bucket_name, blob_name = dataset_path[5:].split('/', 1)
                bucket = self.gcs_client.bucket(bucket_name)
            else:
                blob_name = dataset_path
                bucket = self.bucket

            blob = bucket.blob(blob_name)

            # Download to temporary file
            with tempfile.NamedTemporaryFile(delete=False) as tmp:
                blob.download_to_filename(tmp.name)

                # Determine format
                if format == 'auto':
                    if blob_name.endswith('.parquet'):
                        format = 'parquet'
                    elif blob_name.endswith('.csv'):
                        format = 'csv'
                    elif blob_name.endswith('.json'):
                        format = 'json'
                    else:
                        raise ValueError(f"Cannot determine format for: {blob_name}")

                # Load DataFrame
                if format == 'parquet':
                    df = pd.read_parquet(tmp.name)
                elif format == 'csv':
                    df = pd.read_csv(tmp.name)
                elif format == 'json':
                    df = pd.read_json(tmp.name)
                else:
                    raise ValueError(f"Unsupported format: {format}")

                # Clean up
                os.unlink(tmp.name)

            logger.info(f"Downloaded dataset from: {dataset_path}")
            return df

        except Exception as e:
            logger.error(f"Error downloading from GCS: {e}")
            raise

    def list_datasets(self, prefix: str = '') -> List[str]:
        """List datasets in GCS bucket."""
        try:
            blobs = self.bucket.list_blobs(prefix=f"datasets/{prefix}")

            datasets = []
            for blob in blobs:
                datasets.append(f"gs://{self.bucket_name}/{blob.name}")

            return datasets

        except Exception as e:
            logger.error(f"Error listing GCS datasets: {e}")
            return []

    def delete_dataset(self, dataset_path: str) -> bool:
        """Delete dataset from GCS."""
        try:
            if dataset_path.startswith('gs://'):
                bucket_name, blob_name = dataset_path[5:].split('/', 1)
                bucket = self.gcs_client.bucket(bucket_name)
            else:
                blob_name = dataset_path
                bucket = self.bucket

            blob = bucket.blob(blob_name)
            blob.delete()

            logger.info(f"Deleted dataset: {dataset_path}")
            return True

        except Exception as e:
            logger.error(f"Error deleting from GCS: {e}")
            return False

class AzureConnector(CloudStorageConnector):
    """Azure Blob Storage connector for dataset storage."""

    def __init__(self,
                 container_name: str,
                 account_name: Optional[str] = None,
                 account_key: Optional[str] = None,
                 connection_string: Optional[str] = None):
        if not AZURE_AVAILABLE:
            raise ImportError("Azure Storage dependencies not available. Install with: pip install azure-storage-blob azure-identity")

        self.container_name = container_name

        # Initialize Azure client
        if connection_string:
            self.blob_service_client = BlobServiceClient.from_connection_string(connection_string)
        elif account_name and account_key:
            account_url = f"https://{account_name}.blob.core.windows.net"
            self.blob_service_client = BlobServiceClient(
                account_url=account_url,
                credential=account_key
            )
        else:
            raise ValueError("Either connection_string or account_name+account_key required")

        # Ensure container exists
        self._ensure_container_exists()

    def _ensure_container_exists(self):
        """Create container if it doesn't exist."""
        try:
            self.blob_service_client.create_container(self.container_name)
            logger.info(f"Created Azure container: {self.container_name}")
        except AzureError as e:
            if "ContainerAlreadyExists" not in str(e):
                raise

    def upload_dataset(self,
                      df: pd.DataFrame,
                      dataset_id: str,
                      format: str = 'parquet',
                      **kwargs) -> str:
        """Upload dataset to Azure Blob Storage."""
        try:
            # Generate blob name
            blob_name = f"datasets/{dataset_id}.{format}"

            # Save to temporary file
            with tempfile.NamedTemporaryFile(suffix=f'.{format}', delete=False) as tmp:
                if format == 'parquet':
                    df.to_parquet(tmp.name, index=False)
                elif format == 'csv':
                    df.to_csv(tmp.name, index=False)
                elif format == 'json':
                    df.to_json(tmp.name, orient='records')
                else:
                    raise ValueError(f"Unsupported format: {format}")

                # Upload to Azure
                blob_client = self.blob_service_client.get_blob_client(
                    container=self.container_name,
                    blob=blob_name
                )

                with open(tmp.name, 'rb') as data:
                    blob_client.upload_blob(data, overwrite=True)

                # Clean up
                os.unlink(tmp.name)

            # Generate URL
            url = f"https://{self.blob_service_client.account_name}.blob.core.windows.net/{self.container_name}/{blob_name}"

            logger.info(f"Uploaded dataset to: {url}")
            return url

        except Exception as e:
            logger.error(f"Error uploading to Azure: {e}")
            raise

    def download_dataset(self,
                        dataset_path: str,
                        format: str = 'auto') -> pd.DataFrame:
        """Download dataset from Azure Blob Storage."""
        try:
            # Parse Azure path
            if dataset_path.startswith('https://'):
                # Extract container and blob from URL
                parts = dataset_path.split('/')
                container = parts[-2]
                blob_name = '/'.join(parts[-1:])
            else:
                blob_name = dataset_path
                container = self.container_name

            blob_client = self.blob_service_client.get_blob_client(
                container=container,
                blob=blob_name
            )

            # Download to temporary file
            with tempfile.NamedTemporaryFile(delete=False) as tmp:
                download_stream = blob_client.download_blob()
                download_stream.readinto(tmp)

                tmp.seek(0)  # Reset file pointer

                # Determine format
                if format == 'auto':
                    if blob_name.endswith('.parquet'):
                        format = 'parquet'
                    elif blob_name.endswith('.csv'):
                        format = 'csv'
                    elif blob_name.endswith('.json'):
                        format = 'json'
                    else:
                        raise ValueError(f"Cannot determine format for: {blob_name}")

                # Load DataFrame
                if format == 'parquet':
                    df = pd.read_parquet(tmp.name)
                elif format == 'csv':
                    df = pd.read_csv(tmp.name)
                elif format == 'json':
                    df = pd.read_json(tmp.name)
                else:
                    raise ValueError(f"Unsupported format: {format}")

                # Clean up
                os.unlink(tmp.name)

            logger.info(f"Downloaded dataset from: {dataset_path}")
            return df

        except Exception as e:
            logger.error(f"Error downloading from Azure: {e}")
            raise

    def list_datasets(self, prefix: str = '') -> List[str]:
        """List datasets in Azure container."""
        try:
            container_client = self.blob_service_client.get_container_client(self.container_name)
            blobs = container_client.list_blobs(name_starts_with=f"datasets/{prefix}")

            datasets = []
            for blob in blobs:
                datasets.append(
                    f"https://{self.blob_service_client.account_name}.blob.core.windows.net/"
                    f"{self.container_name}/{blob.name}"
                )

            return datasets

        except Exception as e:
            logger.error(f"Error listing Azure datasets: {e}")
            return []

    def delete_dataset(self, dataset_path: str) -> bool:
        """Delete dataset from Azure Blob Storage."""
        try:
            if dataset_path.startswith('https://'):
                # Extract container and blob from URL
                parts = dataset_path.split('/')
                container = parts[-2]
                blob_name = '/'.join(parts[-1:])
            else:
                blob_name = dataset_path
                container = self.container_name

            blob_client = self.blob_service_client.get_blob_client(
                container=container,
                blob=blob_name
            )
            blob_client.delete_blob()

            logger.info(f"Deleted dataset: {dataset_path}")
            return True

        except Exception as e:
            logger.error(f"Error deleting from Azure: {e}")
            return False

class CloudManager:
    """Unified interface for multiple cloud storage providers."""

    def __init__(self):
        self.connectors = {}

    def add_connector(self,
                     name: str,
                     connector: CloudStorageConnector):
        """Add a cloud storage connector."""
        self.connectors[name] = connector

    def upload_dataset(self,
                      df: pd.DataFrame,
                      dataset_id: str,
                      provider: str,
                      **kwargs) -> str:
        """Upload dataset using specified provider."""
        if provider not in self.connectors:
            raise ValueError(f"Unknown provider: {provider}")

        return self.connectors[provider].upload_dataset(df, dataset_id, **kwargs)

    def download_dataset(self,
                        dataset_path: str,
                        provider: Optional[str] = None,
                        **kwargs) -> pd.DataFrame:
        """Download dataset, auto-detecting provider if not specified."""
        if provider is None:
            provider = self._detect_provider(dataset_path)

        if provider not in self.connectors:
            raise ValueError(f"Unknown provider: {provider}")

        return self.connectors[provider].download_dataset(dataset_path, **kwargs)

    def list_datasets(self,
                     provider: str,
                     prefix: str = '') -> List[str]:
        """List datasets for specified provider."""
        if provider not in self.connectors:
            raise ValueError(f"Unknown provider: {provider}")

        return self.connectors[provider].list_datasets(prefix)

    def delete_dataset(self,
                      dataset_path: str,
                      provider: Optional[str] = None) -> bool:
        """Delete dataset, auto-detecting provider if not specified."""
        if provider is None:
            provider = self._detect_provider(dataset_path)

        if provider not in self.connectors:
            raise ValueError(f"Unknown provider: {provider}")

        return self.connectors[provider].delete_dataset(dataset_path)

    def _detect_provider(self, dataset_path: str) -> str:
        """Detect cloud provider from dataset path."""
        if dataset_path.startswith('s3://'):
            return 'aws'
        elif dataset_path.startswith('gs://'):
            return 'gcs'
        elif 'blob.core.windows.net' in dataset_path:
            return 'azure'
        else:
            raise ValueError(f"Cannot detect provider for path: {dataset_path}")

# Convenience functions
def create_aws_connector(bucket_name: str, **kwargs) -> AWSConnector:
    """Create AWS S3 connector."""
    return AWSConnector(bucket_name, **kwargs)

def create_gcs_connector(bucket_name: str, **kwargs) -> GCSConnector:
    """Create Google Cloud Storage connector."""
    return GCSConnector(bucket_name, **kwargs)

def create_azure_connector(container_name: str, **kwargs) -> AzureConnector:
    """Create Azure Blob Storage connector."""
    return AzureConnector(container_name, **kwargs)

def create_cloud_manager() -> CloudManager:
    """Create cloud manager instance."""
    return CloudManager()