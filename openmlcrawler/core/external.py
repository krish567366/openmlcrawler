"""
External Ecosystem Integration Module for openmlcrawler.

Integrates with external data platforms and APIs for enhanced dataset discovery.
"""

import requests
import pandas as pd
from typing import Dict, Any, List, Optional, Union
import logging
from datetime import datetime
import json
from pathlib import Path
import os

# Set dummy Kaggle credentials to prevent authentication error
os.environ['KAGGLE_USERNAME'] = 'dummy'
os.environ['KAGGLE_KEY'] = 'dummy'

try:
    import kaggle
    KAGGLE_AVAILABLE = True
except ImportError:
    kaggle = None
    KAGGLE_AVAILABLE = False

try:
    from googleapiclient.discovery import build
    GOOGLE_API_AVAILABLE = True
except ImportError:
    GOOGLE_API_AVAILABLE = False
import time

logger = logging.getLogger(__name__)

class KaggleConnector:
    """Kaggle API connector for dataset discovery and download."""

    def __init__(self, api_key: Optional[str] = None):
        if not KAGGLE_AVAILABLE:
            raise ImportError("kaggle package not installed. Install with: pip install kaggle")

        self.api_key = api_key
        if api_key:
            # Set up Kaggle API credentials
            kaggle.api.authenticate()

    def search_datasets(self,
                       query: str,
                       size: Optional[str] = None,
                       file_type: Optional[str] = None,
                       license_name: Optional[str] = None,
                       max_results: int = 20) -> List[Dict[str, Any]]:
        """
        Search for datasets on Kaggle.

        Args:
            query: Search query
            size: Dataset size filter (e.g., 'small', 'medium', 'large')
            file_type: File type filter (e.g., 'csv', 'json')
            license_name: License filter
            max_results: Maximum number of results

        Returns:
            List of dataset metadata
        """
        try:
            # Use Kaggle API to search datasets
            datasets = kaggle.api.datasets_list(
                search=query,
                size=size,
                file_type=file_type,
                license_name=license_name
            )

            results = []
            for dataset in datasets[:max_results]:
                results.append({
                    'title': dataset.title,
                    'owner': dataset.ownerName,
                    'slug': f"{dataset.ownerName}/{dataset.slug}",
                    'description': dataset.description or '',
                    'url': f"https://www.kaggle.com/datasets/{dataset.ownerName}/{dataset.slug}",
                    'size': dataset.size,
                    'last_updated': dataset.lastUpdated,
                    'download_count': dataset.downloadCount,
                    'vote_count': dataset.voteCount,
                    'tags': [tag for tag in (dataset.tags or [])],
                    'license': dataset.licenseName,
                    'source': 'kaggle'
                })

            return results

        except Exception as e:
            logger.error(f"Error searching Kaggle datasets: {e}")
            return []

    def download_dataset(self,
                        dataset_slug: str,
                        download_path: str = './downloads',
                        unzip: bool = True) -> str:
        """
        Download a dataset from Kaggle.

        Args:
            dataset_slug: Dataset slug (owner/dataset-name)
            download_path: Local download path
            unzip: Whether to unzip the downloaded file

        Returns:
            Path to downloaded dataset
        """
        try:
            Path(download_path).mkdir(exist_ok=True)

            # Download dataset
            kaggle.api.dataset_download_files(
                dataset_slug,
                path=download_path,
                unzip=unzip
            )

            logger.info(f"Downloaded Kaggle dataset: {dataset_slug}")
            return download_path

        except Exception as e:
            logger.error(f"Error downloading Kaggle dataset {dataset_slug}: {e}")
            raise

    def get_dataset_metadata(self, dataset_slug: str) -> Dict[str, Any]:
        """Get detailed metadata for a Kaggle dataset."""
        try:
            dataset = kaggle.api.dataset_view(dataset_slug)

            return {
                'title': dataset.title,
                'subtitle': dataset.subtitle,
                'description': dataset.description,
                'owner': dataset.ownerName,
                'slug': dataset_slug,
                'url': f"https://www.kaggle.com/datasets/{dataset_slug}",
                'files': [
                    {
                        'name': file.name,
                        'size': file.totalBytes,
                        'description': file.description
                    }
                    for file in (dataset.files or [])
                ],
                'usability': dataset.usabilityRating,
                'license': dataset.licenseName,
                'last_updated': dataset.lastUpdated,
                'source': 'kaggle'
            }

        except Exception as e:
            logger.error(f"Error getting Kaggle dataset metadata: {e}")
            return {}

