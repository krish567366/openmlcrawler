"""
Real-time Data Monitoring Module for OpenML Crawler
"""

import time
import threading
import logging
from typing import Dict, List, Any, Optional, Callable, Union
from datetime import datetime, timedelta
from dataclasses import dataclass
from enum import Enum
import json
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import requests

import pandas as pd
import numpy as np
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import mean_absolute_error, mean_squared_error

from ..core.quality import assess_data_quality
from ..core.schema import detect_schema


logger = logging.getLogger(__name__)


class AlertLevel(Enum):
    """Alert severity levels"""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


class AlertChannel(Enum):
    """Alert notification channels"""
    CONSOLE = "console"
    EMAIL = "email"
    WEBHOOK = "webhook"
    SLACK = "slack"


@dataclass
class AlertRule:
    """Alert rule configuration"""
    name: str
    condition: Callable[[Dict[str, Any]], bool]
    level: AlertLevel
    message: str
    cooldown_minutes: int = 5
    enabled: bool = True
    last_triggered: Optional[datetime] = None


@dataclass
class Alert:
    """Alert instance"""
    rule_name: str
    level: AlertLevel
    message: str
    timestamp: datetime
    data: Dict[str, Any]
    resolved: bool = False
    resolved_at: Optional[datetime] = None


class AlertManager:
    """Manages alerts and notifications"""

    def __init__(self):
        self.rules: Dict[str, AlertRule] = {}
        self.alerts: List[Alert] = []
        self.channels: Dict[AlertChannel, Dict[str, Any]] = {}
        self.notification_handlers: Dict[AlertChannel, Callable] = {}

        # Setup default notification handlers
        self._setup_default_handlers()

    def add_rule(self, rule: AlertRule):
        """Add an alert rule"""
        self.rules[rule.name] = rule
        logger.info(f"Added alert rule: {rule.name}")

    def remove_rule(self, rule_name: str):
        """Remove an alert rule"""
        if rule_name in self.rules:
            del self.rules[rule_name]
            logger.info(f"Removed alert rule: {rule_name}")

    def configure_channel(self, channel: AlertChannel, config: Dict[str, Any]):
        """Configure notification channel"""
        self.channels[channel] = config
        logger.info(f"Configured {channel.value} notification channel")

    def _setup_default_handlers(self):
        """Setup default notification handlers"""
        self.notification_handlers[AlertChannel.CONSOLE] = self._notify_console
        self.notification_handlers[AlertChannel.EMAIL] = self._notify_email
        self.notification_handlers[AlertChannel.WEBHOOK] = self._notify_webhook
        self.notification_handlers[AlertChannel.SLACK] = self._notify_slack

    def check_alerts(self, data: Dict[str, Any]) -> List[Alert]:
        """Check all alert rules against data"""
        triggered_alerts = []

        for rule in self.rules.values():
            if not rule.enabled:
                continue

            # Check cooldown
            if rule.last_triggered:
                cooldown_end = rule.last_triggered + timedelta(minutes=rule.cooldown_minutes)
                if datetime.now() < cooldown_end:
                    continue

            # Check condition
            try:
                if rule.condition(data):
                    alert = Alert(
                        rule_name=rule.name,
                        level=rule.level,
                        message=rule.message,
                        timestamp=datetime.now(),
                        data=data
                    )
                    triggered_alerts.append(alert)
                    rule.last_triggered = datetime.now()
                    self.alerts.append(alert)

                    logger.warning(f"Alert triggered: {rule.name} - {rule.message}")

            except Exception as e:
                logger.error(f"Error checking alert rule {rule.name}: {e}")

        return triggered_alerts

    def send_notifications(self, alerts: List[Alert]):
        """Send notifications for alerts"""
        for alert in alerts:
            for channel, config in self.channels.items():
                try:
                    handler = self.notification_handlers.get(channel)
                    if handler:
                        handler(alert, config)
                except Exception as e:
                    logger.error(f"Error sending {channel.value} notification: {e}")

    def resolve_alert(self, alert: Alert, resolution_note: str = ""):
        """Resolve an alert"""
        alert.resolved = True
        alert.resolved_at = datetime.now()
        logger.info(f"Alert resolved: {alert.rule_name}")

    def get_active_alerts(self) -> List[Alert]:
        """Get currently active alerts"""
        return [alert for alert in self.alerts if not alert.resolved]

    def get_alert_history(self, hours: int = 24) -> List[Alert]:
        """Get alert history for the last N hours"""
        cutoff = datetime.now() - timedelta(hours=hours)
        return [alert for alert in self.alerts if alert.timestamp >= cutoff]

    def _notify_console(self, alert: Alert, config: Dict[str, Any]):
        """Console notification handler"""
        level_colors = {
            AlertLevel.INFO: "\033[92m",  # Green
            AlertLevel.WARNING: "\033[93m",  # Yellow
            AlertLevel.ERROR: "\033[91m",  # Red
            AlertLevel.CRITICAL: "\033[95m"  # Magenta
        }
        color = level_colors.get(alert.level, "")
        reset = "\033[0m"

        print(f"{color}[{alert.level.value.upper()}] {alert.timestamp} - {alert.message}{reset}")

    def _notify_email(self, alert: Alert, config: Dict[str, Any]):
        """Email notification handler"""
        if not all(key in config for key in ['smtp_server', 'smtp_port', 'username', 'password', 'from_email', 'to_emails']):
            logger.error("Email configuration incomplete")
            return

        msg = MIMEMultipart()
        msg['From'] = config['from_email']
        msg['To'] = ', '.join(config['to_emails'])
        msg['Subject'] = f"OpenML Crawler Alert: {alert.level.value.upper()} - {alert.rule_name}"

        body = f"""
OpenML Crawler Alert

Level: {alert.level.value.upper()}
Rule: {alert.rule_name}
Time: {alert.timestamp}
Message: {alert.message}

Data: {json.dumps(alert.data, indent=2, default=str)}
        """

        msg.attach(MIMEText(body, 'plain'))

        try:
            server = smtplib.SMTP(config['smtp_server'], config['smtp_port'])
            server.starttls()
            server.login(config['username'], config['password'])
            server.send_message(msg)
            server.quit()
            logger.info("Email notification sent")
        except Exception as e:
            logger.error(f"Failed to send email: {e}")

    def _notify_webhook(self, alert: Alert, config: Dict[str, Any]):
        """Webhook notification handler"""
        if 'url' not in config:
            logger.error("Webhook URL not configured")
            return

        payload = {
            'alert_level': alert.level.value,
            'rule_name': alert.rule_name,
            'message': alert.message,
            'timestamp': alert.timestamp.isoformat(),
            'data': alert.data
        }

        try:
            response = requests.post(config['url'], json=payload, timeout=10)
            response.raise_for_status()
            logger.info("Webhook notification sent")
        except Exception as e:
            logger.error(f"Failed to send webhook: {e}")

    def _notify_slack(self, alert: Alert, config: Dict[str, Any]):
        """Slack notification handler"""
        if 'webhook_url' not in config:
            logger.error("Slack webhook URL not configured")
            return

        emoji_map = {
            AlertLevel.INFO: ":information_source:",
            AlertLevel.WARNING: ":warning:",
            AlertLevel.ERROR: ":x:",
            AlertLevel.CRITICAL: ":fire:"
        }

        payload = {
            'text': f"{emoji_map.get(alert.level, ':bell:')} *OpenML Crawler Alert*",
            'blocks': [
                {
                    'type': 'section',
                    'text': {
                        'type': 'mrkdwn',
                        'text': f"*{alert.level.value.upper()}*: {alert.message}\n*Rule*: {alert.rule_name}\n*Time*: {alert.timestamp}"
                    }
                }
            ]
        }

        try:
            response = requests.post(config['webhook_url'], json=payload, timeout=10)
            response.raise_for_status()
            logger.info("Slack notification sent")
        except Exception as e:
            logger.error(f"Failed to send Slack notification: {e}")


