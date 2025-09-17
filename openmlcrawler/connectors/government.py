"""
Government data portal connectors for US, EU, UK, and other international sources.
"""

import pandas as pd
import requests
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List, Union
import logging
import json
import xml.etree.ElementTree as ET

logger = logging.getLogger(__name__)

class USGovernmentConnector:
    """Connector for US Government data portals (data.gov, census.gov, etc.)."""

    BASE_URL = "https://www.data.gov"
    API_BASE = "https://api.data.gov"

    def __init__(self, api_key: Optional[str] = None):
        """
        Initialize US Government connector.

        Args:
            api_key: Data.gov API key
        """
        self.api_key = api_key
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "OpenMLCrawler/1.0",
            "Accept": "application/json"
        })

    def search_datasets(self,
                       query: str = "",
                       limit: int = 100,
                       data_types: Optional[List[str]] = None) -> pd.DataFrame:
        """
        Search for datasets on data.gov.

        Args:
            query: Search query
            limit: Maximum number of results
            data_types: Filter by data types

        Returns:
            DataFrame with dataset metadata
        """
        endpoint = f"{self.API_BASE}/search"
        params = {
            "query": query,
            "limit": min(limit, 1000),
            "sort": "metadata_modified desc"
        }

        if data_types:
            params["dataTypes"] = ",".join(data_types)

        try:
            response = self.session.get(endpoint, params=params)
            response.raise_for_status()
            data = response.json()

            if 'results' not in data:
                logger.warning("No datasets found")
                return pd.DataFrame()

            datasets = []
            for item in data['results']:
                dataset = {
                    'id': item.get('id', ''),
                    'title': item.get('title', ''),
                    'description': item.get('description', ''),
                    'organization': item.get('organization', {}).get('name', ''),
                    'modified': item.get('metadata_modified', ''),
                    'created': item.get('metadata_created', ''),
                    'tags': [tag['name'] for tag in item.get('tags', [])],
                    'resources': len(item.get('resources', [])),
                    'format': item.get('format', ''),
                    'url': item.get('url', '')
                }
                datasets.append(dataset)

            df = pd.DataFrame(datasets)
            if not df.empty:
                df['modified'] = pd.to_datetime(df['modified'], errors='coerce')
                df['created'] = pd.to_datetime(df['created'], errors='coerce')

            logger.info(f"Retrieved {len(df)} datasets from data.gov")
            return df

        except Exception as e:
            logger.error(f"Error fetching data.gov datasets: {e}")
            return pd.DataFrame()

    def get_census_data(self,
                       dataset: str = "acs/acs5",
                       variables: Optional[List[str]] = None,
                       geography: str = "us:*",
                       year: int = 2020) -> pd.DataFrame:
        """
        Get US Census data.

        Args:
            dataset: Census dataset name
            variables: List of variables to retrieve
            geography: Geographic level
            year: Census year

        Returns:
            DataFrame with census data
        """
        if variables is None:
            variables = ["B01003_001E"]  # Total population

        base_url = f"https://api.census.gov/data/{year}/{dataset}"
        params = {
            "get": ",".join(variables),
            "for": geography
        }

        try:
            response = self.session.get(base_url, params=params)
            response.raise_for_status()
            data = response.json()

            if len(data) < 2:  # Need header + at least one data row
                logger.warning("No census data found")
                return pd.DataFrame()

            # First row is headers
            headers = data[0]
            rows = data[1:]

            df = pd.DataFrame(rows, columns=headers)
            logger.info(f"Retrieved {len(df)} census records")
            return df

        except Exception as e:
            logger.error(f"Error fetching census data: {e}")
            return pd.DataFrame()


