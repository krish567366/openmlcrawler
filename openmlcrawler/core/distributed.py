"""
Distributed Crawling Module for openmlcrawler.

Provides distributed processing capabilities using Ray and Dask for large-scale data crawling.
"""

import pandas as pd
import numpy as np
from typing import Dict, Any, List, Optional, Union, Callable, Iterator
import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
import asyncio
from pathlib import Path
import time
from dataclasses import dataclass
from queue import Queue
import threading

# Optional imports for distributed computing
try:
    import ray
    RAY_AVAILABLE = True
except ImportError:
    ray = None
    RAY_AVAILABLE = False

try:
    import dask
    import dask.dataframe as dd
    from dask.distributed import Client, LocalCluster
    DASK_AVAILABLE = True
except ImportError:
    dask = None
    dd = None
    Client = None
    LocalCluster = None
    DASK_AVAILABLE = False

logger = logging.getLogger(__name__)

@dataclass
class CrawlTask:
    """Represents a single crawling task."""
    url: str
    task_id: str
    priority: int = 1
    metadata: Optional[Dict[str, Any]] = None
    retry_count: int = 0
    max_retries: int = 3

@dataclass
class CrawlResult:
    """Represents the result of a crawling task."""
    task: CrawlTask
    success: bool
    data: Optional[Any] = None
    error: Optional[str] = None
    execution_time: float = 0.0
    timestamp: Optional[float] = None

class DistributedCrawler:
    """Distributed web crawler using multiple processing strategies."""

    def __init__(self,
                 max_workers: int = 4,
                 backend: str = 'threading',
                 ray_address: Optional[str] = None):
        self.max_workers = max_workers
        self.backend = backend
        self.ray_address = ray_address
        self.task_queue = Queue()
        self.result_queue = Queue()
        self.is_running = False

        # Initialize backend
        if backend == 'ray' and RAY_AVAILABLE:
            self._init_ray()
        elif backend == 'dask' and DASK_AVAILABLE:
            self._init_dask()
        else:
            self.backend = 'threading'

    def _init_ray(self):
        """Initialize Ray backend."""
        if not ray.is_initialized():
            if self.ray_address:
                ray.init(address=self.ray_address)
            else:
                ray.init(num_cpus=self.max_workers)

    def _init_dask(self):
        """Initialize Dask backend."""
        # Dask will be initialized when needed
        pass

    def crawl_urls_distributed(self,
                             urls: List[str],
                             crawl_function: Callable,
                             batch_size: int = 10,
                             **kwargs) -> List[CrawlResult]:
        """
        Crawl URLs using distributed processing.

        Args:
            urls: List of URLs to crawl
            crawl_function: Function to process each URL
            batch_size: Number of URLs to process in each batch
            **kwargs: Additional arguments for crawl function

        Returns:
            List of crawl results
        """
        # Create tasks
        tasks = [
            CrawlTask(url=url, task_id=f"task_{i}")
            for i, url in enumerate(urls)
        ]

        # Execute based on backend
        if self.backend == 'ray' and RAY_AVAILABLE:
            return self._crawl_with_ray(tasks, crawl_function, **kwargs)
        elif self.backend == 'dask' and DASK_AVAILABLE:
            return self._crawl_with_dask(tasks, crawl_function, **kwargs)
        else:
            return self._crawl_with_threading(tasks, crawl_function, **kwargs)

    def _crawl_with_ray(self,
                       tasks: List[CrawlTask],
                       crawl_function: Callable,
                       **kwargs) -> List[CrawlResult]:
        """Crawl using Ray distributed computing."""
        @ray.remote
        def crawl_task_remote(task: CrawlTask, crawl_func: Callable, **kwargs) -> CrawlResult:
            start_time = time.time()
            try:
                data = crawl_func(task.url, **kwargs)
                execution_time = time.time() - start_time
                return CrawlResult(
                    task=task,
                    success=True,
                    data=data,
                    execution_time=execution_time,
                    timestamp=time.time()
                )
            except Exception as e:
                execution_time = time.time() - start_time
                return CrawlResult(
                    task=task,
                    success=False,
                    error=str(e),
                    execution_time=execution_time,
                    timestamp=time.time()
                )

        # Submit tasks
        futures = [
            crawl_task_remote.remote(task, crawl_function, **kwargs)
            for task in tasks
        ]

        # Collect results
        results = ray.get(futures)
        return results

    def _crawl_with_dask(self,
                        tasks: List[CrawlTask],
                        crawl_function: Callable,
                        **kwargs) -> List[CrawlResult]:
        """Crawl using Dask distributed computing."""
        # Start local cluster if not already running
        try:
            client = Client(processes=False, threads_per_worker=1, n_workers=self.max_workers)
        except:
            # Client might already be running
            client = Client.current()

        def crawl_task_dask(task: CrawlTask) -> CrawlResult:
            start_time = time.time()
            try:
                data = crawl_function(task.url, **kwargs)
                execution_time = time.time() - start_time
                return CrawlResult(
                    task=task,
                    success=True,
                    data=data,
                    execution_time=execution_time,
                    timestamp=time.time()
                )
            except Exception as e:
                execution_time = time.time() - start_time
                return CrawlResult(
                    task=task,
                    success=False,
                    error=str(e),
                    execution_time=execution_time,
                    timestamp=time.time()
                )

        # Create delayed tasks
        delayed_tasks = [dask.delayed(crawl_task_dask)(task) for task in tasks]

        # Compute results
        results = dask.compute(*delayed_tasks)

        client.close()
        return list(results)

    def _crawl_with_threading(self,
                             tasks: List[CrawlTask],
                             crawl_function: Callable,
                             **kwargs) -> List[CrawlResult]:
        """Crawl using Python threading."""
        results = []

        def worker():
            while True:
                try:
                    task = self.task_queue.get(timeout=1)
                except:
                    break

                start_time = time.time()
                try:
                    data = crawl_function(task.url, **kwargs)
                    execution_time = time.time() - start_time
                    result = CrawlResult(
                        task=task,
                        success=True,
                        data=data,
                        execution_time=execution_time,
                        timestamp=time.time()
                    )
                except Exception as e:
                    execution_time = time.time() - start_time
                    result = CrawlResult(
                        task=task,
                        success=False,
                        error=str(e),
                        execution_time=execution_time,
                        timestamp=time.time()
                    )

                results.append(result)
                self.task_queue.task_done()

        # Add tasks to queue
        for task in tasks:
            self.task_queue.put(task)

        # Start workers
        workers = []
        for _ in range(self.max_workers):
            worker_thread = threading.Thread(target=worker)
            worker_thread.start()
            workers.append(worker_thread)

        # Wait for completion
        self.task_queue.join()

        # Stop workers
        for worker_thread in workers:
            worker_thread.join()

        return results