class AnomalyDetector:
    """Anomaly detection for data streams"""

    def __init__(self, contamination: float = 0.1, random_state: int = 42):
        self.contamination = contamination
        self.random_state = random_state
        self.models: Dict[str, IsolationForest] = {}
        self.scalers: Dict[str, StandardScaler] = {}
        self.baseline_stats: Dict[str, Dict[str, float]] = {}
        self.is_trained = False

    def update_baseline(self, data_stream: List[Dict[str, Any]], feature_columns: List[str]):
        """Update baseline statistics for anomaly detection"""
        if not data_stream:
            return

        df = pd.DataFrame(data_stream)

        # Calculate baseline statistics
        numeric_columns = df[feature_columns].select_dtypes(include=[np.number]).columns

        for col in numeric_columns:
            values = df[col].dropna()
            if len(values) > 0:
                self.baseline_stats[col] = {
                    'mean': values.mean(),
                    'std': values.std(),
                    'min': values.min(),
                    'max': values.max(),
                    'median': values.median()
                }

        logger.info(f"Updated baseline statistics for {len(numeric_columns)} features")

    def train_anomaly_model(self, data_stream: List[Dict[str, Any]], feature_columns: List[str]):
        """Train anomaly detection model"""
        if not data_stream:
            return

        df = pd.DataFrame(data_stream)
        numeric_data = df[feature_columns].select_dtypes(include=[np.number])

        if numeric_data.empty:
            logger.warning("No numeric data available for anomaly detection")
            return

        # Scale data
        scaler = StandardScaler()
        scaled_data = scaler.fit_transform(numeric_data)

        # Train isolation forest
        model = IsolationForest(
            contamination=self.contamination,
            random_state=self.random_state,
            n_estimators=100
        )
        model.fit(scaled_data)

        # Store model and scaler
        model_key = 'default'
        self.models[model_key] = model
        self.scalers[model_key] = scaler
        self.is_trained = True

        logger.info("Anomaly detection model trained")

    def detect_anomalies(self, data: Dict[str, Any], feature_columns: List[str]) -> Dict[str, Any]:
        """Detect anomalies in new data"""
        if not self.is_trained:
            return {'is_anomaly': False, 'score': 0.0, 'confidence': 0.0}

        df = pd.DataFrame([data])
        numeric_data = df[feature_columns].select_dtypes(include=[np.number])

        if numeric_data.empty:
            return {'is_anomaly': False, 'score': 0.0, 'confidence': 0.0}

        model_key = 'default'
        model = self.models.get(model_key)
        scaler = self.scalers.get(model_key)

        if not model or not scaler:
            return {'is_anomaly': False, 'score': 0.0, 'confidence': 0.0}

        # Scale data
        scaled_data = scaler.transform(numeric_data)

        # Predict anomaly
        anomaly_score = model.decision_function(scaled_data)[0]
        is_anomaly = model.predict(scaled_data)[0] == -1

        # Calculate confidence based on distance from baseline
        confidence = self._calculate_anomaly_confidence(data, feature_columns)

        return {
            'is_anomaly': bool(is_anomaly),
            'score': float(anomaly_score),
            'confidence': float(confidence)
        }

    def _calculate_anomaly_confidence(self, data: Dict[str, Any], feature_columns: List[str]) -> float:
        """Calculate confidence score for anomaly detection"""
        if not self.baseline_stats:
            return 0.0

        confidence_scores = []

        for col in feature_columns:
            if col in data and col in self.baseline_stats:
                value = data[col]
                baseline = self.baseline_stats[col]

                if pd.notna(value) and baseline['std'] > 0:
                    # Calculate z-score
                    z_score = abs(value - baseline['mean']) / baseline['std']
                    # Convert to confidence (lower z-score = higher confidence in normalcy)
                    confidence = max(0, 1 - z_score / 3)  # 3-sigma rule
                    confidence_scores.append(confidence)

        return np.mean(confidence_scores) if confidence_scores else 0.0


