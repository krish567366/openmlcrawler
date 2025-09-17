"""
Data export utilities for different formats.
"""

import pandas as pd
import json
import os
from typing import Dict, Any, Optional, Union
import logging
import pyarrow as pa
import pyarrow.parquet as pq

logger = logging.getLogger(__name__)

def export_dataset(df: pd.DataFrame,
                  filepath: str,
                  format_type: str = 'auto',
                  **kwargs) -> str:
    """
    Export DataFrame to various formats.

    Args:
        df: DataFrame to export
        filepath: Output file path
        format_type: Export format ('csv', 'json', 'parquet', 'auto')
        **kwargs: Format-specific parameters

    Returns:
        Actual filepath used
    """
    # Auto-detect format from extension
    if format_type == 'auto':
        _, ext = os.path.splitext(filepath)
        ext = ext.lower()
        if ext == '.csv':
            format_type = 'csv'
        elif ext in ['.json', '.geojson']:
            format_type = 'json'
        elif ext == '.parquet':
            format_type = 'parquet'
        else:
            format_type = 'csv'  # Default

    # Create directory if it doesn't exist
    os.makedirs(os.path.dirname(filepath), exist_ok=True)

    exporters = {
        'csv': export_csv,
        'json': export_json,
        'parquet': export_parquet
    }

    if format_type not in exporters:
        raise ValueError(f"Unsupported export format: {format_type}")

    return exporters[format_type](df, filepath, **kwargs)

def export_csv(df: pd.DataFrame, filepath: str, **kwargs) -> str:
    """
    Export to CSV format.

    Args:
        df: DataFrame to export
        filepath: Output file path
        **kwargs: pandas.to_csv parameters

    Returns:
        Filepath
    """
    # Default CSV parameters
    csv_kwargs = {
        'index': False,
        'encoding': 'utf-8'
    }
    csv_kwargs.update(kwargs)

    df.to_csv(filepath, **csv_kwargs)
    logger.info(f"Exported {len(df)} rows to CSV: {filepath}")
    return filepath

def export_json(df: pd.DataFrame, filepath: str, **kwargs) -> str:
    """
    Export to JSON format.

    Args:
        df: DataFrame to export
        filepath: Output file path
        **kwargs: Export parameters

    Returns:
        Filepath
    """
    orient = kwargs.get('orient', 'records')
    indent = kwargs.get('indent', 2)

    # Convert DataFrame to JSON
    json_data = df.to_json(orient=orient, indent=indent, date_format='iso')

    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(json_data)

    logger.info(f"Exported {len(df)} rows to JSON: {filepath}")
    return filepath

def export_parquet(df: pd.DataFrame, filepath: str, **kwargs) -> str:
    """
    Export to Parquet format.

    Args:
        df: DataFrame to export
        filepath: Output file path
        **kwargs: PyArrow parameters

    Returns:
        Filepath
    """
    try:
        # Convert DataFrame to PyArrow Table
        table = pa.Table.from_pandas(df)

        # Write to Parquet
        pq.write_table(table, filepath, **kwargs)

        logger.info(f"Exported {len(df)} rows to Parquet: {filepath}")
        return filepath
    except ImportError:
        raise ImportError("PyArrow is required for Parquet export. Install with: pip install pyarrow")
    except Exception as e:
        logger.error(f"Error exporting to Parquet: {e}")
        raise

def export_multiple_formats(df: pd.DataFrame,
                           base_filepath: str,
                           formats: list = ['csv', 'json', 'parquet']) -> Dict[str, str]:
    """
    Export DataFrame to multiple formats.

    Args:
        df: DataFrame to export
        base_filepath: Base filepath (without extension)
        formats: List of formats to export

    Returns:
        Dictionary mapping format to filepath
    """
    exported_files = {}

    for fmt in formats:
        filepath = f"{base_filepath}.{fmt}"
        try:
            exported_files[fmt] = export_dataset(df, filepath, fmt)
        except Exception as e:
            logger.warning(f"Failed to export to {fmt}: {e}")

    return exported_files