class DistributedDataProcessor:
    """Distributed data processing for large datasets."""

    def __init__(self,
                 backend: str = 'dask',
                 n_partitions: int = 4):
        self.backend = backend
        self.n_partitions = n_partitions

        if backend == 'dask' and not DASK_AVAILABLE:
            logger.warning("Dask not available, falling back to pandas")
            self.backend = 'pandas'

    def process_large_dataset(self,
                            file_path: str,
                            processing_function: Callable,
                            chunk_size: Optional[int] = None,
                            **kwargs) -> pd.DataFrame:
        """
        Process large dataset in distributed manner.

        Args:
            file_path: Path to dataset file
            processing_function: Function to apply to each chunk
            chunk_size: Size of each processing chunk
            **kwargs: Additional arguments for processing function

        Returns:
            Processed DataFrame
        """
        file_path = Path(file_path)

        if self.backend == 'dask' and DASK_AVAILABLE:
            return self._process_with_dask(file_path, processing_function, **kwargs)
        else:
            return self._process_with_pandas(file_path, processing_function, chunk_size, **kwargs)

    def _process_with_dask(self,
                          file_path: Path,
                          processing_function: Callable,
                          **kwargs) -> pd.DataFrame:
        """Process using Dask."""
        # Read file with Dask
        if file_path.suffix == '.csv':
            ddf = dd.read_csv(file_path, blocksize='64MB')
        elif file_path.suffix == '.parquet':
            ddf = dd.read_parquet(file_path)
        else:
            raise ValueError(f"Unsupported file format: {file_path.suffix}")

        # Apply processing function
        processed_ddf = ddf.map_partitions(processing_function, **kwargs)

        # Convert back to pandas
        return processed_ddf.compute()

    def _process_with_pandas(self,
                           file_path: Path,
                           processing_function: Callable,
                           chunk_size: Optional[int],
                           **kwargs) -> pd.DataFrame:
        """Process using pandas with chunking."""
        if chunk_size is None:
            chunk_size = 10000

        results = []

        if file_path.suffix == '.csv':
            for chunk in pd.read_csv(file_path, chunksize=chunk_size):
                processed_chunk = processing_function(chunk, **kwargs)
                results.append(processed_chunk)
        else:
            # For non-CSV files, load entire file
            if file_path.suffix == '.parquet':
                df = pd.read_parquet(file_path)
            else:
                df = pd.read_csv(file_path)  # fallback

            processed_df = processing_function(df, **kwargs)
            results.append(processed_df)

        # Combine results
        if results:
            return pd.concat(results, ignore_index=True)
        else:
            return pd.DataFrame()

