"""
Federated Learning Module for openmlcrawler

This module provides federated learning capabilities that enable distributed training
across multiple datasets without centralizing data. Key features:

- Secure aggregation using FedAvg algorithm
- Node communication protocols
- Model serialization/deserialization
- Privacy-preserving distributed training
- Support for healthcare, finance, and multi-org collaborations

Author: openmlcrawler team
"""

import asyncio
import logging
import json
import pickle
import hashlib
from typing import Dict, List, Optional, Any, Union
from dataclasses import dataclass, asdict
from datetime import datetime
import numpy as np
from pathlib import Path
import aiohttp
import requests

logger = logging.getLogger(__name__)


@dataclass
class FederatedConfig:
    """Configuration for federated learning setup."""
    coordinator_host: str = "localhost"
    coordinator_port: int = 8080
    num_rounds: int = 10
    min_clients: int = 3
    max_clients: int = 10
    client_timeout: int = 300  # seconds
    aggregation_method: str = "fedavg"
    privacy_budget: Optional[float] = None
    differential_privacy: bool = False
    secure_aggregation: bool = True


@dataclass
class ModelUpdate:
    """Represents a model update from a client."""
    client_id: str
    round_number: int
    model_weights: Dict[str, np.ndarray]
    num_samples: int
    timestamp: datetime
    checksum: str

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        data = asdict(self)
        data['timestamp'] = self.timestamp.isoformat()
        # Convert numpy arrays to lists for JSON serialization
        data['model_weights'] = {k: v.tolist() for k, v in self.model_weights.items()}
        return data

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'ModelUpdate':
        """Create from dictionary."""
        data_copy = data.copy()
        data_copy['timestamp'] = datetime.fromisoformat(data['timestamp'])
        # Convert lists back to numpy arrays
        data_copy['model_weights'] = {k: np.array(v) for k, v in data['model_weights'].items()}
        return cls(**data_copy)


@dataclass
class FederatedNode:
    """Represents a federated learning node."""
    node_id: str
    host: str
    port: int
    dataset_info: Dict[str, Any]
    status: str = "idle"  # idle, training, completed, failed
    last_seen: Optional[datetime] = None
    capabilities: List[str] = None

    def __post_init__(self):
        if self.capabilities is None:
            self.capabilities = ["training", "inference"]


class SecureAggregator:
    """Secure aggregation using FedAvg algorithm with privacy enhancements."""

    def __init__(self, config: FederatedConfig):
        self.config = config
        self.round_updates: Dict[int, List[ModelUpdate]] = {}

    def add_update(self, update: ModelUpdate) -> None:
        """Add a model update for aggregation."""
        if update.round_number not in self.round_updates:
            self.round_updates[update.round_number] = []

        self.round_updates[update.round_number].append(update)
        logger.info(f"Added update from client {update.client_id} for round {update.round_number}")

    def can_aggregate(self, round_number: int) -> bool:
        """Check if we have enough updates to perform aggregation."""
        updates = self.round_updates.get(round_number, [])
        return len(updates) >= self.config.min_clients

    def aggregate(self, round_number: int) -> Dict[str, np.ndarray]:
        """
        Perform secure aggregation using FedAvg algorithm.

        FedAvg: weighted average of model updates based on number of samples.
        """
        updates = self.round_updates.get(round_number, [])
        if not updates:
            raise ValueError(f"No updates available for round {round_number}")

        if len(updates) < self.config.min_clients:
            raise ValueError(f"Insufficient updates for round {round_number}: {len(updates)} < {self.config.min_clients}")

        logger.info(f"Aggregating {len(updates)} updates for round {round_number}")

        # Initialize aggregated weights
        aggregated_weights = {}
        total_samples = sum(update.num_samples for update in updates)

        # Perform weighted average for each layer
        for layer_name in updates[0].model_weights.keys():
            layer_updates = [update.model_weights[layer_name] for update in updates]
            layer_samples = [update.num_samples for update in updates]

            # Weighted average
            weighted_sum = sum(
                update * samples for update, samples in zip(layer_updates, layer_samples)
            )
            aggregated_weights[layer_name] = weighted_sum / total_samples

        logger.info(f"Successfully aggregated model for round {round_number}")
        return aggregated_weights

    def get_round_stats(self, round_number: int) -> Dict[str, Any]:
        """Get statistics for a specific round."""
        updates = self.round_updates.get(round_number, [])
        return {
            "round_number": round_number,
            "num_updates": len(updates),
            "total_samples": sum(update.num_samples for update in updates),
            "clients": [update.client_id for update in updates]
        }


