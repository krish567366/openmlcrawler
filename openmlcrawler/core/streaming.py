"""
Streaming Data Processing Module for OpenML Crawler
"""

import asyncio
import json
import time
from typing import Dict, List, Any, Optional, Callable, AsyncGenerator
from datetime import datetime, timedelta
import threading
import queue
from concurrent.futures import ThreadPoolExecutor
import logging

import pandas as pd
import aiohttp
import requests
from aiohttp import web
import websockets

try:
    import socketio
    SOCKETIO_AVAILABLE = True
except ImportError:
    SOCKETIO_AVAILABLE = False
    socketio = None

from ..core.parsers import parse_data
from ..core.cleaners import DataCleaner
from ..core.quality import assess_data_quality
from ..core.schema import detect_schema


logger = logging.getLogger(__name__)


class StreamingDataProcessor:
    """Real-time streaming data processor"""

    def __init__(self, buffer_size: int = 1000, processing_interval: float = 1.0):
        self.buffer_size = buffer_size
        self.processing_interval = processing_interval
        self.data_buffer = []
        self.processed_data = []
        self.is_running = False
        self.processing_thread = None
        self.data_queue = queue.Queue()
        self.callbacks = {
            'on_data_received': [],
            'on_batch_processed': [],
            'on_error': []
        }

        # Initialize components
        self.cleaner = DataCleaner()

        # Streaming statistics
        self.stats = {
            'total_records': 0,
            'processed_records': 0,
            'errors': 0,
            'start_time': None,
            'last_processed_time': None
        }

    def add_callback(self, event: str, callback: Callable):
        """Add event callback"""
        if event in self.callbacks:
            self.callbacks[event].append(callback)

    def remove_callback(self, event: str, callback: Callable):
        """Remove event callback"""
        if event in self.callbacks:
            self.callbacks[event].remove(callback)

    async def _trigger_callbacks(self, event: str, *args, **kwargs):
        """Trigger event callbacks"""
        for callback in self.callbacks[event]:
            try:
                if asyncio.iscoroutinefunction(callback):
                    await callback(*args, **kwargs)
                else:
                    callback(*args, **kwargs)
            except Exception as e:
                logger.error(f"Error in callback {callback.__name__}: {e}")

    def start_processing(self):
        """Start the streaming processor"""
        if self.is_running:
            return

        self.is_running = True
        self.stats['start_time'] = datetime.now()
        self.processing_thread = threading.Thread(target=self._processing_loop)
        self.processing_thread.daemon = True
        self.processing_thread.start()
        logger.info("Streaming data processor started")

    def stop_processing(self):
        """Stop the streaming processor"""
        self.is_running = False
        if self.processing_thread:
            self.processing_thread.join(timeout=5)
        logger.info("Streaming data processor stopped")

    def _processing_loop(self):
        """Main processing loop"""
        while self.is_running:
            try:
                # Process batch if buffer is full or interval elapsed
                if (len(self.data_buffer) >= self.buffer_size or
                    (self.data_buffer and time.time() - self._last_process_time > self.processing_interval)):

                    batch = self.data_buffer.copy()
                    self.data_buffer.clear()

                    # Process batch in thread pool
                    with ThreadPoolExecutor(max_workers=2) as executor:
                        future = executor.submit(self._process_batch, batch)
                        processed_batch = future.result()

                    if processed_batch:
                        self.processed_data.extend(processed_batch)
                        self.stats['processed_records'] += len(processed_batch)
                        self.stats['last_processed_time'] = datetime.now()

                        # Trigger callbacks
                        asyncio.run(self._trigger_callbacks('on_batch_processed', processed_batch))

                time.sleep(0.1)  # Small sleep to prevent busy waiting

            except Exception as e:
                logger.error(f"Error in processing loop: {e}")
                self.stats['errors'] += 1
                asyncio.run(self._trigger_callbacks('on_error', e))

    @property
    def _last_process_time(self):
        """Get last processing time"""
        return time.time()  # Simplified for this implementation

    def _process_batch(self, batch: List[Dict]) -> List[Dict]:
        """Process a batch of data"""
        try:
            if not batch:
                return []

            # Convert to DataFrame for processing
            df = pd.DataFrame(batch)

            # Clean data
            df = self.cleaner.clean_dataframe(df)

            # Detect schema
            schema = detect_schema(df)

            # Assess quality
            quality_report = assess_data_quality(df)

            # Add metadata
            processed_batch = []
            for _, row in df.iterrows():
                record = {
                    'data': row.to_dict(),
                    'schema': schema,
                    'quality_score': quality_report['completeness_score'],
                    'processed_at': datetime.now().isoformat(),
                    'batch_size': len(batch)
                }
                processed_batch.append(record)

            return processed_batch

        except Exception as e:
            logger.error(f"Error processing batch: {e}")
            return []

    def add_data(self, data: Dict):
        """Add data to processing buffer"""
        if not isinstance(data, dict):
            logger.warning(f"Invalid data type: {type(data)}")
            return

        self.data_buffer.append(data)
        self.stats['total_records'] += 1

        # Trigger data received callback
        asyncio.run(self._trigger_callbacks('on_data_received', data))

    def get_stats(self) -> Dict:
        """Get processing statistics"""
        stats = self.stats.copy()
        if stats['start_time']:
            stats['runtime_seconds'] = (datetime.now() - stats['start_time']).total_seconds()
            stats['processing_rate'] = stats['processed_records'] / max(stats['runtime_seconds'], 1)
        return stats

    def get_processed_data(self, limit: Optional[int] = None) -> List[Dict]:
        """Get processed data"""
        if limit:
            return self.processed_data[-limit:]
        return self.processed_data.copy()