class PerformanceMonitor:
    """Monitor system and data processing performance"""

    def __init__(self, window_size: int = 100):
        self.window_size = window_size
        self.metrics_history: Dict[str, List] = {}
        self.thresholds: Dict[str, Dict[str, float]] = {}
        self.last_check = datetime.now()

    def record_metric(self, name: str, value: Union[int, float]):
        """Record a performance metric"""
        if name not in self.metrics_history:
            self.metrics_history[name] = []

        self.metrics_history[name].append({
            'value': value,
            'timestamp': datetime.now()
        })

        # Keep only recent history
        if len(self.metrics_history[name]) > self.window_size:
            self.metrics_history[name] = self.metrics_history[name][-self.window_size:]

    def set_threshold(self, metric_name: str, warning: float, critical: float):
        """Set thresholds for a metric"""
        self.thresholds[metric_name] = {
            'warning': warning,
            'critical': critical
        }

    def check_thresholds(self) -> List[Dict[str, Any]]:
        """Check if any metrics exceed thresholds"""
        alerts = []
        now = datetime.now()

        for metric_name, history in self.metrics_history.items():
            if not history or metric_name not in self.thresholds:
                continue

            latest_value = history[-1]['value']
            thresholds = self.thresholds[metric_name]

            if latest_value >= thresholds['critical']:
                alerts.append({
                    'metric': metric_name,
                    'level': 'critical',
                    'value': latest_value,
                    'threshold': thresholds['critical'],
                    'timestamp': now
                })
            elif latest_value >= thresholds['warning']:
                alerts.append({
                    'metric': metric_name,
                    'level': 'warning',
                    'value': latest_value,
                    'threshold': thresholds['warning'],
                    'timestamp': now
                })

        return alerts

    def get_metric_stats(self, metric_name: str) -> Optional[Dict[str, Any]]:
        """Get statistics for a metric"""
        if metric_name not in self.metrics_history:
            return None

        history = self.metrics_history[metric_name]
        if not history:
            return None

        values = [h['value'] for h in history]

        return {
            'current': values[-1],
            'mean': np.mean(values),
            'std': np.std(values),
            'min': min(values),
            'max': max(values),
            'count': len(values)
        }

    def get_all_metrics(self) -> Dict[str, Dict[str, Any]]:
        """Get all metric statistics"""
        return {name: self.get_metric_stats(name) for name in self.metrics_history.keys()}