class EUOpenDataConnector:
    """Connector for European Union Open Data Portal."""

    BASE_URL = "https://data.europa.eu/api/hub/search"

    def __init__(self):
        """Initialize EU Open Data connector."""
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "OpenMLCrawler/1.0",
            "Accept": "application/json"
        })

    def search_datasets(self,
                       query: str = "",
                       limit: int = 100,
                       countries: Optional[List[str]] = None) -> pd.DataFrame:
        """
        Search for datasets on EU Open Data Portal.

        Args:
            query: Search query
            limit: Maximum number of results
            countries: Filter by countries

        Returns:
            DataFrame with dataset metadata
        """
        params = {
            "q": query,
            "limit": min(limit, 1000),
            "sort": "modified desc"
        }

        if countries:
            params["country"] = ",".join(countries)

        try:
            response = self.session.get(self.BASE_URL, params=params)
            response.raise_for_status()
            data = response.json()

            if 'result' not in data or 'results' not in data['result']:
                logger.warning("No datasets found")
                return pd.DataFrame()

            datasets = []
            for item in data['result']['results']:
                dataset = {
                    'id': item.get('id', ''),
                    'title': item.get('title', ''),
                    'description': item.get('description', ''),
                    'publisher': item.get('publisher', ''),
                    'modified': item.get('modified', ''),
                    'created': item.get('issued', ''),
                    'country': item.get('country', ''),
                    'language': item.get('language', ''),
                    'format': item.get('format', ''),
                    'url': item.get('access_url', [{}])[0].get('url', '') if item.get('access_url') else ''
                }
                datasets.append(dataset)

            df = pd.DataFrame(datasets)
            if not df.empty:
                df['modified'] = pd.to_datetime(df['modified'], errors='coerce')
                df['created'] = pd.to_datetime(df['created'], errors='coerce')

            logger.info(f"Retrieved {len(df)} datasets from EU Open Data")
            return df

        except Exception as e:
            logger.error(f"Error fetching EU Open Data: {e}")
            return pd.DataFrame()


class UKGovernmentConnector:
    """Connector for UK Government data portals."""

    BASE_URL = "https://www.data.gov.uk/api/3"

    def __init__(self):
        """Initialize UK Government connector."""
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "OpenMLCrawler/1.0",
            "Accept": "application/json"
        })

    def search_datasets(self,
                       query: str = "",
                       limit: int = 100,
                       organization: Optional[str] = None) -> pd.DataFrame:
        """
        Search for datasets on data.gov.uk.

        Args:
            query: Search query
            limit: Maximum number of results
            organization: Filter by organization

        Returns:
            DataFrame with dataset metadata
        """
        endpoint = f"{self.BASE_URL}/action/package_search"
        params = {
            "q": query,
            "rows": min(limit, 1000),
            "sort": "metadata_modified desc"
        }

        if organization:
            params["fq"] = f"organization:{organization}"

        try:
            response = self.session.get(endpoint, params=params)
            response.raise_for_status()
            data = response.json()

            if 'result' not in data or 'results' not in data['result']:
                logger.warning("No datasets found")
                return pd.DataFrame()

            datasets = []
            for item in data['result']['results']:
                dataset = {
                    'id': item.get('id', ''),
                    'title': item.get('title', ''),
                    'notes': item.get('notes', ''),
                    'organization': item.get('organization', {}).get('title', ''),
                    'metadata_modified': item.get('metadata_modified', ''),
                    'metadata_created': item.get('metadata_created', ''),
                    'tags': [tag['name'] for tag in item.get('tags', [])],
                    'resources': len(item.get('resources', [])),
                    'license': item.get('license_title', ''),
                    'url': item.get('url', '')
                }
                datasets.append(dataset)

            df = pd.DataFrame(datasets)
            if not df.empty:
                df['metadata_modified'] = pd.to_datetime(df['metadata_modified'], errors='coerce')
                df['metadata_created'] = pd.to_datetime(df['metadata_created'], errors='coerce')

            logger.info(f"Retrieved {len(df)} datasets from data.gov.uk")
            return df

        except Exception as e:
            logger.error(f"Error fetching UK government data: {e}")
            return pd.DataFrame()