class GoogleDatasetSearchConnector:
    """Google Dataset Search API connector."""

    def __init__(self, api_key: Optional[str] = None):
        if not GOOGLE_API_AVAILABLE:
            raise ImportError("google-api-python-client not installed. Install with: pip install google-api-python-client")

        self.api_key = api_key
        self.service = None

        if api_key:
            try:
                self.service = build('datasets', 'v1', developerKey=api_key)
            except Exception as e:
                logger.warning(f"Failed to initialize Google Dataset Search API: {e}")

    def search_datasets(self,
                       query: str,
                       max_results: int = 20) -> List[Dict[str, Any]]:
        """
        Search for datasets using Google Dataset Search.

        Args:
            query: Search query
            max_results: Maximum number of results

        Returns:
            List of dataset metadata
        """
        if not self.service:
            logger.warning("Google Dataset Search API not initialized")
            return []

        try:
            # Use Google Dataset Search API
            request = self.service.datasets().list(q=query)
            response = request.execute()

            results = []
            for item in response.get('datasets', [])[:max_results]:
                distribution = item.get('distribution', [{}])[0]

                results.append({
                    'title': item.get('name', ''),
                    'description': item.get('description', ''),
                    'url': item.get('url', ''),
                    'publisher': item.get('publisher', {}).get('name', ''),
                    'license': item.get('license', ''),
                    'keywords': item.get('keywords', []),
                    'distribution_url': distribution.get('contentUrl', ''),
                    'format': distribution.get('encodingFormat', ''),
                    'date_published': item.get('datePublished', ''),
                    'source': 'google_dataset_search'
                })

            return results

        except Exception as e:
            logger.error(f"Error searching Google Dataset Search: {e}")
            return []

class ZenodoConnector:
    """Zenodo API connector for research data."""

    def __init__(self, access_token: Optional[str] = None):
        self.base_url = "https://zenodo.org/api"
        self.access_token = access_token
        self.headers = {
            'Authorization': f'Bearer {access_token}' if access_token else None
        }

    def search_datasets(self,
                       query: str,
                       resource_type: str = 'dataset',
                       max_results: int = 20) -> List[Dict[str, Any]]:
        """
        Search for datasets on Zenodo.

        Args:
            query: Search query
            resource_type: Type of resource (dataset, software, etc.)
            max_results: Maximum number of results

        Returns:
            List of dataset metadata
        """
        try:
            params = {
                'q': query,
                'type': resource_type,
                'size': max_results,
                'sort': 'bestmatch'
            }

            response = requests.get(
                f"{self.base_url}/records",
                params=params,
                headers=self.headers
            )
            response.raise_for_status()

            data = response.json()

            results = []
            for record in data.get('hits', {}).get('hits', []):
                metadata = record.get('metadata', {})

                results.append({
                    'title': metadata.get('title', ''),
                    'description': metadata.get('description', ''),
                    'doi': metadata.get('doi', ''),
                    'url': f"https://zenodo.org/record/{record['id']}",
                    'creators': [
                        creator.get('name', '') for creator in metadata.get('creators', [])
                    ],
                    'keywords': metadata.get('keywords', []),
                    'license': metadata.get('license', {}).get('id', ''),
                    'publication_date': metadata.get('publication_date', ''),
                    'access_right': metadata.get('access_right', ''),
                    'files': len(record.get('files', [])),
                    'downloads': record.get('stats', {}).get('downloads', 0),
                    'views': record.get('stats', {}).get('views', 0),
                    'source': 'zenodo'
                })

            return results

        except Exception as e:
            logger.error(f"Error searching Zenodo datasets: {e}")
            return []

    def download_dataset(self,
                        record_id: str,
                        download_path: str = './downloads') -> str:
        """
        Download files from a Zenodo record.

        Args:
            record_id: Zenodo record ID
            download_path: Local download path

        Returns:
            Path to downloaded files
        """
        try:
            Path(download_path).mkdir(exist_ok=True)

            # Get record files
            response = requests.get(
                f"{self.base_url}/records/{record_id}",
                headers=self.headers
            )
            response.raise_for_status()

            record = response.json()
            files = record.get('files', [])

            downloaded_files = []
            for file_info in files:
                file_url = file_info['links']['download']
                filename = file_info['filename']

                # Download file
                file_response = requests.get(file_url, headers=self.headers)
                file_response.raise_for_status()

                file_path = Path(download_path) / filename
                with open(file_path, 'wb') as f:
                    f.write(file_response.content)

                downloaded_files.append(str(file_path))

            logger.info(f"Downloaded {len(downloaded_files)} files from Zenodo record {record_id}")
            return download_path

        except Exception as e:
            logger.error(f"Error downloading Zenodo dataset {record_id}: {e}")
            raise

