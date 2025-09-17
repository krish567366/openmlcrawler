"""
Smart Search & Discovery Module for openmlcrawler.

Provides AI-powered dataset search with vector embeddings and semantic matching.
"""

import pandas as pd
import numpy as np
from typing import Dict, Any, List, Optional, Union, Tuple
import logging
from datetime import datetime
import json
import os
from pathlib import Path
import re
from collections import Counter
import hashlib

logger = logging.getLogger(__name__)

class SmartSearchEngine:
    """AI-powered dataset search and discovery engine."""

    def __init__(self, index_path: str = "./search_index"):
        self.index_path = Path(index_path)
        self.index_path.mkdir(exist_ok=True)
        self.dataset_index = {}
        self.embeddings_cache = {}

        # Try to load existing index
        self._load_index()

    def index_dataset(self,
                     df: pd.DataFrame,
                     dataset_id: str,
                     metadata: Optional[Dict[str, Any]] = None) -> bool:
        """
        Index a dataset for search.

        Args:
            df: DataFrame to index
            dataset_id: Unique dataset identifier
            metadata: Additional metadata

        Returns:
            Success status
        """
        try:
            # Generate dataset profile
            profile = self._generate_dataset_profile(df, metadata or {})

            # Generate embeddings for search
            embeddings = self._generate_embeddings(profile)

            # Store in index
            self.dataset_index[dataset_id] = {
                'profile': profile,
                'embeddings': embeddings,
                'indexed_at': datetime.now().isoformat(),
                'shape': df.shape,
                'columns': list(df.columns)
            }

            # Save index
            self._save_index()

            logger.info(f"Indexed dataset: {dataset_id}")
            return True

        except Exception as e:
            logger.error(f"Error indexing dataset {dataset_id}: {e}")
            return False

    def search_datasets(self,
                       query: str,
                       top_k: int = 10,
                       filters: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """
        Search for datasets using natural language query.

        Args:
            query: Natural language search query
            top_k: Number of results to return
            filters: Optional filters (e.g., {'min_rows': 1000, 'data_types': ['numeric']})

        Returns:
            Ranked list of matching datasets
        """
        if not self.dataset_index:
            return []

        try:
            # Generate query embedding
            query_embedding = self._generate_query_embedding(query)

            # Calculate similarities
            similarities = []
            for dataset_id, data in self.dataset_index.items():
                similarity_score = self._calculate_similarity(
                    query_embedding, data['embeddings']
                )

                # Apply filters
                if filters and not self._matches_filters(data['profile'], filters):
                    continue

                similarities.append({
                    'dataset_id': dataset_id,
                    'similarity_score': similarity_score,
                    'profile': data['profile'],
                    'metadata': {
                        'shape': data['shape'],
                        'columns': data['columns'],
                        'indexed_at': data['indexed_at']
                    }
                })

            # Rank by similarity and quality score
            similarities.sort(key=lambda x: self._calculate_final_score(x), reverse=True)

            return similarities[:top_k]

        except Exception as e:
            logger.error(f"Error searching datasets: {e}")
            return []

    def _generate_dataset_profile(self,
                                df: pd.DataFrame,
                                metadata: Dict[str, Any]) -> Dict[str, Any]:
        """Generate comprehensive dataset profile for indexing."""
        profile = {
            'basic_info': {
                'rows': len(df),
                'columns': len(df.columns),
                'size_mb': df.memory_usage(deep=True).sum() / 1024 / 1024
            },
            'data_types': df.dtypes.value_counts().to_dict(),
            'column_profiles': {},
            'text_content': '',
            'quality_metrics': {},
            'semantic_tags': []
        }

        # Column profiles
        for col in df.columns:
            col_profile = {
                'dtype': str(df[col].dtype),
                'n_unique': df[col].nunique(),
                'n_missing': df[col].isnull().sum(),
                'missing_pct': (df[col].isnull().sum() / len(df)) * 100
            }

            # Add type-specific info
            if df[col].dtype in ['int64', 'float64']:
                col_profile.update({
                    'min': df[col].min(),
                    'max': df[col].max(),
                    'mean': df[col].mean(),
                    'std': df[col].std()
                })
            elif df[col].dtype == 'object':
                # Sample text content for semantic analysis
                sample_text = ' '.join(df[col].dropna().astype(str).head(10))
                profile['text_content'] += f" {sample_text}"

                # Extract keywords
                words = re.findall(r'\b\w+\b', sample_text.lower())
                word_freq = Counter(words)
                col_profile['top_words'] = [word for word, _ in word_freq.most_common(5)]

            profile['column_profiles'][col] = col_profile

        # Quality metrics
        profile['quality_metrics'] = {
            'missing_rate': (df.isnull().sum().sum() / (len(df) * len(df.columns))) * 100,
            'duplicate_rate': (df.duplicated().sum() / len(df)) * 100,
            'completeness_score': (1 - profile['quality_metrics'].get('missing_rate', 0) / 100)
        }

        # Generate semantic tags
        profile['semantic_tags'] = self._generate_semantic_tags(df, profile)

        # Add metadata
        profile.update(metadata)

        return profile

    def _generate_semantic_tags(self, df: pd.DataFrame, profile: Dict[str, Any]) -> List[str]:
        """Generate semantic tags for the dataset."""
        tags = []

        # Data type tags
        if 'float64' in profile['data_types'] or 'int64' in profile['data_types']:
            tags.append('numeric')
        if 'object' in profile['data_types']:
            tags.append('text')
        if 'datetime64' in profile['data_types']:
            tags.append('temporal')

        # Domain detection based on column names and content
        column_names = ' '.join(df.columns).lower()

        if any(word in column_names for word in ['price', 'cost', 'revenue', 'sales']):
            tags.append('financial')
        if any(word in column_names for word in ['temperature', 'weather', 'climate']):
            tags.append('weather')
        if any(word in column_names for word in ['age', 'gender', 'population']):
            tags.append('demographic')
        if any(word in column_names for word in ['latitude', 'longitude', 'location']):
            tags.append('geospatial')

        # Size-based tags
        if profile['basic_info']['rows'] > 100000:
            tags.append('large_dataset')
        elif profile['basic_info']['rows'] < 1000:
            tags.append('small_dataset')
        else:
            tags.append('medium_dataset')

        # Quality tags
        if profile['quality_metrics']['completeness_score'] > 0.9:
            tags.append('high_quality')
        elif profile['quality_metrics']['completeness_score'] > 0.7:
            tags.append('medium_quality')
        else:
            tags.append('low_quality')

        return tags

    def _generate_embeddings(self, profile: Dict[str, Any]) -> np.ndarray:
        """Generate vector embeddings for the dataset profile."""
        # Simple TF-IDF style embedding (can be enhanced with transformers)
        embedding_dim = 100
        embedding = np.zeros(embedding_dim)

        # Text content embedding
        text_content = profile.get('text_content', '')
        if text_content:
            # Simple hash-based embedding
            words = re.findall(r'\b\w+\b', text_content.lower())
            for i, word in enumerate(words[:50]):  # Limit to first 50 words
                hash_val = int(hashlib.md5(word.encode()).hexdigest(), 16)
                embedding[i % embedding_dim] += hash_val % 100

        # Numeric features
        embedding[10] = profile['basic_info']['rows'] / 10000  # Normalize
        embedding[11] = profile['basic_info']['columns'] / 100
        embedding[12] = profile['quality_metrics']['completeness_score']

        # Data type features
        type_offset = 20
        for i, (dtype, count) in enumerate(profile['data_types'].items()):
            if i < 10:  # Limit to 10 types
                embedding[type_offset + i] = count / profile['basic_info']['columns']

        # Semantic tags
        tag_offset = 40
        for i, tag in enumerate(profile['semantic_tags'][:10]):
            hash_val = int(hashlib.md5(tag.encode()).hexdigest(), 16)
            embedding[tag_offset + i] = hash_val % 100

        # Normalize embedding
        norm = np.linalg.norm(embedding)
        if norm > 0:
            embedding = embedding / norm

        return embedding

    def _generate_query_embedding(self, query: str) -> np.ndarray:
        """Generate embedding for search query."""
        embedding_dim = 100
        embedding = np.zeros(embedding_dim)

        # Process query
        words = re.findall(r'\b\w+\b', query.lower())

        for i, word in enumerate(words[:20]):  # Limit to 20 words
            hash_val = int(hashlib.md5(word.encode()).hexdigest(), 16)
            embedding[i % embedding_dim] += hash_val % 100

        # Normalize
        norm = np.linalg.norm(embedding)
        if norm > 0:
            embedding = embedding / norm

        return embedding

    def _calculate_similarity(self, query_embedding: np.ndarray,
                            dataset_embedding: np.ndarray) -> float:
        """Calculate cosine similarity between query and dataset embeddings."""
        dot_product = np.dot(query_embedding, dataset_embedding)
        query_norm = np.linalg.norm(query_embedding)
        dataset_norm = np.linalg.norm(dataset_embedding)

        if query_norm == 0 or dataset_norm == 0:
            return 0.0

        return dot_product / (query_norm * dataset_norm)

    def _matches_filters(self, profile: Dict[str, Any], filters: Dict[str, Any]) -> bool:
        """Check if dataset matches search filters."""
        # Minimum rows filter
        if 'min_rows' in filters and profile['basic_info']['rows'] < filters['min_rows']:
            return False

        # Maximum rows filter
        if 'max_rows' in filters and profile['basic_info']['rows'] > filters['max_rows']:
            return False

        # Data types filter
        if 'data_types' in filters:
            available_types = set(profile['data_types'].keys())
            required_types = set(filters['data_types'])
            if not required_types.issubset(available_types):
                return False

        # Quality filter
        if 'min_quality' in filters:
            if profile['quality_metrics']['completeness_score'] < filters['min_quality']:
                return False

        # Tags filter
        if 'tags' in filters:
            profile_tags = set(profile['semantic_tags'])
            required_tags = set(filters['tags'])
            if not required_tags.issubset(profile_tags):
                return False

        return True

    def _calculate_final_score(self, result: Dict[str, Any]) -> float:
        """Calculate final ranking score combining similarity and quality."""
        similarity = result['similarity_score']
        quality = result['profile']['quality_metrics']['completeness_score']
        recency_bonus = 0

        # Recency bonus (newer datasets get slight boost)
        try:
            indexed_date = pd.to_datetime(result['metadata']['indexed_at'])
            days_old = (datetime.now() - indexed_date).days
            recency_bonus = max(0, 0.1 * (30 - days_old) / 30)  # Bonus for datasets < 30 days old
        except:
            pass

        # Weighted combination
        final_score = (
            similarity * 0.6 +      # 60% similarity
            quality * 0.3 +         # 30% quality
            recency_bonus * 0.1     # 10% recency
        )

        return final_score

    def _save_index(self):
        """Save search index to disk."""
        index_file = self.index_path / "dataset_index.json"

        # Convert numpy arrays to lists for JSON serialization
        serializable_index = {}
        for dataset_id, data in self.dataset_index.items():
            serializable_index[dataset_id] = data.copy()
            serializable_index[dataset_id]['embeddings'] = data['embeddings'].tolist()

        with open(index_file, 'w', encoding='utf-8') as f:
            json.dump(serializable_index, f, indent=2, default=str)

    def _load_index(self):
        """Load search index from disk."""
        index_file = self.index_path / "dataset_index.json"

        if index_file.exists():
            try:
                with open(index_file, 'r', encoding='utf-8') as f:
                    loaded_index = json.load(f)

                # Convert lists back to numpy arrays
                for dataset_id, data in loaded_index.items():
                    data['embeddings'] = np.array(data['embeddings'])
                    self.dataset_index[dataset_id] = data

                logger.info(f"Loaded search index with {len(self.dataset_index)} datasets")
            except Exception as e:
                logger.error(f"Error loading search index: {e}")

    def get_index_stats(self) -> Dict[str, Any]:
        """Get statistics about the search index."""
        if not self.dataset_index:
            return {'total_datasets': 0, 'total_rows': 0, 'avg_quality': 0}

        total_rows = sum(data['shape'][0] for data in self.dataset_index.values())
        qualities = [data['profile']['quality_metrics']['completeness_score']
                    for data in self.dataset_index.values()]

        return {
            'total_datasets': len(self.dataset_index),
            'total_rows': total_rows,
            'avg_quality': np.mean(qualities) if qualities else 0,
            'data_types': self._aggregate_data_types(),
            'semantic_tags': self._aggregate_tags()
        }

    def _aggregate_data_types(self) -> Dict[str, int]:
        """Aggregate data types across all indexed datasets."""
        type_counts = Counter()

        for data in self.dataset_index.values():
            for dtype, count in data['profile']['data_types'].items():
                type_counts[dtype] += count

        return dict(type_counts)

    def _aggregate_tags(self) -> Dict[str, int]:
        """Aggregate semantic tags across all indexed datasets."""
        tag_counts = Counter()

        for data in self.dataset_index.values():
            for tag in data['profile']['semantic_tags']:
                tag_counts[tag] += 1

        return dict(tag_counts)

def smart_search_datasets(query: str,
                         search_engine: Optional[SmartSearchEngine] = None,
                         **kwargs) -> List[Dict[str, Any]]:
    """
    Convenience function for smart dataset search.

    Args:
        query: Search query
        search_engine: Search engine instance (creates new if None)
        **kwargs: Additional search parameters

    Returns:
        Search results
    """
    if search_engine is None:
        search_engine = SmartSearchEngine()

    return search_engine.search_datasets(query, **kwargs)

def index_dataset_for_search(df: pd.DataFrame,
                           dataset_id: str,
                           search_engine: Optional[SmartSearchEngine] = None,
                           **kwargs) -> bool:
    """
    Convenience function for indexing a dataset.

    Args:
        df: DataFrame to index
        dataset_id: Dataset identifier
        search_engine: Search engine instance
        **kwargs: Additional metadata

    Returns:
        Success status
    """
    if search_engine is None:
        search_engine = SmartSearchEngine()

    return search_engine.index_dataset(df, dataset_id, kwargs)