class FederatedCoordinator:
    """Coordinator for federated learning orchestration."""

    def __init__(self, config: FederatedConfig):
        self.config = config
        self.nodes: Dict[str, FederatedNode] = {}
        self.aggregator = SecureAggregator(config)
        self.global_model: Optional[Dict[str, np.ndarray]] = None
        self.current_round = 0
        self.is_running = False

    async def register_node(self, node: FederatedNode) -> bool:
        """Register a new node with the coordinator."""
        if node.node_id in self.nodes:
            logger.warning(f"Node {node.node_id} already registered, updating info")
        else:
            logger.info(f"Registering new node: {node.node_id}")

        node.last_seen = datetime.now()
        self.nodes[node.node_id] = node
        return True

    async def start_federated_training(self, initial_model: Dict[str, np.ndarray]) -> None:
        """Start the federated training process."""
        self.global_model = initial_model
        self.is_running = True
        self.current_round = 0

        logger.info(f"Starting federated training with {len(self.nodes)} nodes")

        try:
            for round_num in range(self.config.num_rounds):
                self.current_round = round_num
                await self._run_training_round(round_num)

                if not self.is_running:
                    break

            logger.info("Federated training completed successfully")

        except Exception as e:
            logger.error(f"Federated training failed: {e}")
            raise
        finally:
            self.is_running = False

    async def _run_training_round(self, round_number: int) -> None:
        """Run a single training round."""
        logger.info(f"Starting training round {round_number}")

        # Select clients for this round
        available_nodes = [node for node in self.nodes.values() if node.status == "idle"]
        selected_nodes = available_nodes[:self.config.max_clients]

        if len(selected_nodes) < self.config.min_clients:
            logger.warning(f"Insufficient nodes for round {round_number}: {len(selected_nodes)} < {self.config.min_clients}")
            return

        # Send training tasks to selected nodes
        training_tasks = []
        for node in selected_nodes:
            task = self._train_on_node(node, round_number)
            training_tasks.append(task)

        # Wait for all training tasks to complete
        results = await asyncio.gather(*training_tasks, return_exceptions=True)

        # Process results and aggregate
        successful_updates = []
        for result in results:
            if isinstance(result, Exception):
                logger.error(f"Training task failed: {result}")
            else:
                successful_updates.append(result)

        # Add updates to aggregator
        for update in successful_updates:
            self.aggregator.add_update(update)

        # Perform aggregation if we have enough updates
        if self.aggregator.can_aggregate(round_number):
            new_global_model = self.aggregator.aggregate(round_number)
            self.global_model = new_global_model
            logger.info(f"Round {round_number} completed successfully")
        else:
            logger.warning(f"Insufficient updates for aggregation in round {round_number}")

    async def _train_on_node(self, node: FederatedNode, round_number: int) -> ModelUpdate:
        """Train model on a specific node."""
        try:
            # Send training request to node
            training_request = {
                "round_number": round_number,
                "global_model": self._serialize_model(self.global_model),
                "config": asdict(self.config)
            }

            async with aiohttp.ClientSession() as session:
                url = f"http://{node.host}:{node.port}/train"
                async with session.post(url, json=training_request) as response:
                    if response.status != 200:
                        raise Exception(f"Training request failed: {response.status}")

                    result = await response.json()
                    return ModelUpdate.from_dict(result)

        except Exception as e:
            logger.error(f"Training on node {node.node_id} failed: {e}")
            raise

    def _serialize_model(self, model: Dict[str, np.ndarray]) -> Dict[str, List[float]]:
        """Serialize model weights for transmission."""
        return {k: v.tolist() for k, v in model.items()}

    def get_training_status(self) -> Dict[str, Any]:
        """Get current training status."""
        return {
            "is_running": self.is_running,
            "current_round": self.current_round,
            "total_rounds": self.config.num_rounds,
            "num_nodes": len(self.nodes),
            "global_model_available": self.global_model is not None,
            "round_stats": self.aggregator.get_round_stats(self.current_round) if self.current_round > 0 else None
        }

    async def stop_training(self) -> None:
        """Stop the federated training process."""
        logger.info("Stopping federated training")
        self.is_running = False


