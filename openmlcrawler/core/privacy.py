"""
Privacy & Security Module for openmlcrawler.

Provides PII detection, anonymization, and compliance checking.
"""

import pandas as pd
import re
import hashlib
from typing import Dict, Any, List, Optional, Union, Set
import logging
from datetime import datetime
import uuid

logger = logging.getLogger(__name__)

class PIIDetector:
    """Personal Identifiable Information (PII) detection and handling."""

    def __init__(self):
        # Common PII patterns
        self.patterns = {
            'email': re.compile(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'),
            'phone': re.compile(r'\b\d{3}[-.]?\d{3}[-.]?\d{4}\b'),
            'ssn': re.compile(r'\b\d{3}-?\d{2}-?\d{4}\b'),
            'credit_card': re.compile(r'\b\d{4}[-\s]?\d{4}[-\s]?\d{4}[-\s]?\d{4}\b'),
            'ip_address': re.compile(r'\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b'),
            'postal_code': re.compile(r'\b\d{5}(?:[-\s]\d{4})?\b'),
            'date_of_birth': re.compile(r'\b\d{1,2}[/-]\d{1,2}[/-]\d{4}\b'),
            'drivers_license': re.compile(r'\b[A-Z]{1,2}\d{6,8}\b'),
            'passport': re.compile(r'\b[A-Z]{1,2}\d{7,9}\b'),
            'bank_account': re.compile(r'\b\d{8,17}\b'),
            'address': re.compile(r'\b\d+\s+[A-Za-z0-9\s,.-]+\b'),
            'name': re.compile(r'\b[A-Z][a-z]+\s+[A-Z][a-z]+\b')  # Simple name pattern
        }

        # Contextual keywords that might indicate PII
        self.context_keywords = {
            'personal': ['name', 'first_name', 'last_name', 'full_name', 'person'],
            'contact': ['email', 'phone', 'mobile', 'address', 'contact'],
            'identification': ['ssn', 'social_security', 'id', 'passport', 'license'],
            'financial': ['credit_card', 'bank_account', 'salary', 'income'],
            'medical': ['diagnosis', 'treatment', 'medication', 'health'],
            'demographic': ['age', 'dob', 'date_of_birth', 'gender', 'ethnicity']
        }

    def scan_dataset(self, df: pd.DataFrame) -> Dict[str, Any]:
        """
        Scan dataset for potential PII.

        Args:
            df: DataFrame to scan

        Returns:
            PII detection results
        """
        pii_findings = {}
        risk_assessment = {}

        for col in df.columns:
            col_lower = col.lower()
            findings = self._scan_column(df[col], col)

            if findings['pii_detected']:
                pii_findings[col] = findings
                risk_assessment[col] = self._assess_risk(findings, col_lower)

        # Overall risk assessment
        overall_risk = self._calculate_overall_risk(risk_assessment)

        return {
            'pii_findings': pii_findings,
            'risk_assessment': risk_assessment,
            'overall_risk': overall_risk,
            'recommendations': self._generate_privacy_recommendations(pii_findings, overall_risk),
            'scan_timestamp': datetime.now().isoformat()
        }

    def _scan_column(self, series: pd.Series, col_name: str) -> Dict[str, Any]:
        """Scan a single column for PII."""
        findings = {
            'pii_detected': False,
            'pii_types': [],
            'matches': {},
            'sample_matches': {},
            'risk_level': 'low'
        }

        col_lower = col_name.lower()
        series_str = series.dropna().astype(str)

        # Check column name for contextual clues
        context_match = self._check_contextual_pii(col_lower)
        if context_match:
            findings['pii_types'].append(context_match)
            findings['pii_detected'] = True

        # Pattern matching
        for pii_type, pattern in self.patterns.items():
            matches = series_str.str.contains(pattern, regex=True, na=False)
            match_count = matches.sum()

            if match_count > 0:
                findings['pii_detected'] = True
                findings['pii_types'].append(pii_type)
                findings['matches'][pii_type] = match_count

                # Sample matches (first 3)
                sample_matches = series_str[matches].head(3).tolist()
                findings['sample_matches'][pii_type] = sample_matches

        return findings

    def _check_contextual_pii(self, col_name: str) -> Optional[str]:
        """Check if column name suggests PII based on keywords."""
        for category, keywords in self.context_keywords.items():
            if any(keyword in col_name for keyword in keywords):
                return category
        return None

    def _assess_risk(self, findings: Dict[str, Any], col_name: str) -> Dict[str, Any]:
        """Assess risk level for PII findings."""
        risk_score = 0
        risk_factors = []

        # Base risk from PII types
        high_risk_types = ['ssn', 'credit_card', 'bank_account', 'medical']
        medium_risk_types = ['email', 'phone', 'address', 'passport']
        low_risk_types = ['ip_address', 'postal_code', 'drivers_license']

        for pii_type in findings['pii_types']:
            if pii_type in high_risk_types:
                risk_score += 3
                risk_factors.append(f"High-risk PII: {pii_type}")
            elif pii_type in medium_risk_types:
                risk_score += 2
                risk_factors.append(f"Medium-risk PII: {pii_type}")
            elif pii_type in low_risk_types:
                risk_score += 1
                risk_factors.append(f"Low-risk PII: {pii_type}")

        # Risk from match frequency
        total_matches = sum(findings['matches'].values())
        match_percentage = total_matches / len(findings.get('series', [])) if findings.get('series') is not None else 0

        if match_percentage > 0.5:
            risk_score += 2
            risk_factors.append("High frequency of PII matches")
        elif match_percentage > 0.1:
            risk_score += 1
            risk_factors.append("Moderate frequency of PII matches")

        # Determine risk level
        if risk_score >= 5:
            risk_level = 'high'
        elif risk_score >= 3:
            risk_level = 'medium'
        else:
            risk_level = 'low'

        return {
            'risk_level': risk_level,
            'risk_score': risk_score,
            'risk_factors': risk_factors
        }

    def _calculate_overall_risk(self, risk_assessment: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate overall dataset risk."""
        if not risk_assessment:
            return {'level': 'low', 'score': 0, 'description': 'No PII detected'}

        high_risk_cols = sum(1 for risk in risk_assessment.values() if risk['risk_level'] == 'high')
        medium_risk_cols = sum(1 for risk in risk_assessment.values() if risk['risk_level'] == 'medium')
        total_risk_score = sum(risk['risk_score'] for risk in risk_assessment.values())

        if high_risk_cols > 0 or total_risk_score >= 8:
            level = 'high'
            description = 'High risk - Contains sensitive PII that requires immediate attention'
        elif medium_risk_cols > 1 or total_risk_score >= 5:
            level = 'medium'
            description = 'Medium risk - Contains PII that should be reviewed'
        elif total_risk_score > 0:
            level = 'low'
            description = 'Low risk - Contains minimal PII'
        else:
            level = 'none'
            description = 'No significant PII detected'

        return {
            'level': level,
            'score': total_risk_score,
            'description': description,
            'high_risk_columns': high_risk_cols,
            'medium_risk_columns': medium_risk_cols
        }

    def _generate_privacy_recommendations(self, pii_findings: Dict[str, Any],
                                        overall_risk: Dict[str, Any]) -> List[str]:
        """Generate privacy recommendations."""
        recommendations = []

        if overall_risk['level'] == 'high':
            recommendations.extend([
                "URGENT: Implement immediate data anonymization",
                "Consider data minimization - remove unnecessary PII columns",
                "Implement access controls and audit logging",
                "Consult legal team for compliance requirements"
            ])
        elif overall_risk['level'] == 'medium':
            recommendations.extend([
                "Review data sharing agreements",
                "Implement pseudonymization for identified columns",
                "Consider aggregating sensitive data",
                "Add data usage warnings in documentation"
            ])
        elif overall_risk['level'] == 'low':
            recommendations.extend([
                "Document PII presence in data dictionary",
                "Consider additional anonymization measures",
                "Regular privacy reviews recommended"
            ])

        # Specific recommendations based on PII types
        pii_types = set()
        for findings in pii_findings.values():
            pii_types.update(findings['pii_types'])

        if 'email' in pii_types:
            recommendations.append("Consider email hashing or domain-only storage")
        if 'phone' in pii_types:
            recommendations.append("Implement phone number masking (show only last 4 digits)")
        if 'address' in pii_types:
            recommendations.append("Consider geographic aggregation instead of full addresses")
        if 'medical' in pii_types:
            recommendations.append("Ensure HIPAA compliance for medical data")

        return recommendations

class DataAnonymizer:
    """Data anonymization utilities."""

    def __init__(self, salt: Optional[str] = None):
        self.salt = salt or str(uuid.uuid4())
        self.pii_detector = PIIDetector()

    def anonymize_dataset(self, df: pd.DataFrame,
                         columns_to_anonymize: Optional[List[str]] = None,
                         method: str = 'auto') -> pd.DataFrame:
        """
        Anonymize sensitive data in dataset.

        Args:
            df: DataFrame to anonymize
            columns_to_anonymize: Specific columns to anonymize
            method: Anonymization method ('hash', 'mask', 'redact', 'auto')

        Returns:
            Anonymized DataFrame
        """
        df_anonymized = df.copy()

        if columns_to_anonymize is None:
            # Auto-detect columns with PII
            pii_scan = self.pii_detector.scan_dataset(df)
            columns_to_anonymize = list(pii_scan['pii_findings'].keys())

        for col in columns_to_anonymize:
            if col in df_anonymized.columns:
                if method == 'auto':
                    method = self._choose_anonymization_method(col, df_anonymized[col])

                df_anonymized[col] = self._anonymize_column(
                    df_anonymized[col], method, col
                )

        logger.info(f"Anonymized {len(columns_to_anonymize)} columns")
        return df_anonymized

    def _choose_anonymization_method(self, col_name: str, series: pd.Series) -> str:
        """Choose appropriate anonymization method based on column content."""
        col_lower = col_name.lower()

        # Email columns
        if 'email' in col_lower:
            return 'hash'

        # Phone numbers
        if 'phone' in col_lower:
            return 'mask'

        # Names
        if any(word in col_lower for word in ['name', 'first', 'last', 'person']):
            return 'redact'

        # Addresses
        if 'address' in col_lower:
            return 'mask'

        # Default to hashing for other PII
        return 'hash'

    def _anonymize_column(self, series: pd.Series, method: str, col_name: str) -> pd.Series:
        """Anonymize a single column."""
        if method == 'hash':
            return series.apply(lambda x: self._hash_value(str(x)) if pd.notna(x) else x)
        elif method == 'mask':
            return series.apply(lambda x: self._mask_value(str(x)) if pd.notna(x) else x)
        elif method == 'redact':
            return series.apply(lambda x: self._redact_value(str(x)) if pd.notna(x) else x)
        else:
            logger.warning(f"Unknown anonymization method: {method}")
            return series

    def _hash_value(self, value: str) -> str:
        """Hash a value with salt."""
        salted_value = f"{self.salt}:{value}"
        return hashlib.sha256(salted_value.encode()).hexdigest()[:16]

    def _mask_value(self, value: str) -> str:
        """Mask a value (show only first/last few characters)."""
        if len(value) <= 4:
            return '*' * len(value)
        elif '@' in value:  # Email
            parts = value.split('@')
            if len(parts) == 2:
                return f"{parts[0][:2]}***@{parts[1]}"
        elif len(value) > 10:  # Phone/address
            return f"{value[:3]}***{value[-3:]}"
        else:
            return f"{value[:1]}***{value[-1:]}" if len(value) > 1 else '*'

    def _redact_value(self, value: str) -> str:
        """Redact a value completely."""
        return '[REDACTED]'

def check_gdpr_compliance(df: pd.DataFrame,
                         data_purpose: str = 'analytics',
                         retention_period_days: Optional[int] = None) -> Dict[str, Any]:
    """
    Check GDPR compliance for dataset.

    Args:
        df: DataFrame to check
        data_purpose: Purpose of data processing
        retention_period_days: Data retention period

    Returns:
        GDPR compliance assessment
    """
    detector = PIIDetector()
    pii_scan = detector.scan_dataset(df)

    compliance_issues = []
    recommendations = []

    # Check for sensitive data categories
    sensitive_categories = ['medical', 'identification', 'financial']
    detected_sensitive = set()

    for col, findings in pii_scan['pii_findings'].items():
        for pii_type in findings['pii_types']:
            if pii_type in sensitive_categories:
                detected_sensitive.add(pii_type)

    if detected_sensitive:
        compliance_issues.append({
            'type': 'sensitive_data',
            'severity': 'high',
            'message': f"Dataset contains sensitive data: {detected_sensitive}",
            'gdpr_article': '9'
        })

    # Check data minimization
    if len(df.columns) > 50:
        compliance_issues.append({
            'type': 'data_minimization',
            'severity': 'medium',
            'message': 'Large number of columns - consider data minimization',
            'gdpr_article': '5(1)(c)'
        })

    # Retention period check
    if retention_period_days and retention_period_days > 365:
        compliance_issues.append({
            'type': 'retention_period',
            'severity': 'medium',
            'message': f'Long retention period ({retention_period_days} days) requires justification',
            'gdpr_article': '5(1)(e)'
        })

    # Generate recommendations
    if compliance_issues:
        recommendations.extend([
            "Conduct Data Protection Impact Assessment (DPIA)",
            "Implement lawful basis for processing",
            "Ensure data subject rights can be exercised",
            "Document processing activities in records",
            "Implement appropriate security measures"
        ])

    return {
        'compliant': len([issue for issue in compliance_issues if issue['severity'] == 'high']) == 0,
        'issues': compliance_issues,
        'recommendations': recommendations,
        'detected_sensitive_data': list(detected_sensitive),
        'assessment_date': datetime.now().isoformat()
    }

def check_hipaa_compliance(df: pd.DataFrame) -> Dict[str, Any]:
    """
    Check HIPAA compliance for healthcare datasets.

    Args:
        df: DataFrame to check

    Returns:
        HIPAA compliance assessment
    """
    detector = PIIDetector()
    pii_scan = detector.scan_dataset(df)

    phi_detected = False
    phi_columns = []

    # Check for Protected Health Information (PHI)
    phi_indicators = ['medical', 'diagnosis', 'treatment', 'medication', 'health']

    for col, findings in pii_scan['pii_findings'].items():
        col_lower = col.lower()

        # Check column names for PHI indicators
        if any(indicator in col_lower for indicator in phi_indicators):
            phi_detected = True
            phi_columns.append(col)

        # Check for medical PII types
        if 'medical' in findings['pii_types']:
            phi_detected = True
            phi_columns.append(col)

    compliance_result = {
        'hipaa_compliant': not phi_detected,
        'phi_detected': phi_detected,
        'phi_columns': phi_columns,
        'recommendations': []
    }

    if phi_detected:
        compliance_result['recommendations'].extend([
            "Implement HIPAA Business Associate Agreements (BAA)",
            "Conduct risk analysis and implement safeguards",
            "Ensure proper encryption of PHI",
            "Implement audit controls and access logging",
            "Train staff on HIPAA requirements",
            "Develop incident response plan"
        ])

    return compliance_result

# Convenience functions for backward compatibility
def detect_pii(df: pd.DataFrame) -> Dict[str, Any]:
    """
    Detect PII in dataset.

    Args:
        df: DataFrame to scan

    Returns:
        PII detection results
    """
    detector = PIIDetector()
    return detector.scan_dataset(df)


def anonymize_data(df: pd.DataFrame, methods: Optional[Dict[str, str]] = None) -> pd.DataFrame:
    """
    Anonymize PII in dataset.

    Args:
        df: DataFrame to anonymize
        methods: Optional mapping of column names to anonymization methods

    Returns:
        Anonymized DataFrame
    """
    anonymizer = DataAnonymizer()
    return anonymizer.anonymize_dataset(df, methods or {})


def check_compliance(df: pd.DataFrame, standard: str = "gdpr") -> Dict[str, Any]:
    """
    Check compliance with privacy standards.

    Args:
        df: DataFrame to check
        standard: Privacy standard ('gdpr' or 'hipaa')

    Returns:
        Compliance check results
    """
    if standard.lower() == "gdpr":
        return check_gdpr_compliance(df)
    elif standard.lower() == "hipaa":
        return check_hipaa_compliance(df)
    else:
        raise ValueError(f"Unsupported privacy standard: {standard}")