class DatasetExporter:
    """Advanced dataset exporter with metadata."""

    def __init__(self, df: pd.DataFrame, metadata: Optional[Dict[str, Any]] = None):
        self.df = df
        self.metadata = metadata or {}

    def export_with_metadata(self,
                           filepath: str,
                           format_type: str = 'auto',
                           include_metadata: bool = True) -> Dict[str, Any]:
        """
        Export dataset with metadata.

        Args:
            filepath: Output file path
            format_type: Export format
            include_metadata: Whether to include metadata

        Returns:
            Export information
        """
        # Export the data
        exported_path = export_dataset(self.df, filepath, format_type)

        result = {
            'filepath': exported_path,
            'format': format_type,
            'shape': self.df.shape,
            'columns': list(self.df.columns),
            'dtypes': self.df.dtypes.to_dict()
        }

        if include_metadata:
            result['metadata'] = self.metadata

        # Save metadata separately if requested
        if include_metadata and format_type != 'json':
            metadata_path = f"{os.path.splitext(filepath)[0]}_metadata.json"
            with open(metadata_path, 'w', encoding='utf-8') as f:
                json.dump(result, f, indent=2, default=str)
            result['metadata_filepath'] = metadata_path

        return result

    def export_train_test_split(self,
                              X_train: pd.DataFrame,
                              X_test: pd.DataFrame,
                              y_train: pd.Series,
                              y_test: pd.Series,
                              base_path: str,
                              format_type: str = 'csv') -> Dict[str, str]:
        """
        Export train/test split.

        Args:
            X_train: Training features
            X_test: Test features
            y_train: Training target
            y_test: Test target
            base_path: Base path for files
            format_type: Export format

        Returns:
            Dictionary of exported file paths
        """
        files = {}

        # Export features
        files['X_train'] = export_dataset(X_train, f"{base_path}_X_train.{format_type}", format_type)
        files['X_test'] = export_dataset(X_test, f"{base_path}_X_test.{format_type}", format_type)

        # Export targets
        files['y_train'] = export_dataset(y_train.to_frame(), f"{base_path}_y_train.{format_type}", format_type)
        files['y_test'] = export_dataset(y_test.to_frame(), f"{base_path}_y_test.{format_type}", format_type)

        logger.info(f"Exported train/test split to {len(files)} files")
        return files

def export_to_huggingface_dataset(df: pd.DataFrame,
                                  dataset_name: str,
                                  description: str = "",
                                  **kwargs) -> str:
    """
    Export DataFrame to HuggingFace Datasets format.

    Args:
        df: DataFrame to export
        dataset_name: Name for the dataset
        description: Dataset description
        **kwargs: Additional parameters

    Returns:
        Path to saved dataset
    """
    try:
        from datasets import Dataset
        import os

        # Convert DataFrame to HuggingFace Dataset
        dataset = Dataset.from_pandas(df)

        # Create metadata
        metadata = {
            'description': description or f"Dataset exported from openmlcrawler: {dataset_name}",
            'version': '1.0.0',
            'date': pd.Timestamp.now().isoformat()
        }

        # Save dataset
        save_path = f"./datasets/{dataset_name}"
        os.makedirs(save_path, exist_ok=True)

        dataset.save_to_disk(save_path)

        # Save metadata
        with open(f"{save_path}/metadata.json", 'w') as f:
            json.dump(metadata, f, indent=2)

        logger.info(f"Exported dataset to HuggingFace format: {save_path}")
        return save_path

    except ImportError:
        raise ImportError("HuggingFace datasets not installed. Install with: pip install datasets")
    except Exception as e:
        logger.error(f"Error exporting to HuggingFace format: {e}")
        raise

def load_from_huggingface_dataset(dataset_path: str) -> pd.DataFrame:
    """
    Load dataset from HuggingFace Datasets format.

    Args:
        dataset_path: Path to the saved dataset

    Returns:
        Loaded DataFrame
    """
    try:
        from datasets import load_from_disk

        dataset = load_from_disk(dataset_path)
        df = dataset.to_pandas()

        logger.info(f"Loaded dataset from {dataset_path}: {len(df)} records")
        return df

    except ImportError:
        raise ImportError("HuggingFace datasets not installed. Install with: pip install datasets")
    except Exception as e:
        logger.error(f"Error loading from HuggingFace format: {e}")
        raise