class RealTimeMonitor:
    """Real-time data monitoring system"""

    def __init__(self):
        self.alert_manager = AlertManager()
        self.anomaly_detector = AnomalyDetector()
        self.performance_monitor = PerformanceMonitor()
        self.is_monitoring = False
        self.monitor_thread = None
        self.data_buffer = []
        self.buffer_size = 1000
        self.feature_columns = []

        # Setup default alert rules
        self._setup_default_alerts()

    def _setup_default_alerts(self):
        """Setup default alert rules"""

        # Data quality alerts
        def data_quality_condition(data):
            if 'quality_score' in data:
                return data['quality_score'] < 0.7
            return False

        self.alert_manager.add_rule(AlertRule(
            name="low_data_quality",
            condition=data_quality_condition,
            level=AlertLevel.WARNING,
            message="Data quality score below threshold",
            cooldown_minutes=10
        ))

        # Processing delay alerts
        def processing_delay_condition(data):
            if 'processing_time' in data:
                return data['processing_time'] > 5.0  # 5 seconds
            return False

        self.alert_manager.add_rule(AlertRule(
            name="high_processing_delay",
            condition=processing_delay_condition,
            level=AlertLevel.WARNING,
            message="Processing delay exceeds threshold",
            cooldown_minutes=5
        ))

        # Anomaly detection alerts
        def anomaly_condition(data):
            if 'anomaly_score' in data:
                return data['anomaly_score'] < -0.5  # Isolation Forest threshold
            return False

        self.alert_manager.add_rule(AlertRule(
            name="data_anomaly_detected",
            condition=anomaly_condition,
            level=AlertLevel.ERROR,
            message="Data anomaly detected",
            cooldown_minutes=1
        ))

    def configure_alerts(self, email_config: Optional[Dict[str, Any]] = None,
                        slack_config: Optional[Dict[str, Any]] = None,
                        webhook_config: Optional[Dict[str, Any]] = None):
        """Configure alert notification channels"""

        if email_config:
            self.alert_manager.configure_channel(AlertChannel.EMAIL, email_config)

        if slack_config:
            self.alert_manager.configure_channel(AlertChannel.SLACK, slack_config)

        if webhook_config:
            self.alert_manager.configure_channel(AlertChannel.WEBHOOK, webhook_config)

    def set_feature_columns(self, columns: List[str]):
        """Set feature columns for anomaly detection"""
        self.feature_columns = columns

    def start_monitoring(self):
        """Start real-time monitoring"""
        if self.is_monitoring:
            return

        self.is_monitoring = True
        self.monitor_thread = threading.Thread(target=self._monitoring_loop)
        self.monitor_thread.daemon = True
        self.monitor_thread.start()

        logger.info("Real-time monitoring started")

    def stop_monitoring(self):
        """Stop real-time monitoring"""
        self.is_monitoring = False
        if self.monitor_thread:
            self.monitor_thread.join(timeout=5)
        logger.info("Real-time monitoring stopped")

    def process_data_point(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Process a data point and check for alerts"""

        # Add timestamp
        data['timestamp'] = datetime.now()

        # Assess data quality
        if isinstance(data.get('data'), dict):
            df_temp = pd.DataFrame([data['data']])
            quality_report = assess_data_quality(df_temp)
            data['quality_score'] = quality_report.get('trust_score', 0.5)

        # Detect anomalies
        if self.feature_columns and self.anomaly_detector.is_trained:
            anomaly_result = self.anomaly_detector.detect_anomalies(data, self.feature_columns)
            data.update(anomaly_result)

        # Record performance metrics
        processing_start = time.time()
        # ... processing logic would go here ...
        processing_time = time.time() - processing_start
        data['processing_time'] = processing_time

        self.performance_monitor.record_metric('processing_time', processing_time)
        self.performance_monitor.record_metric('data_quality', data.get('quality_score', 0))

        # Check alerts
        alerts = self.alert_manager.check_alerts(data)
        if alerts:
            self.alert_manager.send_notifications(alerts)

        # Add to buffer for baseline updates
        self.data_buffer.append(data)
        if len(self.data_buffer) > self.buffer_size:
            self.data_buffer = self.data_buffer[-self.buffer_size:]

        return data

    def _monitoring_loop(self):
        """Main monitoring loop"""
        while self.is_monitoring:
            try:
                # Check performance thresholds
                threshold_alerts = self.performance_monitor.check_thresholds()
                for alert in threshold_alerts:
                    alert_data = {
                        'metric': alert['metric'],
                        'value': alert['value'],
                        'threshold': alert['threshold'],
                        'level': alert['level']
                    }
                    alerts = self.alert_manager.check_alerts(alert_data)
                    if alerts:
                        self.alert_manager.send_notifications(alerts)

                # Update anomaly detection baseline periodically
                if len(self.data_buffer) >= 100 and not self.anomaly_detector.is_trained:
                    self.anomaly_detector.update_baseline(self.data_buffer, self.feature_columns)
                    self.anomaly_detector.train_anomaly_model(self.data_buffer, self.feature_columns)

                time.sleep(1)  # Check every second

            except Exception as e:
                logger.error(f"Error in monitoring loop: {e}")
                time.sleep(5)  # Wait before retrying

    def get_monitoring_status(self) -> Dict[str, Any]:
        """Get current monitoring status"""
        return {
            'is_monitoring': self.is_monitoring,
            'active_alerts': len(self.alert_manager.get_active_alerts()),
            'total_alerts': len(self.alert_manager.alerts),
            'anomaly_detector_trained': self.anomaly_detector.is_trained,
            'buffer_size': len(self.data_buffer),
            'performance_metrics': self.performance_monitor.get_all_metrics(),
            'feature_columns': self.feature_columns
        }

    def get_recent_alerts(self, hours: int = 1) -> List[Alert]:
        """Get recent alerts"""
        return self.alert_manager.get_alert_history(hours)


# Utility functions
def create_real_time_monitor() -> RealTimeMonitor:
    """Create a real-time monitor instance"""
    return RealTimeMonitor()


def setup_email_alerts(smtp_server: str, smtp_port: int, username: str,
                      password: str, from_email: str, to_emails: List[str]) -> Dict[str, Any]:
    """Setup email alert configuration"""
    return {
        'smtp_server': smtp_server,
        'smtp_port': smtp_port,
        'username': username,
        'password': password,
        'from_email': from_email,
        'to_emails': to_emails
    }


def setup_slack_alerts(webhook_url: str) -> Dict[str, Any]:
    """Setup Slack alert configuration"""
    return {
        'webhook_url': webhook_url
    }


def setup_webhook_alerts(url: str) -> Dict[str, Any]:
    """Setup webhook alert configuration"""
    return {
        'url': url
    }


if __name__ == "__main__":
    # Example usage
    monitor = create_real_time_monitor()

    # Configure alerts
    email_config = setup_email_alerts(
        smtp_server="smtp.gmail.com",
        smtp_port=587,
        username="your-email@gmail.com",
        password="your-password",
        from_email="your-email@gmail.com",
        to_emails=["admin@example.com"]
    )
    monitor.configure_alerts(email_config=email_config)

    # Set feature columns for anomaly detection
    monitor.set_feature_columns(['feature1', 'feature2', 'feature3'])

    # Start monitoring
    monitor.start_monitoring()

    # Simulate data processing
    for i in range(10):
        data = {
            'data': {
                'feature1': np.random.normal(0, 1),
                'feature2': np.random.normal(0, 1),
                'feature3': np.random.normal(0, 1)
            }
        }
        result = monitor.process_data_point(data)
        print(f"Processed data point {i+1}: {result}")
        time.sleep(0.5)

    # Get monitoring status
    status = monitor.get_monitoring_status()
    print("Monitoring status:", status)

    # Stop monitoring
    monitor.stop_monitoring()