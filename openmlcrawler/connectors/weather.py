"""
Weather data connector using Open-Meteo API.
"""

import requests
import pandas as pd
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List
import logging

logger = logging.getLogger(__name__)

class OpenMeteoConnector:
    """Connector for Open-Meteo weather API."""

    BASE_URL = "https://api.open-meteo.com/v1/forecast"

    def __init__(self):
        self.session = requests.Session()

    def get_weather_forecast(self,
                           latitude: float,
                           longitude: float,
                           days: int = 7,
                           hourly_vars: Optional[List[str]] = None,
                           daily_vars: Optional[List[str]] = None) -> pd.DataFrame:
        """
        Get weather forecast data.

        Args:
            latitude: Latitude coordinate
            longitude: Longitude coordinate
            days: Number of days to forecast
            hourly_vars: Hourly weather variables
            daily_vars: Daily weather variables

        Returns:
            DataFrame with weather data
        """
        if hourly_vars is None:
            hourly_vars = [
                "temperature_2m", "relative_humidity_2m", "precipitation",
                "wind_speed_10m", "wind_direction_10m"
            ]

        if daily_vars is None:
            daily_vars = [
                "temperature_2m_max", "temperature_2m_min", "precipitation_sum",
                "wind_speed_10m_max", "wind_direction_10m_dominant"
            ]

        params = {
            "latitude": latitude,
            "longitude": longitude,
            "hourly": ",".join(hourly_vars),
            "daily": ",".join(daily_vars),
            "forecast_days": days,
            "timezone": "auto"
        }

        try:
            response = self.session.get(self.BASE_URL, params=params)
            response.raise_for_status()
            data = response.json()

            # Process hourly data
            hourly_df = self._process_hourly_data(data)

            # Process daily data
            daily_df = self._process_daily_data(data)

            # Combine data
            combined_df = self._combine_weather_data(hourly_df, daily_df)

            logger.info(f"Retrieved {len(combined_df)} weather records")
            return combined_df

        except Exception as e:
            logger.error(f"Error fetching weather data: {e}")
            raise

    def _process_hourly_data(self, data: Dict[str, Any]) -> pd.DataFrame:
        """Process hourly weather data."""
        if 'hourly' not in data:
            return pd.DataFrame()

        hourly = data['hourly']
        df = pd.DataFrame(hourly)

        # Convert time to datetime
        df['time'] = pd.to_datetime(df['time'])

        # Rename columns for clarity
        rename_map = {
            'temperature_2m': 'temp_c',
            'relative_humidity_2m': 'humidity_percent',
            'precipitation': 'precipitation_mm',
            'wind_speed_10m': 'wind_speed_kmh',
            'wind_direction_10m': 'wind_direction_deg'
        }

        df = df.rename(columns=rename_map)

        # Add date column
        df['date'] = df['time'].dt.date

        return df

    def _process_daily_data(self, data: Dict[str, Any]) -> pd.DataFrame:
        """Process daily weather data."""
        if 'daily' not in data:
            return pd.DataFrame()

        daily = data['daily']
        df = pd.DataFrame(daily)

        # Convert time to datetime
        df['time'] = pd.to_datetime(df['time'])
        df['date'] = df['time'].dt.date

        # Rename columns
        rename_map = {
            'temperature_2m_max': 'temp_max_c',
            'temperature_2m_min': 'temp_min_c',
            'precipitation_sum': 'precipitation_total_mm',
            'wind_speed_10m_max': 'wind_speed_max_kmh',
            'wind_direction_10m_dominant': 'wind_direction_dominant_deg'
        }

        df = df.rename(columns=rename_map)

        return df

    def _combine_weather_data(self, hourly_df: pd.DataFrame, daily_df: pd.DataFrame) -> pd.DataFrame:
        """Combine hourly and daily weather data."""
        if hourly_df.empty:
            return daily_df
        elif daily_df.empty:
            return hourly_df

        # Merge on date
        combined = pd.merge(hourly_df, daily_df, on='date', how='left')

        # Fill missing daily values
        daily_cols = [col for col in combined.columns if col.endswith('_y')]
        for col in daily_cols:
            base_col = col.replace('_y', '')
            combined[base_col] = combined[base_col + '_x'].fillna(combined[col])
            combined = combined.drop([base_col + '_x', col], axis=1)

        return combined

def get_weather_by_location(location: str, days: int = 7) -> pd.DataFrame:
    """
    Get weather data by location name.

    Args:
        location: Location name (e.g., "Delhi", "New York")
        days: Number of days to forecast

    Returns:
        DataFrame with weather data
    """
    # Simple coordinate mapping - can be enhanced with geocoding API
    coordinates = {
        "delhi": (28.6139, 77.2090),
        "new york": (40.7128, -74.0060),
        "london": (51.5074, -0.1278),
        "tokyo": (35.6762, 139.6503),
        "paris": (48.8566, 2.3522),
        "mumbai": (19.0760, 72.8777),
        "sydney": (-33.8688, 151.2093),
        "berlin": (52.5200, 13.4050)
    }

    location_lower = location.lower().strip()
    if location_lower not in coordinates:
        raise ValueError(f"Location '{location}' not found. Available: {list(coordinates.keys())}")

    lat, lon = coordinates[location_lower]
    connector = OpenMeteoConnector()
    return connector.get_weather_forecast(lat, lon, days)

def load_weather_dataset(location: str = "Delhi", days: int = 7, **kwargs) -> pd.DataFrame:
    """
    Load weather dataset - main entry point.

    Args:
        location: Location name
        days: Number of forecast days
        **kwargs: Additional parameters

    Returns:
        Weather DataFrame
    """
    return get_weather_by_location(location, days)