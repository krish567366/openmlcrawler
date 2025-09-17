"""
Utility functions for openmlcrawler.
"""

import os
import json
import hashlib
import pickle
from typing import Dict, Any, List, Optional, Union
from datetime import datetime
import logging
import requests

logger = logging.getLogger(__name__)

class CacheManager:
    """Simple caching system for datasets."""

    def __init__(self, cache_dir: str = None):
        if cache_dir is None:
            cache_dir = os.path.join(os.path.expanduser('~'), '.openmlcrawler', 'cache')
        self.cache_dir = cache_dir
        os.makedirs(self.cache_dir, exist_ok=True)

    def _get_cache_key(self, url: str, params: Dict[str, Any] = None) -> str:
        """Generate cache key from URL and parameters."""
        key_data = f"{url}_{json.dumps(params or {}, sort_keys=True)}"
        return hashlib.md5(key_data.encode()).hexdigest()

    def get(self, url: str, params: Dict[str, Any] = None) -> Optional[str]:
        """Get cached data for URL."""
        cache_key = self._get_cache_key(url, params)
        cache_file = os.path.join(self.cache_dir, f"{cache_key}.pkl")

        if os.path.exists(cache_file):
            try:
                with open(cache_file, 'rb') as f:
                    cached_data = pickle.load(f)
                    # Check if cache is still valid (24 hours)
                    if datetime.now().timestamp() - cached_data['timestamp'] < 86400:
                        logger.info(f"Cache hit for {url}")
                        return cached_data['data']
                    else:
                        os.remove(cache_file)  # Remove expired cache
            except Exception as e:
                logger.warning(f"Error reading cache: {e}")
                if os.path.exists(cache_file):
                    os.remove(cache_file)

        return None

    def set(self, url: str, data: str, params: Dict[str, Any] = None):
        """Cache data for URL."""
        cache_key = self._get_cache_key(url, params)
        cache_file = os.path.join(self.cache_dir, f"{cache_key}.pkl")

        cache_data = {
            'data': data,
            'timestamp': datetime.now().timestamp(),
            'url': url,
            'params': params
        }

        try:
            with open(cache_file, 'wb') as f:
                pickle.dump(cache_data, f)
            logger.info(f"Cached data for {url}")
        except Exception as e:
            logger.warning(f"Error writing cache: {e}")

    def clear(self):
        """Clear all cached data."""
        import shutil
        if os.path.exists(self.cache_dir):
            shutil.rmtree(self.cache_dir)
            os.makedirs(self.cache_dir, exist_ok=True)
        logger.info("Cache cleared")

# Global cache instance
cache_manager = CacheManager()

def search_open_data(query: str, max_results: int = 10) -> List[Dict[str, Any]]:
    """
    Search for open datasets.

    Args:
        query: Search query
        max_results: Maximum number of results

    Returns:
        List of dataset information
    """
    # Simple mock implementation - can be enhanced with actual APIs
    mock_results = [
        {
            'title': 'COVID-19 Dataset',
            'description': 'Global COVID-19 statistics',
            'url': 'https://datahub.io/core/covid-19/countries.csv',
            'source': 'datahub.io',
            'format': 'csv'
        },
        {
            'title': 'World Population Data',
            'description': 'Population statistics by country',
            'url': 'https://datahub.io/core/population/world-cities-population.csv',
            'source': 'datahub.io',
            'format': 'csv'
        },
        {
            'title': 'Climate Change Data',
            'description': 'Global temperature and climate data',
            'url': 'https://datahub.io/core/climate-change/climate-change.csv',
            'source': 'datahub.io',
            'format': 'csv'
        }
    ]

    # Filter by query
    results = [r for r in mock_results if query.lower() in r['title'].lower() or query.lower() in r['description'].lower()]
    return results[:max_results]

def validate_url(url: str) -> bool:
    """Validate if URL is accessible."""
    try:
        response = requests.head(url, timeout=10)
        return response.status_code == 200
    except:
        return False

def get_file_info(filepath: str) -> Dict[str, Any]:
    """Get information about a file."""
    if not os.path.exists(filepath):
        return {}

    stat = os.stat(filepath)
    return {
        'size': stat.st_size,
        'modified': datetime.fromtimestamp(stat.st_mtime).isoformat(),
        'extension': os.path.splitext(filepath)[1],
        'exists': True
    }

def setup_logging(level: str = 'INFO', log_file: Optional[str] = None):
    """Setup logging configuration."""
    log_level = getattr(logging, level.upper(), logging.INFO)

    handlers = [logging.StreamHandler()]
    if log_file:
        handlers.append(logging.FileHandler(log_file))

    logging.basicConfig(
        level=log_level,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=handlers
    )

def load_config(config_path: str) -> Dict[str, Any]:
    """Load configuration from YAML or JSON file."""
    if not os.path.exists(config_path):
        return {}

    try:
        with open(config_path, 'r') as f:
            if config_path.endswith('.yaml') or config_path.endswith('.yml'):
                import yaml
                return yaml.safe_load(f)
            elif config_path.endswith('.json'):
                return json.load(f)
    except Exception as e:
        logger.warning(f"Error loading config: {e}")

    return {}

def save_config(config: Dict[str, Any], config_path: str):
    """Save configuration to file."""
    os.makedirs(os.path.dirname(config_path), exist_ok=True)

    try:
        with open(config_path, 'w') as f:
            if config_path.endswith('.yaml') or config_path.endswith('.yml'):
                import yaml
                yaml.dump(config, f, default_flow_style=False)
            elif config_path.endswith('.json'):
                json.dump(config, f, indent=2)
    except Exception as e:
        logger.warning(f"Error saving config: {e}")

class ProgressTracker:
    """Simple progress tracking."""

    def __init__(self, total: int, description: str = "Processing"):
        self.total = total
        self.current = 0
        self.description = description

    def update(self, increment: int = 1):
        """Update progress."""
        self.current += increment
        progress = (self.current / self.total) * 100
        print(f"\r{self.description}: {self.current}/{self.total} ({progress:.1f}%)", end='', flush=True)

    def finish(self):
        """Finish progress tracking."""
        print(f"\n{self.description} completed!")

def format_number(num: Union[int, float]) -> str:
    """Format large numbers with K, M, B suffixes."""
    if num < 1000:
        return str(num)
    elif num < 1000000:
        return f"{num/1000:.1f}K"
    elif num < 1000000000:
        return f"{num/1000000:.1f}M"
    else:
        return f"{num/1000000000:.1f}B"