class DataCiteConnector:
    """DataCite API connector for DOI-based dataset discovery."""

    def __init__(self):
        self.base_url = "https://api.datacite.org"

    def search_datasets(self,
                       query: str,
                       resource_type: str = 'Dataset',
                       max_results: int = 20) -> List[Dict[str, Any]]:
        """
        Search for datasets using DataCite API.

        Args:
            query: Search query
            resource_type: Type of resource
            max_results: Maximum number of results

        Returns:
            List of dataset metadata
        """
        try:
            params = {
                'query': query,
                'resource-type-id': resource_type,
                'page[size]': max_results,
                'sort': 'relevance'
            }

            response = requests.get(
                f"{self.base_url}/dois",
                params=params
            )
            response.raise_for_status()

            data = response.json()

            results = []
            for doi_data in data.get('data', []):
                attributes = doi_data.get('attributes', {})

                results.append({
                    'title': attributes.get('titles', [{}])[0].get('title', ''),
                    'description': attributes.get('descriptions', [{}])[0].get('description', ''),
                    'doi': doi_data.get('id', ''),
                    'url': attributes.get('url', ''),
                    'creators': [
                        creator.get('name', '') for creator in attributes.get('creators', [])
                    ],
                    'publisher': attributes.get('publisher', ''),
                    'publication_year': attributes.get('publicationYear', ''),
                    'subjects': [
                        subject.get('subject', '') for subject in attributes.get('subjects', [])
                    ],
                    'rights': attributes.get('rightsList', []),
                    'source': 'datacite'
                })

            return results

        except Exception as e:
            logger.error(f"Error searching DataCite datasets: {e}")
            return []

class ExternalDataManager:
    """Unified interface for external data platform integrations."""

    def __init__(self):
        self.connectors = {}

    def add_connector(self,
                     name: str,
                     connector: Union[KaggleConnector, GoogleDatasetSearchConnector,
                                    ZenodoConnector, DataCiteConnector]):
        """Add an external data connector."""
        self.connectors[name] = connector

    def search_all_platforms(self,
                           query: str,
                           max_results_per_platform: int = 10) -> Dict[str, List[Dict[str, Any]]]:
        """
        Search for datasets across all configured platforms.

        Args:
            query: Search query
            max_results_per_platform: Maximum results per platform

        Returns:
            Dictionary of platform results
        """
        results = {}

        for name, connector in self.connectors.items():
            try:
                platform_results = connector.search_datasets(
                    query=query,
                    max_results=max_results_per_platform
                )
                results[name] = platform_results

                logger.info(f"Found {len(platform_results)} results from {name}")

            except Exception as e:
                logger.error(f"Error searching {name}: {e}")
                results[name] = []

        return results

    def get_unified_search_results(self,
                                 query: str,
                                 max_results: int = 50) -> List[Dict[str, Any]]:
        """
        Get unified search results across all platforms.

        Args:
            query: Search query
            max_results: Maximum total results

        Returns:
            Unified list of results ranked by relevance
        """
        platform_results = self.search_all_platforms(query, max_results // len(self.connectors) if self.connectors else max_results)

        # Flatten and rank results
        all_results = []
        for platform, results in platform_results.items():
            for result in results:
                result['_platform'] = platform
                result['_score'] = self._calculate_relevance_score(result, query)
                all_results.append(result)

        # Sort by relevance score
        all_results.sort(key=lambda x: x['_score'], reverse=True)

        return all_results[:max_results]

    def _calculate_relevance_score(self, result: Dict[str, Any], query: str) -> float:
        """Calculate relevance score for a search result."""
        score = 0.0
        query_lower = query.lower()

        # Title relevance
        title = result.get('title', '').lower()
        if query_lower in title:
            score += 1.0
            if title.startswith(query_lower):
                score += 0.5

        # Description relevance
        description = result.get('description', '').lower()
        if query_lower in description:
            score += 0.5

        # Keywords/tags relevance
        keywords = ' '.join(result.get('keywords', []) + result.get('tags', [])).lower()
        if query_lower in keywords:
            score += 0.3

        # Platform bonus (some platforms may be more reliable)
        platform = result.get('_platform', '')
        if platform == 'zenodo':
            score += 0.2  # Academic/research data bonus
        elif platform == 'datacite':
            score += 0.1  # DOI-based data bonus

        return score

# Convenience functions
def create_kaggle_connector(api_key: Optional[str] = None) -> KaggleConnector:
    """Create Kaggle connector."""
    return KaggleConnector(api_key)

def create_google_dataset_connector(api_key: Optional[str] = None) -> GoogleDatasetSearchConnector:
    """Create Google Dataset Search connector."""
    return GoogleDatasetSearchConnector(api_key)

def create_zenodo_connector(access_token: Optional[str] = None) -> ZenodoConnector:
    """Create Zenodo connector."""
    return ZenodoConnector(access_token)

def create_datacite_connector() -> DataCiteConnector:
    """Create DataCite connector."""
    return DataCiteConnector()

def create_external_data_manager() -> ExternalDataManager:
    """Create external data manager."""
    return ExternalDataManager()