class ParallelPipeline:
    """Parallel processing pipeline for data workflows."""

    def __init__(self,
                 max_concurrent: int = 4,
                 backend: str = 'asyncio'):
        self.max_concurrent = max_concurrent
        self.backend = backend

    async def run_pipeline_async(self,
                               tasks: List[Dict[str, Any]],
                               process_function: Callable) -> List[Any]:
        """
        Run pipeline tasks asynchronously.

        Args:
            tasks: List of task dictionaries
            process_function: Function to process each task

        Returns:
            List of results
        """
        semaphore = asyncio.Semaphore(self.max_concurrent)

        async def process_with_semaphore(task):
            async with semaphore:
                return await process_function(task)

        # Create tasks
        async_tasks = [process_with_semaphore(task) for task in tasks]

        # Execute concurrently
        results = await asyncio.gather(*async_tasks, return_exceptions=True)

        return results

    def run_pipeline_threaded(self,
                            tasks: List[Dict[str, Any]],
                            process_function: Callable) -> List[Any]:
        """
        Run pipeline tasks using threading.

        Args:
            tasks: List of task dictionaries
            process_function: Function to process each task

        Returns:
            List of results
        """
        results = []

        with ThreadPoolExecutor(max_workers=self.max_concurrent) as executor:
            future_to_task = {
                executor.submit(process_function, task): task
                for task in tasks
            }

            for future in as_completed(future_to_task):
                try:
                    result = future.result()
                    results.append(result)
                except Exception as e:
                    logger.error(f"Task failed: {e}")
                    results.append(None)

        return results

class ScalableDataLoader:
    """Scalable data loader for large datasets."""

    def __init__(self,
                 chunk_size: int = 10000,
                 max_memory_gb: float = 2.0):
        self.chunk_size = chunk_size
        self.max_memory_gb = max_memory_gb

    def load_large_file(self,
                       file_path: str,
                       columns: Optional[List[str]] = None,
                       filters: Optional[Dict[str, Any]] = None) -> Iterator[pd.DataFrame]:
        """
        Load large file in chunks with memory management.

        Args:
            file_path: Path to file
            columns: Columns to load
            filters: Filters to apply during loading

        Yields:
            DataFrame chunks
        """
        file_path = Path(file_path)

        if file_path.suffix == '.csv':
            for chunk in pd.read_csv(
                file_path,
                chunksize=self.chunk_size,
                usecols=columns
            ):
                if filters:
                    chunk = self._apply_filters(chunk, filters)

                if len(chunk) > 0:
                    yield chunk

        elif file_path.suffix == '.parquet':
            # For parquet, we can use pyarrow for better chunking
            try:
                import pyarrow.parquet as pq
                import pyarrow as pa

                parquet_file = pq.ParquetFile(file_path)

                for batch in parquet_file.iter_batches(batch_size=self.chunk_size):
                    chunk = batch.to_pandas()

                    if columns:
                        chunk = chunk[columns]

                    if filters:
                        chunk = self._apply_filters(chunk, filters)

                    if len(chunk) > 0:
                        yield chunk

            except ImportError:
                # Fallback to pandas
                df = pd.read_parquet(file_path, columns=columns)
                if filters:
                    df = self._apply_filters(df, filters)

                # Split into chunks
                for i in range(0, len(df), self.chunk_size):
                    yield df.iloc[i:i + self.chunk_size]

        else:
            # For other formats, load entire file and chunk
            df = pd.read_csv(file_path, usecols=columns)
            if filters:
                df = self._apply_filters(df, filters)

            for i in range(0, len(df), self.chunk_size):
                yield df.iloc[i:i + self.chunk_size]

    def _apply_filters(self, df: pd.DataFrame, filters: Dict[str, Any]) -> pd.DataFrame:
        """Apply filters to DataFrame."""
        for column, condition in filters.items():
            if column not in df.columns:
                continue

            if isinstance(condition, dict):
                if 'min' in condition:
                    df = df[df[column] >= condition['min']]
                if 'max' in condition:
                    df = df[df[column] <= condition['max']]
                if 'values' in condition:
                    df = df[df[column].isin(condition['values'])]
            else:
                # Simple equality filter
                df = df[df[column] == condition]

        return df

    def estimate_memory_usage(self, df: pd.DataFrame) -> float:
        """Estimate memory usage of DataFrame in GB."""
        return df.memory_usage(deep=True).sum() / (1024 ** 3)

# Convenience functions
def create_distributed_crawler(max_workers: int = 4,
                              backend: str = 'threading') -> DistributedCrawler:
    """Create distributed crawler instance."""
    return DistributedCrawler(max_workers=max_workers, backend=backend)

def create_distributed_processor(backend: str = 'pandas',
                                n_partitions: int = 4) -> DistributedDataProcessor:
    """Create distributed data processor instance."""
    return DistributedDataProcessor(backend=backend, n_partitions=n_partitions)

def create_parallel_pipeline(max_concurrent: int = 4) -> ParallelPipeline:
    """Create parallel pipeline instance."""
    return ParallelPipeline(max_concurrent=max_concurrent)

def create_scalable_loader(chunk_size: int = 10000) -> ScalableDataLoader:
    """Create scalable data loader instance."""
    return ScalableDataLoader(chunk_size=chunk_size)