class StreamingDataSource:
    """Base class for streaming data sources"""

    def __init__(self, processor: StreamingDataProcessor):
        self.processor = processor
        self.is_active = False

    async def start_streaming(self):
        """Start streaming data"""
        self.is_active = True
        logger.info(f"Started streaming from {self.__class__.__name__}")

    async def stop_streaming(self):
        """Stop streaming data"""
        self.is_active = False
        logger.info(f"Stopped streaming from {self.__class__.__name__}")

    async def _stream_data(self, data_generator: AsyncGenerator[Dict, None]):
        """Stream data to processor"""
        async for data in data_generator:
            if not self.is_active:
                break
            self.processor.add_data(data)
            await asyncio.sleep(0.01)  # Small delay to prevent overwhelming


class HTTPStreamingSource(StreamingDataSource):
    """HTTP-based streaming data source"""

    def __init__(self, processor: StreamingDataProcessor, url: str, interval: int = 60):
        super().__init__(processor)
        self.url = url
        self.interval = interval

    async def start_streaming(self):
        await super().start_streaming()

        async def data_generator():
            while self.is_active:
                try:
                    async with aiohttp.ClientSession() as session:
                        async with session.get(self.url) as response:
                            if response.status == 200:
                                data = await response.json()
                                if isinstance(data, list):
                                    for item in data:
                                        yield item
                                else:
                                    yield data
                except Exception as e:
                    logger.error(f"Error fetching data from {self.url}: {e}")

                await asyncio.sleep(self.interval)

        await self._stream_data(data_generator())


class WebSocketStreamingSource(StreamingDataSource):
    """WebSocket-based streaming data source"""

    def __init__(self, processor: StreamingDataProcessor, ws_url: str):
        super().__init__(processor)
        self.ws_url = ws_url

    async def start_streaming(self):
        await super().start_streaming()

        async def data_generator():
            try:
                async with websockets.connect(self.ws_url) as websocket:
                    while self.is_active:
                        try:
                            message = await websocket.recv()
                            data = json.loads(message)
                            yield data
                        except websockets.exceptions.ConnectionClosed:
                            logger.warning("WebSocket connection closed")
                            break
            except Exception as e:
                logger.error(f"WebSocket error: {e}")

        await self._stream_data(data_generator())


