"""
Visualization & Reporting Module for openmlcrawler.

Provides auto EDA reports, schema diagrams, and CLI reporting.
"""

import pandas as pd
import numpy as np
from typing import Dict, Any, List, Optional, Union
import logging
import json
import os
from pathlib import Path
from datetime import datetime
import matplotlib.pyplot as plt
import seaborn as sns

logger = logging.getLogger(__name__)

class DataVisualizer:
    """Data visualization and reporting utilities."""

    def __init__(self, df: pd.DataFrame, output_dir: str = "./reports"):
        self.df = df.copy()
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)

        # Set up matplotlib
        plt.style.use('default')
        sns.set_palette("husl")

    def generate_eda_report(self,
                           title: str = "Dataset EDA Report",
                           include_plots: bool = True) -> str:
        """
        Generate comprehensive EDA report.

        Args:
            title: Report title
            include_plots: Whether to include plots

        Returns:
            Path to generated report
        """
        report_data = {
            'title': title,
            'generated_at': datetime.now().isoformat(),
            'dataset_info': self._get_dataset_info(),
            'univariate_analysis': self._univariate_analysis(),
            'bivariate_analysis': self._bivariate_analysis(),
            'missing_data_analysis': self._missing_data_analysis(),
            'correlation_analysis': self._correlation_analysis(),
            'outlier_analysis': self._outlier_analysis()
        }

        # Generate HTML report
        html_content = self._generate_html_report(report_data, include_plots)
        report_path = self.output_dir / f"eda_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html"

        with open(report_path, 'w', encoding='utf-8') as f:
            f.write(html_content)

        # Generate plots if requested
        if include_plots:
            self._generate_plots(report_data)

        logger.info(f"EDA report generated: {report_path}")
        return str(report_path)

    def _get_dataset_info(self) -> Dict[str, Any]:
        """Get basic dataset information."""
        return {
            'shape': self.df.shape,
            'columns': len(self.df.columns),
            'rows': len(self.df),
            'memory_usage': f"{self.df.memory_usage(deep=True).sum() / 1024 / 1024:.2f} MB",
            'dtypes': self.df.dtypes.to_dict(),
            'column_names': list(self.df.columns)
        }

    def _univariate_analysis(self) -> Dict[str, Any]:
        """Perform univariate analysis."""
        analysis = {}

        for col in self.df.columns:
            col_analysis = {
                'dtype': str(self.df[col].dtype),
                'n_unique': self.df[col].nunique(),
                'n_missing': self.df[col].isnull().sum(),
                'missing_percentage': (self.df[col].isnull().sum() / len(self.df)) * 100
            }

            if self.df[col].dtype in ['int64', 'float64']:
                col_analysis.update({
                    'mean': self.df[col].mean(),
                    'median': self.df[col].median(),
                    'std': self.df[col].std(),
                    'min': self.df[col].min(),
                    'max': self.df[col].max(),
                    'skewness': self.df[col].skew(),
                    'kurtosis': self.df[col].kurtosis()
                })
            elif self.df[col].dtype == 'object':
                value_counts = self.df[col].value_counts()
                col_analysis.update({
                    'most_common': value_counts.head(5).to_dict(),
                    'least_common': value_counts.tail(3).to_dict()
                })

            analysis[col] = col_analysis

        return analysis

    def _bivariate_analysis(self) -> Dict[str, Any]:
        """Perform bivariate analysis for numeric columns."""
        numeric_cols = self.df.select_dtypes(include=[np.number]).columns

        if len(numeric_cols) < 2:
            return {'message': 'Need at least 2 numeric columns for bivariate analysis'}

        analysis = {}

        # Correlation matrix
        corr_matrix = self.df[numeric_cols].corr()
        analysis['correlation_matrix'] = corr_matrix.to_dict()

        # High correlations
        high_corr = []
        for i in range(len(corr_matrix.columns)):
            for j in range(i+1, len(corr_matrix.columns)):
                corr_value = corr_matrix.iloc[i, j]
                if abs(corr_value) > 0.7:
                    high_corr.append({
                        'var1': corr_matrix.columns[i],
                        'var2': corr_matrix.columns[j],
                        'correlation': corr_value
                    })

        analysis['high_correlations'] = high_corr
        return analysis

    def _missing_data_analysis(self) -> Dict[str, Any]:
        """Analyze missing data patterns."""
        missing_data = self.df.isnull().sum()
        missing_percentage = (missing_data / len(self.df)) * 100

        return {
            'missing_counts': missing_data.to_dict(),
            'missing_percentages': missing_percentage.to_dict(),
            'total_missing': missing_data.sum(),
            'rows_with_missing': (self.df.isnull().any(axis=1)).sum(),
            'columns_with_missing': (missing_data > 0).sum()
        }

    def _correlation_analysis(self) -> Dict[str, Any]:
        """Analyze correlations."""
        numeric_cols = self.df.select_dtypes(include=[np.number]).columns

        if len(numeric_cols) < 2:
            return {'message': 'Need at least 2 numeric columns for correlation analysis'}

        corr_matrix = self.df[numeric_cols].corr()

        # Find strongest correlations
        correlations = []
        for i in range(len(corr_matrix.columns)):
            for j in range(i+1, len(corr_matrix.columns)):
                corr_value = corr_matrix.iloc[i, j]
                correlations.append({
                    'var1': corr_matrix.columns[i],
                    'var2': corr_matrix.columns[j],
                    'correlation': corr_value,
                    'strength': 'strong' if abs(corr_value) > 0.7 else 'moderate' if abs(corr_value) > 0.5 else 'weak'
                })

        # Sort by absolute correlation
        correlations.sort(key=lambda x: abs(x['correlation']), reverse=True)

        return {
            'correlation_matrix': corr_matrix.to_dict(),
            'top_correlations': correlations[:10]
        }

    def _outlier_analysis(self) -> Dict[str, Any]:
        """Analyze outliers in numeric columns."""
        numeric_cols = self.df.select_dtypes(include=[np.number]).columns
        outlier_analysis = {}

        for col in numeric_cols:
            # IQR method
            Q1 = self.df[col].quantile(0.25)
            Q3 = self.df[col].quantile(0.75)
            IQR = Q3 - Q1

            lower_bound = Q1 - 1.5 * IQR
            upper_bound = Q3 + 1.5 * IQR

            outliers = self.df[(self.df[col] < lower_bound) | (self.df[col] > upper_bound)]
            outlier_count = len(outliers)

            outlier_analysis[col] = {
                'outlier_count': outlier_count,
                'outlier_percentage': (outlier_count / len(self.df)) * 100,
                'lower_bound': lower_bound,
                'upper_bound': upper_bound,
                'min_value': self.df[col].min(),
                'max_value': self.df[col].max()
            }

        return outlier_analysis

    def _generate_html_report(self, report_data: Dict[str, Any], include_plots: bool) -> str:
        """Generate HTML report content."""
        html_template = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <title>{report_data['title']}</title>
            <style>
                body {{ font-family: Arial, sans-serif; margin: 40px; }}
                .header {{ background: #f0f0f0; padding: 20px; border-radius: 5px; }}
                .section {{ margin: 30px 0; }}
                .metric {{ background: #e8f4f8; padding: 10px; margin: 5px 0; border-radius: 3px; }}
                table {{ border-collapse: collapse; width: 100%; margin: 10px 0; }}
                th, td {{ border: 1px solid #ddd; padding: 8px; text-align: left; }}
                th {{ background-color: #f2f2f2; }}
                .plot-container {{ margin: 20px 0; }}
            </style>
        </head>
        <body>
            <div class="header">
                <h1>{report_data['title']}</h1>
                <p>Generated on: {report_data['generated_at']}</p>
            </div>

            <div class="section">
                <h2>Dataset Overview</h2>
                <div class="metric">Shape: {report_data['dataset_info']['rows']} rows × {report_data['dataset_info']['columns']} columns</div>
                <div class="metric">Memory Usage: {report_data['dataset_info']['memory_usage']}</div>
            </div>

            <div class="section">
                <h2>Data Types</h2>
                <table>
                    <tr><th>Column</th><th>Data Type</th><th>Unique Values</th><th>Missing %</th></tr>
                    {"".join(f"<tr><td>{col}</td><td>{info['dtype']}</td><td>{info['n_unique']}</td><td>{info['missing_percentage']:.1f}%</td></tr>"
                            for col, info in report_data['univariate_analysis'].items())}
                </table>
            </div>

            <div class="section">
                <h2>Missing Data Analysis</h2>
                <div class="metric">Total Missing Values: {report_data['missing_data_analysis']['total_missing']}</div>
                <div class="metric">Rows with Missing Data: {report_data['missing_data_analysis']['rows_with_missing']}</div>
                <div class="metric">Columns with Missing Data: {report_data['missing_data_analysis']['columns_with_missing']}</div>
            </div>

            {"<div class='section'><h2>Correlation Analysis</h2><p>Top correlations:</p><ul>" +
             "".join(f"<li>{corr['var1']} ↔ {corr['var2']}: {corr['correlation']:.3f} ({corr['strength']})</li>"
                    for corr in report_data['correlation_analysis'].get('top_correlations', [])) +
             "</ul></div>" if 'top_correlations' in report_data['correlation_analysis'] else ""}

            <div class="section">
                <h2>Outlier Analysis</h2>
                <table>
                    <tr><th>Column</th><th>Outlier Count</th><th>Outlier %</th><th>Range</th></tr>
                    {"".join(f"<tr><td>{col}</td><td>{info['outlier_count']}</td><td>{info['outlier_percentage']:.1f}%</td><td>{info['min_value']:.2f} - {info['max_value']:.2f}</td></tr>"
                            for col, info in report_data['outlier_analysis'].items())}
                </table>
            </div>
        </body>
        </html>
        """

        return html_template

    def _generate_plots(self, report_data: Dict[str, Any]):
        """Generate plots for the report."""
        plots_dir = self.output_dir / "plots"
        plots_dir.mkdir(exist_ok=True)

        # Missing data heatmap
        plt.figure(figsize=(10, 6))
        missing_matrix = self.df.isnull()
        sns.heatmap(missing_matrix, cbar=False, cmap='viridis')
        plt.title('Missing Data Pattern')
        plt.savefig(plots_dir / 'missing_data_heatmap.png', dpi=150, bbox_inches='tight')
        plt.close()

        # Correlation heatmap
        numeric_cols = self.df.select_dtypes(include=[np.number]).columns
        if len(numeric_cols) > 1:
            plt.figure(figsize=(10, 8))
            corr_matrix = self.df[numeric_cols].corr()
            sns.heatmap(corr_matrix, annot=True, cmap='coolwarm', center=0)
            plt.title('Correlation Matrix')
            plt.savefig(plots_dir / 'correlation_heatmap.png', dpi=150, bbox_inches='tight')
            plt.close()

        # Distribution plots for numeric columns
        for col in numeric_cols[:5]:  # Limit to first 5 columns
            plt.figure(figsize=(8, 6))
            sns.histplot(self.df[col].dropna(), kde=True)
            plt.title(f'Distribution of {col}')
            plt.savefig(plots_dir / f'distribution_{col}.png', dpi=150, bbox_inches='tight')
            plt.close()

def generate_schema_diagram(df: pd.DataFrame,
                          output_path: str = "./schema_diagram.html") -> str:
    """
    Generate interactive schema diagram.

    Args:
        df: DataFrame to visualize
        output_path: Output path for HTML file

    Returns:
        Path to generated diagram
    """
    # Create schema information
    schema_info = []

    for col in df.columns:
        col_info = {
            'name': col,
            'dtype': str(df[col].dtype),
            'n_unique': df[col].nunique(),
            'n_missing': df[col].isnull().sum(),
            'missing_pct': (df[col].isnull().sum() / len(df)) * 100
        }

        if df[col].dtype in ['int64', 'float64']:
            col_info.update({
                'min': df[col].min(),
                'max': df[col].max(),
                'mean': df[col].mean(),
                'std': df[col].std()
            })

        schema_info.append(col_info)

    # Generate HTML with D3.js visualization
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <title>Dataset Schema Diagram</title>
        <script src="https://d3js.org/d3.v7.min.js"></script>
        <style>
            .node {{ stroke: #fff; stroke-width: 2px; }}
            .link {{ stroke: #999; stroke-opacity: 0.6; }}
            .column-card {{ background: #f8f9fa; border: 1px solid #dee2e6; border-radius: 5px; padding: 10px; margin: 5px; }}
            .column-name {{ font-weight: bold; }}
            .column-info {{ font-size: 0.9em; color: #666; }}
        </style>
    </head>
    <body>
        <h1>Dataset Schema Diagram</h1>
        <div id="schema-container">
            {"".join(f'''
            <div class="column-card">
                <div class="column-name">{col['name']}</div>
                <div class="column-info">
                    Type: {col['dtype']}<br>
                    Unique: {col['n_unique']}<br>
                    Missing: {col['n_missing']} ({col['missing_pct']:.1f}%)
                </div>
            </div>
            ''' for col in schema_info)}
        </div>

        <script>
            // Simple D3.js visualization
            const data = {json.dumps(schema_info)};

            const svg = d3.select("#schema-container")
                .append("svg")
                .attr("width", 800)
                .attr("height", 400);

            // Add some basic visualization
            const nodes = svg.selectAll("circle")
                .data(data)
                .enter()
                .append("circle")
                .attr("cx", (d, i) => 50 + i * 100)
                .attr("cy", 200)
                .attr("r", d => Math.max(10, Math.min(30, d.n_unique / 10)))
                .attr("fill", "steelblue")
                .attr("opacity", 0.7);

            // Add labels
            svg.selectAll("text")
                .data(data)
                .enter()
                .append("text")
                .attr("x", (d, i) => 50 + i * 100)
                .attr("y", 250)
                .attr("text-anchor", "middle")
                .text(d => d.name)
                .attr("font-size", "12px");
        </script>
    </body>
    </html>
    """

    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(html_content)

    logger.info(f"Schema diagram generated: {output_path}")
    return output_path

def generate_cli_report(df: pd.DataFrame,
                       output_path: Optional[str] = None,
                       format: str = 'text') -> str:
    """
    Generate CLI-friendly dataset report.

    Args:
        df: DataFrame to report on
        output_path: Output file path (optional)
        format: Report format ('text', 'json', 'markdown')

    Returns:
        Report content or path
    """
    report = {
        'shape': df.shape,
        'columns': len(df.columns),
        'rows': len(df),
        'dtypes': df.dtypes.value_counts().to_dict(),
        'missing_summary': {
            'total_missing': df.isnull().sum().sum(),
            'columns_with_missing': (df.isnull().sum() > 0).sum(),
            'rows_with_missing': (df.isnull().any(axis=1)).sum()
        },
        'numeric_summary': {},
        'categorical_summary': {}
    }

    # Numeric columns summary
    numeric_cols = df.select_dtypes(include=[np.number]).columns
    if len(numeric_cols) > 0:
        report['numeric_summary'] = {
            'columns': list(numeric_cols),
            'stats': df[numeric_cols].describe().to_dict()
        }

    # Categorical columns summary
    cat_cols = df.select_dtypes(include=['object', 'category']).columns
    if len(cat_cols) > 0:
        report['categorical_summary'] = {
            'columns': list(cat_cols),
            'unique_counts': {col: df[col].nunique() for col in cat_cols}
        }

    if format == 'json':
        content = json.dumps(report, indent=2, default=str)
    elif format == 'markdown':
        content = f"""# Dataset Report

## Overview
- **Shape**: {report['shape'][0]} rows × {report['shape'][1]} columns
- **Total Missing Values**: {report['missing_summary']['total_missing']}
- **Columns with Missing Data**: {report['missing_summary']['columns_with_missing']}

## Data Types
{chr(10).join(f"- {dtype}: {count}" for dtype, count in report['dtypes'].items())}

## Numeric Columns ({len(report['numeric_summary'].get('columns', []))})
{chr(10).join(f"- {col}" for col in report['numeric_summary'].get('columns', []))}

## Categorical Columns ({len(report['categorical_summary'].get('columns', []))})
{chr(10).join(f"- {col} ({report['categorical_summary']['unique_counts'].get(col, 0)} unique)" for col in report['categorical_summary'].get('columns', []))}
"""
    else:  # text format
        content = f"""Dataset Report
==============

Shape: {report['shape'][0]} rows × {report['shape'][1]} columns
Missing Values: {report['missing_summary']['total_missing']} total
Columns with Missing: {report['missing_summary']['columns_with_missing']}
Rows with Missing: {report['missing_summary']['rows_with_missing']}

Data Types:
{chr(10).join(f"  {dtype}: {count}" for dtype, count in report['dtypes'].items())}

Numeric Columns: {len(report['numeric_summary'].get('columns', []))}
Categorical Columns: {len(report['categorical_summary'].get('columns', []))}
"""

    if output_path:
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(content)
        return f"Report saved to: {output_path}"

    return content

# Convenience functions for backward compatibility
def generate_eda_report(df: pd.DataFrame, output_path: Optional[str] = None,
                       include_plots: bool = True, format: str = "html") -> str:
    """
    Generate EDA report for dataset.

    Args:
        df: DataFrame to analyze
        output_path: Path to save report
        include_plots: Whether to include plots
        format: Report format ('html' or 'text')

    Returns:
        Report content or file path
    """
    visualizer = DataVisualizer(df)
    return visualizer.generate_eda_report(output_path, include_plots, format)


def generate_schema_diagram(df: pd.DataFrame, output_path: Optional[str] = None,
                           format: str = "text") -> str:
    """
    Generate schema diagram for dataset.

    Args:
        df: DataFrame to analyze
        output_path: Path to save diagram
        format: Diagram format

    Returns:
        Diagram content or file path
    """
    # Simple text-based schema diagram
    schema_info = []
    schema_info.append("Dataset Schema")
    schema_info.append("=" * 50)
    schema_info.append(f"Shape: {df.shape[0]} rows × {df.shape[1]} columns")
    schema_info.append("")

    schema_info.append("Columns:")
    for col in df.columns:
        dtype = str(df[col].dtype)
        null_count = df[col].isnull().sum()
        null_pct = (null_count / len(df)) * 100
        schema_info.append(f"  {col}: {dtype} (nulls: {null_count} / {null_pct:.1f}%)")

    content = "\n".join(schema_info)

    if output_path:
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(content)
        return f"Schema diagram saved to: {output_path}"

    return content


def generate_cli_report(df: pd.DataFrame, format: str = "text") -> str:
    """
    Generate CLI-friendly report for dataset.

    Args:
        df: DataFrame to analyze
        format: Report format

    Returns:
        Report content
    """
    visualizer = DataVisualizer(df)
    return visualizer.generate_cli_report(format)