class IndianGovernmentConnector:
    """Connector for Indian Government data portals."""

    BASE_URL = "https://data.gov.in"
    API_BASE = "https://api.data.gov.in"

    def __init__(self, api_key: Optional[str] = None):
        """
        Initialize Indian Government connector.

        Args:
            api_key: data.gov.in API key
        """
        self.api_key = api_key
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "OpenMLCrawler/1.0",
            "Accept": "application/json"
        })

    def search_datasets(self,
                       query: str = "",
                       limit: int = 100,
                       sector: Optional[str] = None) -> pd.DataFrame:
        """
        Search for datasets on data.gov.in.

        Args:
            query: Search query
            limit: Maximum number of results
            sector: Filter by sector

        Returns:
            DataFrame with dataset metadata
        """
        endpoint = f"{self.API_BASE}/resource"
        params = {
            "format": "json",
            "limit": min(limit, 1000),
            "offset": 0,
            "filters[title]": query
        }

        if self.api_key:
            params["api-key"] = self.api_key

        if sector:
            params["filters[sector]"] = sector

        try:
            response = self.session.get(endpoint, params=params)
            response.raise_for_status()
            data = response.json()

            if 'records' not in data:
                logger.warning("No datasets found")
                return pd.DataFrame()

            datasets = []
            for item in data['records']:
                dataset = {
                    'id': item.get('index', ''),
                    'title': item.get('title', ''),
                    'description': item.get('desc', ''),
                    'organization': item.get('org_name', ''),
                    'sector': item.get('sector', ''),
                    'source': item.get('source', ''),
                    'created_date': item.get('created_date', ''),
                    'updated_date': item.get('updated_date', ''),
                    'file_path': item.get('file_path', ''),
                    'download_count': item.get('download_count', 0)
                }
                datasets.append(dataset)

            df = pd.DataFrame(datasets)
            if not df.empty:
                df['created_date'] = pd.to_datetime(df['created_date'], errors='coerce')
                df['updated_date'] = pd.to_datetime(df['updated_date'], errors='coerce')

            logger.info(f"Retrieved {len(df)} datasets from data.gov.in")
            return df

        except Exception as e:
            logger.error(f"Error fetching Indian government data: {e}")
            return pd.DataFrame()


# Convenience functions for easy access

def load_us_gov_dataset(query: str = "", api_key: Optional[str] = None, **kwargs) -> pd.DataFrame:
    """
    Load US Government dataset.

    Args:
        query: Search query
        api_key: Data.gov API key
        **kwargs: Additional parameters

    Returns:
        DataFrame with dataset metadata
    """
    connector = USGovernmentConnector(api_key)
    return connector.search_datasets(query, **kwargs)


def load_eu_gov_dataset(query: str = "", **kwargs) -> pd.DataFrame:
    """
    Load EU Government dataset.

    Args:
        query: Search query
        **kwargs: Additional parameters

    Returns:
        DataFrame with dataset metadata
    """
    connector = EUOpenDataConnector()
    return connector.search_datasets(query, **kwargs)


def load_uk_gov_dataset(query: str = "", **kwargs) -> pd.DataFrame:
    """
    Load UK Government dataset.

    Args:
        query: Search query
        **kwargs: Additional parameters

    Returns:
        DataFrame with dataset metadata
    """
    connector = UKGovernmentConnector()
    return connector.search_datasets(query, **kwargs)


def load_india_gov_dataset(query: str = "", api_key: Optional[str] = None, **kwargs) -> pd.DataFrame:
    """
    Load Indian Government dataset.

    Args:
        query: Search query
        api_key: data.gov.in API key
        **kwargs: Additional parameters

    Returns:
        DataFrame with dataset metadata
    """
    connector = IndianGovernmentConnector(api_key)
    return connector.search_datasets(query, **kwargs)