class FileStreamingSource(StreamingDataSource):
    """File-based streaming data source (for testing)"""

    def __init__(self, processor: StreamingDataProcessor, file_path: str, chunk_size: int = 10):
        super().__init__(processor)
        self.file_path = file_path
        self.chunk_size = chunk_size

    async def start_streaming(self):
        await super().start_streaming()

        async def data_generator():
            try:
                # Read file in chunks
                with open(self.file_path, 'r') as f:
                    chunk = []
                    for line in f:
                        try:
                            data = json.loads(line.strip())
                            chunk.append(data)

                            if len(chunk) >= self.chunk_size:
                                for item in chunk:
                                    yield item
                                chunk = []
                        except json.JSONDecodeError:
                            continue

                    # Yield remaining items
                    for item in chunk:
                        yield item

            except Exception as e:
                logger.error(f"Error reading file {self.file_path}: {e}")

        await self._stream_data(data_generator())


class StreamingPipeline:
    """Streaming data processing pipeline"""

    def __init__(self):
        self.processor = StreamingDataProcessor()
        self.sources = []
        self.transformers = []
        self.is_running = False

    def add_source(self, source: StreamingDataSource):
        """Add data source"""
        self.sources.append(source)

    def add_transformer(self, transformer: Callable):
        """Add data transformer"""
        self.transformers.append(transformer)

    async def start_pipeline(self):
        """Start the streaming pipeline"""
        if self.is_running:
            return

        self.is_running = True
        self.processor.start_processing()

        # Start all sources
        tasks = []
        for source in self.sources:
            task = asyncio.create_task(source.start_streaming())
            tasks.append(task)

        # Add transformers to processor
        for transformer in self.transformers:
            self.processor.add_callback('on_data_received', transformer)

        logger.info("Streaming pipeline started")

        try:
            await asyncio.gather(*tasks)
        except Exception as e:
            logger.error(f"Pipeline error: {e}")
        finally:
            await self.stop_pipeline()

    async def stop_pipeline(self):
        """Stop the streaming pipeline"""
        self.is_running = False

        # Stop all sources
        for source in self.sources:
            await source.stop_streaming()

        self.processor.stop_processing()
        logger.info("Streaming pipeline stopped")

    def get_pipeline_stats(self) -> Dict:
        """Get pipeline statistics"""
        return {
            'processor_stats': self.processor.get_stats(),
            'active_sources': len([s for s in self.sources if s.is_active]),
            'total_sources': len(self.sources),
            'transformers_count': len(self.transformers)
        }