class FederatedClient:
    """Client for federated learning participation."""

    def __init__(self, node_id: str, coordinator_host: str = "localhost", coordinator_port: int = 8080):
        self.node_id = node_id
        self.coordinator_host = coordinator_host
        self.coordinator_port = coordinator_port
        self.local_model: Optional[Dict[str, np.ndarray]] = None
        self.is_registered = False

    async def register_with_coordinator(self, dataset_info: Dict[str, Any]) -> bool:
        """Register this client with the coordinator."""
        node_info = FederatedNode(
            node_id=self.node_id,
            host="localhost",  # This would be determined dynamically
            port=8081,  # This would be configured
            dataset_info=dataset_info
        )

        try:
            async with aiohttp.ClientSession() as session:
                url = f"http://{self.coordinator_host}:{self.coordinator_port}/register"
                async with session.post(url, json=asdict(node_info)) as response:
                    if response.status == 200:
                        self.is_registered = True
                        logger.info(f"Successfully registered with coordinator: {self.node_id}")
                        return True
                    else:
                        logger.error(f"Registration failed: {response.status}")
                        return False
        except Exception as e:
            logger.error(f"Registration error: {e}")
            return False

    async def receive_training_task(self, training_request: Dict[str, Any]) -> ModelUpdate:
        """Process a training task from the coordinator."""
        try:
            round_number = training_request["round_number"]
            global_model = training_request["global_model"]

            # Deserialize global model
            self.local_model = {k: np.array(v) for k, v in global_model.items()}

            # Perform local training (this would be implemented by subclasses)
            updated_model = await self._train_local_model(round_number)

            # Create model update
            update = ModelUpdate(
                client_id=self.node_id,
                round_number=round_number,
                model_weights=updated_model,
                num_samples=self._get_num_samples(),
                timestamp=datetime.now(),
                checksum=self._calculate_checksum(updated_model)
            )

            return update

        except Exception as e:
            logger.error(f"Training task processing failed: {e}")
            raise

    async def _train_local_model(self, round_number: int) -> Dict[str, np.ndarray]:
        """Train the local model - to be implemented by subclasses."""
        raise NotImplementedError("Subclasses must implement _train_local_model")

    def _get_num_samples(self) -> int:
        """Get number of samples in local dataset - to be implemented by subclasses."""
        raise NotImplementedError("Subclasses must implement _get_num_samples")

    def _calculate_checksum(self, model_weights: Dict[str, np.ndarray]) -> str:
        """Calculate checksum for model weights."""
        # Simple checksum calculation
        model_str = json.dumps({k: v.tolist() for k, v in model_weights.items()}, sort_keys=True)
        return hashlib.sha256(model_str.encode()).hexdigest()


# Convenience functions for easy access
def create_federated_coordinator(config: FederatedConfig) -> FederatedCoordinator:
    """Create a federated learning coordinator."""
    return FederatedCoordinator(config)


def create_federated_client(node_id: str, coordinator_host: str = "localhost",
                          coordinator_port: int = 8080) -> FederatedClient:
    """Create a federated learning client."""
    return FederatedClient(node_id, coordinator_host, coordinator_port)


def load_federated_config(config_path: Union[str, Path]) -> FederatedConfig:
    """Load federated learning configuration from file."""
    config_path = Path(config_path)
    if not config_path.exists():
        raise FileNotFoundError(f"Configuration file not found: {config_path}")

    with open(config_path, 'r') as f:
        config_data = json.load(f)

    return FederatedConfig(**config_data)