"""
Core crawling functionality for openmlcrawler.

Supports sync and async crawling of web datasets.
"""

import asyncio
import aiohttp
import requests
import pandas as pd
from typing import Dict, Any, Optional, Union, List
from urllib.parse import urlparse
import logging

logger = logging.getLogger(__name__)

class Crawler:
    """Main crawler class for fetching data from URLs."""

    def __init__(self, timeout: int = 30, retries: int = 3):
        self.timeout = timeout
        self.retries = retries
        self.session = None

    def crawl_sync(self, url: str, headers: Optional[Dict[str, str]] = None) -> str:
        """
        Synchronously crawl a URL.

        Args:
            url: URL to crawl
            headers: Optional HTTP headers

        Returns:
            Raw response text
        """
        for attempt in range(self.retries):
            try:
                response = requests.get(
                    url,
                    headers=headers or {},
                    timeout=self.timeout
                )
                response.raise_for_status()
                return response.text
            except Exception as e:
                if attempt == self.retries - 1:
                    raise e
                logger.warning(f"Attempt {attempt + 1} failed: {e}")
                continue

    async def crawl_async(self, url: str, headers: Optional[Dict[str, str]] = None) -> str:
        """
        Asynchronously crawl a URL.

        Args:
            url: URL to crawl
            headers: Optional HTTP headers

        Returns:
            Raw response text
        """
        if not self.session:
            self.session = aiohttp.ClientSession()

        for attempt in range(self.retries):
            try:
                async with self.session.get(
                    url,
                    headers=headers or {},
                    timeout=aiohttp.ClientTimeout(total=self.timeout)
                ) as response:
                    response.raise_for_status()
                    return await response.text()
            except Exception as e:
                if attempt == self.retries - 1:
                    raise e
                logger.warning(f"Attempt {attempt + 1} failed: {e}")
                continue

    async def crawl_multiple_urls(self, urls: List[str], headers: Optional[Dict[str, str]] = None) -> Dict[str, str]:
        """
        Crawl multiple URLs asynchronously.

        Args:
            urls: List of URLs to crawl
            headers: Optional HTTP headers

        Returns:
            Dictionary mapping URL to content
        """
        if not self.session:
            self.session = aiohttp.ClientSession()

        tasks = [self._crawl_single_url(url, headers) for url in urls]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        result_dict = {}
        for url, result in zip(urls, results):
            if isinstance(result, Exception):
                logger.error(f"Error crawling {url}: {result}")
                result_dict[url] = ""
            else:
                result_dict[url] = result

        return result_dict

    async def _crawl_single_url(self, url: str, headers: Optional[Dict[str, str]] = None) -> str:
        """Crawl a single URL (helper for crawl_multiple_urls)."""
        for attempt in range(self.retries):
            try:
                async with self.session.get(
                    url,
                    headers=headers or {},
                    timeout=aiohttp.ClientTimeout(total=self.timeout)
                ) as response:
                    response.raise_for_status()
                    return await response.text()
            except Exception as e:
                if attempt == self.retries - 1:
                    raise e
                logger.warning(f"Attempt {attempt + 1} failed for {url}: {e}")
                continue

    async def close(self):
        """Close the async session."""
        if self.session:
            await self.session.close()

def crawl_and_prepare(
    source: Union[str, Dict[str, Any]],
    data_type: str = "auto",
    **kwargs
) -> pd.DataFrame:
    """
    Crawl and prepare a dataset from a source.

    Args:
        source: URL string or dict with source info
        data_type: Type of data ('csv', 'json', 'xml', 'html', 'auto')
        **kwargs: Additional parameters for parsing

    Returns:
        Prepared pandas DataFrame
    """
    from .parsers import parse_data

    if isinstance(source, str):
        # URL source
        crawler = Crawler()
        try:
            if asyncio.iscoroutinefunction(crawler.crawl_async):
                raw_data = asyncio.run(crawler.crawl_async(source))
            else:
                raw_data = crawler.crawl_sync(source)
        finally:
            if hasattr(crawler, 'close'):
                asyncio.run(crawler.close())
    else:
        # Dict source (for future extensions)
        raise NotImplementedError("Dict sources not yet implemented")

    # Auto-detect data type if needed
    if data_type == "auto":
        data_type = _detect_data_type(source if isinstance(source, str) else "", raw_data)

    # Parse the data
    df = parse_data(raw_data, data_type, **kwargs)

    return df

def _detect_data_type(url: str, content: str) -> str:
    """
    Auto-detect data type from URL and content.

    Args:
        url: Source URL
        content: Raw content

    Returns:
        Detected data type
    """
    # Check URL extension
    parsed = urlparse(url)
    path = parsed.path.lower()

    if path.endswith('.csv'):
        return 'csv'
    elif path.endswith(('.json', '.geojson')):
        return 'json'
    elif path.endswith('.xml'):
        return 'xml'
    elif path.endswith(('.html', '.htm')):
        return 'html'
    elif path.endswith('.pdf'):
        return 'pdf'

    # Check content
    content_lower = content.lower().strip()
    if content_lower.startswith('{') or content_lower.startswith('['):
        return 'json'
    elif '<html' in content_lower:
        return 'html'
    elif '<?xml' in content_lower or '<root' in content_lower:
        return 'xml'
    else:
        # Default to CSV
        return 'csv'