class StreamingWebServer:
    """Web server for streaming data monitoring"""

    def __init__(self, pipeline: StreamingPipeline, host: str = "127.0.0.1", port: int = 8080):
        self.pipeline = pipeline
        self.host = host
        self.port = port
        self.app = web.Application()

        if SOCKETIO_AVAILABLE:
            self.sio = socketio.AsyncServer(async_mode='aiohttp')
            self.sio.attach(self.app)
        else:
            self.sio = None
            logger.warning("SocketIO not available. Real-time features will be limited.")

        self.setup_routes()

    def setup_routes(self):
        """Setup web routes"""

        @self.app.router.add_get('/')
        async def index(request):
            """Serve main dashboard"""
            html = f"""
            <!DOCTYPE html>
            <html>
            <head>
                <title>OpenML Streaming Monitor</title>
                <script src="https://cdnjs.cloudflare.com/ajax/libs/socket.io/4.0.0/socket.io.js"></script>
                <style>
                    body {{ font-family: Arial, sans-serif; margin: 20px; }}
                    .stats {{ display: flex; gap: 20px; margin: 20px 0; }}
                    .stat-card {{ border: 1px solid #ddd; padding: 15px; border-radius: 5px; }}
                    .data-flow {{ margin: 20px 0; }}
                </style>
            </head>
            <body>
                <h1>OpenML Streaming Data Monitor</h1>

                <div class="stats" id="stats">
                    <div class="stat-card">
                        <h3>Total Records</h3>
                        <div id="total-records">0</div>
                    </div>
                    <div class="stat-card">
                        <h3>Processed Records</h3>
                        <div id="processed-records">0</div>
                    </div>
                    <div class="stat-card">
                        <h3>Processing Rate</h3>
                        <div id="processing-rate">0/sec</div>
                    </div>
                    <div class="stat-card">
                        <h3>Errors</h3>
                        <div id="errors">0</div>
                    </div>
                </div>

                <div class="data-flow">
                    <h3>Recent Data Flow</h3>
                    <div id="data-flow" style="height: 300px; overflow-y: auto; border: 1px solid #ddd; padding: 10px;">
                        Waiting for data...
                    </div>
                </div>

                <script>
                    const socket = io();

                    socket.on('stats_update', function(data) {{
                        document.getElementById('total-records').textContent = data.total_records;
                        document.getElementById('processed-records').textContent = data.processed_records;
                        document.getElementById('processing-rate').textContent = data.processing_rate.toFixed(2) + '/sec';
                        document.getElementById('errors').textContent = data.errors;
                    }});

                    socket.on('data_received', function(data) {{
                        const flowDiv = document.getElementById('data-flow');
                        const timestamp = new Date().toLocaleTimeString();
                        flowDiv.innerHTML = `<div>[${{timestamp}}] New data received</div>` + flowDiv.innerHTML;
                        if (flowDiv.children.length > 20) {{
                            flowDiv.removeChild(flowDiv.lastChild);
                        }}
                    }});
                </script>
            </body>
            </html>
            """
            return web.Response(text=html, content_type='text/html')

        @self.app.router.add_get('/api/stats')
        async def get_stats(request):
            """Get pipeline statistics"""
            stats = self.pipeline.get_pipeline_stats()
            return web.json_response(stats)

    async def start_monitoring(self):
        """Start the monitoring server"""
        # Setup periodic stats updates
        async def send_stats():
            while True:
                stats = self.pipeline.processor.get_stats()
                await self.sio.emit('stats_update', stats)
                await asyncio.sleep(1)

        # Setup data received notifications
        def on_data_received(data):
            asyncio.create_task(self.sio.emit('data_received', {'preview': str(data)[:100]}))

        self.pipeline.processor.add_callback('on_data_received', on_data_received)

        # Start stats broadcasting
        asyncio.create_task(send_stats())

        # Start web server
        runner = web.AppRunner(self.app)
        await runner.setup()
        site = web.TCPSite(runner, self.host, self.port)
        await site.start()

        logger.info(f"Streaming monitor started at http://{self.host}:{self.port}")


# Utility functions
def create_http_streaming_source(url: str, interval: int = 60) -> HTTPStreamingSource:
    """Create HTTP streaming source"""
    processor = StreamingDataProcessor()
    return HTTPStreamingSource(processor, url, interval)


def create_websocket_streaming_source(ws_url: str) -> WebSocketStreamingSource:
    """Create WebSocket streaming source"""
    processor = StreamingDataProcessor()
    return WebSocketStreamingSource(processor, ws_url)


def create_file_streaming_source(file_path: str, chunk_size: int = 10) -> FileStreamingSource:
    """Create file streaming source"""
    processor = StreamingDataProcessor()
    return FileStreamingSource(processor, file_path, chunk_size)


def create_streaming_pipeline() -> StreamingPipeline:
    """Create streaming pipeline"""
    return StreamingPipeline()


async def run_streaming_example():
    """Example of running streaming pipeline"""
    # Create pipeline
    pipeline = create_streaming_pipeline()

    # Add file source for testing
    file_source = create_file_streaming_source("sample_data.jsonl")
    pipeline.add_source(file_source)

    # Add transformer
    def data_transformer(data):
        # Add processing timestamp
        data['processed_at'] = datetime.now().isoformat()
        return data

    pipeline.add_transformer(data_transformer)

    # Start monitoring server
    monitor = StreamingWebServer(pipeline)
    monitor_task = asyncio.create_task(monitor.start_monitoring())

    # Start pipeline
    pipeline_task = asyncio.create_task(pipeline.start_pipeline())

    # Run for a while
    await asyncio.sleep(30)

    # Stop everything
    await pipeline.stop_pipeline()
    monitor_task.cancel()


if __name__ == "__main__":
    asyncio.run(run_streaming_example())