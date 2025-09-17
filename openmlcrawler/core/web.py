"""
Web UI for OpenML Crawler - Dataset Exploration Interface
"""

import os
import json
import pandas as pd
from typing import Dict, List, Any, Optional
from pathlib import Path
import plotly.graph_objects as go
import plotly.express as px
from plotly.utils import PlotlyJSONEncoder
import dash
from dash import html, dcc, Input, Output, State, dash_table
import dash_bootstrap_components as dbc
from flask import Flask, request, jsonify
import threading
import webbrowser
from datetime import datetime

from ..core.quality import assess_data_quality
from ..core.privacy import detect_pii
from ..core.reporting import generate_eda_report
from ..core.schema import detect_schema
from ..core.search import SmartSearchEngine


class DatasetExplorer:
    """Web-based dataset exploration interface"""

    def __init__(self, host: str = "127.0.0.1", port: int = 8050):
        self.host = host
        self.port = port
        self.app = dash.Dash(__name__, external_stylesheets=[dbc.themes.BOOTSTRAP])
        self.search_engine = SmartSearchEngine()
        self.loaded_datasets = {}
        self.setup_layout()
        self.setup_callbacks()

    def setup_layout(self):
        """Setup the main dashboard layout"""
        self.app.layout = dbc.Container([
            dbc.Row([
                dbc.Col([
                    html.H1("OpenML Crawler - Dataset Explorer", className="text-center mb-4"),
                    html.Hr()
                ], width=12)
            ]),

            # Navigation Tabs
            dbc.Row([
                dbc.Col([
                    dbc.Tabs([
                        dbc.Tab(label="Dataset Upload", tab_id="upload", children=self._upload_tab()),
                        dbc.Tab(label="Data Exploration", tab_id="explore", children=self._explore_tab()),
                        dbc.Tab(label="Quality Assessment", tab_id="quality", children=self._quality_tab()),
                        dbc.Tab(label="Privacy Analysis", tab_id="privacy", children=self._privacy_tab()),
                        dbc.Tab(label="Visualization", tab_id="viz", children=self._visualization_tab()),
                        dbc.Tab(label="Smart Search", tab_id="search", children=self._search_tab()),
                    ], id="tabs", active_tab="upload")
                ], width=12)
            ]),

            # Status and Alerts
            dbc.Row([
                dbc.Col([
                    dbc.Alert("", id="status-alert", is_open=False, dismissable=True, className="mt-3")
                ], width=12)
            ])
        ], fluid=True)

    def _upload_tab(self):
        """Upload tab for loading datasets"""
        return dbc.Container([
            dbc.Row([
                dbc.Col([
                    html.H3("Upload Dataset"),
                    html.P("Upload a CSV, JSON, or Excel file to start exploring your data.")
                ], width=12)
            ]),
            dbc.Row([
                dbc.Col([
                    dcc.Upload(
                        id='upload-data',
                        children=html.Div([
                            'Drag and Drop or ',
                            html.A('Select Files')
                        ]),
                        style={
                            'width': '100%',
                            'height': '60px',
                            'lineHeight': '60px',
                            'borderWidth': '1px',
                            'borderStyle': 'dashed',
                            'borderRadius': '5px',
                            'textAlign': 'center',
                            'margin': '10px'
                        },
                        multiple=False
                    ),
                    html.Div(id='upload-status')
                ], width=6),
                dbc.Col([
                    html.H4("Quick Load Examples"),
                    dbc.Button("Load Weather Data", id="load-weather-btn", color="primary", className="me-2"),
                    dbc.Button("Load COVID Data", id="load-covid-btn", color="secondary", className="me-2"),
                    dbc.Button("Load Sample ML Data", id="load-ml-btn", color="success"),
                    html.Div(id="quick-load-status", className="mt-3")
                ], width=6)
            ]),
            dbc.Row([
                dbc.Col([
                    html.H4("Loaded Datasets"),
                    html.Div(id="dataset-list")
                ], width=12)
            ])
        ])

    def _explore_tab(self):
        """Data exploration tab"""
        return dbc.Container([
            dbc.Row([
                dbc.Col([
                    html.H3("Data Exploration"),
                    html.P("Explore your dataset structure, statistics, and basic insights.")
                ], width=12)
            ]),
            dbc.Row([
                dbc.Col([
                    dbc.Select(
                        id="dataset-selector",
                        options=[],
                        placeholder="Select a dataset to explore"
                    )
                ], width=4),
                dbc.Col([
                    dbc.Button("Refresh Data", id="refresh-btn", color="primary")
                ], width=2)
            ]),
            dbc.Row([
                dbc.Col([
                    html.H4("Dataset Overview"),
                    html.Div(id="dataset-overview")
                ], width=12)
            ]),
            dbc.Row([
                dbc.Col([
                    html.H4("Data Preview"),
                    dash_table.DataTable(
                        id='data-table',
                        page_size=10,
                        style_table={'overflowX': 'auto'},
                        style_cell={'textAlign': 'left'},
                        style_header={'backgroundColor': 'rgb(230, 230, 230)', 'fontWeight': 'bold'}
                    )
                ], width=12)
            ]),
            dbc.Row([
                dbc.Col([
                    html.H4("Column Statistics"),
                    html.Div(id="column-stats")
                ], width=12)
            ])
        ])

    def _quality_tab(self):
        """Data quality assessment tab"""
        return dbc.Container([
            dbc.Row([
                dbc.Col([
                    html.H3("Data Quality Assessment"),
                    html.P("Analyze data quality metrics, missing values, duplicates, and outliers.")
                ], width=12)
            ]),
            dbc.Row([
                dbc.Col([
                    dbc.Button("Run Quality Assessment", id="quality-btn", color="primary", size="lg"),
                    html.Div(id="quality-results", className="mt-3")
                ], width=12)
            ]),
            dbc.Row([
                dbc.Col([
                    html.H4("Quality Metrics"),
                    dcc.Graph(id="quality-chart")
                ], width=6),
                dbc.Col([
                    html.H4("Issues Summary"),
                    html.Div(id="quality-issues")
                ], width=6)
            ])
        ])

    def _privacy_tab(self):
        """Privacy analysis tab"""
        return dbc.Container([
            dbc.Row([
                dbc.Col([
                    html.H3("Privacy & PII Analysis"),
                    html.P("Detect personally identifiable information and assess privacy risks.")
                ], width=12)
            ]),
            dbc.Row([
                dbc.Col([
                    dbc.Button("Scan for PII", id="pii-btn", color="warning", size="lg"),
                    html.Div(id="pii-results", className="mt-3")
                ], width=12)
            ]),
            dbc.Row([
                dbc.Col([
                    html.H4("PII Detection Results"),
                    html.Div(id="pii-details")
                ], width=6),
                dbc.Col([
                    html.H4("Anonymization Options"),
                    html.Div(id="anonymization-options")
                ], width=6)
            ])
        ])

    def _visualization_tab(self):
        """Data visualization tab"""
        return dbc.Container([
            dbc.Row([
                dbc.Col([
                    html.H3("Data Visualization"),
                    html.P("Create interactive charts and graphs to understand your data.")
                ], width=12)
            ]),
            dbc.Row([
                dbc.Col([
                    dbc.Select(
                        id="chart-type",
                        options=[
                            {"label": "Histogram", "value": "histogram"},
                            {"label": "Scatter Plot", "value": "scatter"},
                            {"label": "Box Plot", "value": "box"},
                            {"label": "Correlation Matrix", "value": "correlation"},
                            {"label": "Time Series", "value": "timeseries"}
                        ],
                        value="histogram",
                        placeholder="Select chart type"
                    )
                ], width=3),
                dbc.Col([
                    dbc.Select(
                        id="x-column",
                        options=[],
                        placeholder="X-axis column"
                    )
                ], width=3),
                dbc.Col([
                    dbc.Select(
                        id="y-column",
                        options=[],
                        placeholder="Y-axis column"
                    )
                ], width=3),
                dbc.Col([
                    dbc.Button("Generate Chart", id="chart-btn", color="primary")
                ], width=3)
            ]),
            dbc.Row([
                dbc.Col([
                    dcc.Graph(id="main-chart")
                ], width=12)
            ])
        ])

    def _search_tab(self):
        """Smart search tab"""
        return dbc.Container([
            dbc.Row([
                dbc.Col([
                    html.H3("Smart Dataset Search"),
                    html.P("Search for datasets using AI-powered semantic search.")
                ], width=12)
            ]),
            dbc.Row([
                dbc.Col([
                    dbc.Input(
                        id="search-query",
                        type="text",
                        placeholder="Enter search query (e.g., 'climate change data', 'financial datasets')",
                        className="mb-3"
                    ),
                    dbc.Button("Search", id="search-btn", color="primary"),
                    html.Div(id="search-results", className="mt-3")
                ], width=12)
            ])
        ])

    def setup_callbacks(self):
        """Setup Dash callbacks for interactivity"""

        @self.app.callback(
            Output("upload-status", "children"),
            Output("dataset-list", "children"),
            Input("upload-data", "contents"),
            State("upload-data", "filename"),
            State("upload-data", "last_modified")
        )
        def handle_upload(contents, filename, last_modified):
            if contents is None:
                return "", self._get_dataset_list()

            try:
                # Parse uploaded file
                df = self._parse_uploaded_file(contents, filename)
                dataset_id = f"upload_{len(self.loaded_datasets)}"
                self.loaded_datasets[dataset_id] = {
                    'data': df,
                    'filename': filename,
                    'uploaded_at': datetime.now()
                }

                status = dbc.Alert(f"Successfully uploaded {filename} with {len(df)} rows", color="success")
                return status, self._get_dataset_list()
            except Exception as e:
                status = dbc.Alert(f"Error uploading file: {str(e)}", color="danger")
                return status, self._get_dataset_list()

        @self.app.callback(
            Output("quick-load-status", "children"),
            Output("dataset-list", "children", allow_duplicate=True),
            Input("load-weather-btn", "n_clicks"),
            Input("load-covid-btn", "n_clicks"),
            Input("load-ml-btn", "n_clicks"),
            prevent_initial_call=True
        )
        def handle_quick_load(weather_clicks, covid_clicks, ml_clicks):
            ctx = dash.callback_context
            if not ctx.triggered:
                return "", self._get_dataset_list()

            button_id = ctx.triggered[0]["prop_id"].split(".")[0]

            try:
                if button_id == "load-weather-btn":
                    from ..connectors.weather import load_weather_data
                    df = load_weather_data("Delhi", days=7)
                    dataset_id = f"weather_{len(self.loaded_datasets)}"
                    name = "Weather Data (Delhi)"
                elif button_id == "load-covid-btn":
                    from ..core.crawler import Crawler
                    crawler = Crawler()
                    df = crawler.crawl_and_parse("https://datahub.io/core/covid-19/countries.csv", "csv")
                    dataset_id = f"covid_{len(self.loaded_datasets)}"
                    name = "COVID-19 Data"
                elif button_id == "load-ml-btn":
                    # Load sample ML dataset
                    from sklearn.datasets import load_iris
                    iris = load_iris()
                    df = pd.DataFrame(data=iris.data, columns=iris.feature_names)
                    df['target'] = iris.target
                    dataset_id = f"iris_{len(self.loaded_datasets)}"
                    name = "Iris Dataset"

                self.loaded_datasets[dataset_id] = {
                    'data': df,
                    'filename': name,
                    'uploaded_at': datetime.now()
                }

                status = dbc.Alert(f"Successfully loaded {name} with {len(df)} rows", color="success")
                return status, self._get_dataset_list()
            except Exception as e:
                status = dbc.Alert(f"Error loading data: {str(e)}", color="danger")
                return status, self._get_dataset_list()

        @self.app.callback(
            Output("dataset-selector", "options"),
            Input("dataset-list", "children")
        )
        def update_dataset_selector(_):
            return [{"label": info['filename'], "value": ds_id}
                   for ds_id, info in self.loaded_datasets.items()]

        @self.app.callback(
            Output("dataset-overview", "children"),
            Output("data-table", "data"),
            Output("data-table", "columns"),
            Output("column-stats", "children"),
            Input("dataset-selector", "value")
        )
        def update_exploration(dataset_id):
            if not dataset_id or dataset_id not in self.loaded_datasets:
                return "", [], [], ""

            df = self.loaded_datasets[dataset_id]['data']

            # Dataset overview
            overview = dbc.Card([
                dbc.CardBody([
                    html.H5("Dataset Summary", className="card-title"),
                    html.P(f"Rows: {len(df)}"),
                    html.P(f"Columns: {len(df.columns)}"),
                    html.P(f"Memory usage: {df.memory_usage(deep=True).sum() / 1024:.1f} KB")
                ])
            ])

            # Data table
            table_data = df.head(100).to_dict('records')
            table_columns = [{"name": col, "id": col} for col in df.columns]

            # Column statistics
            stats = []
            for col in df.columns:
                col_stats = dbc.Card([
                    dbc.CardBody([
                        html.H6(col),
                        html.P(f"Type: {df[col].dtype}"),
                        html.P(f"Unique: {df[col].nunique()}"),
                        html.P(f"Missing: {df[col].isnull().sum()}")
                    ])
                ], className="mb-2")
                stats.append(col_stats)

            return overview, table_data, table_columns, html.Div(stats)

        @self.app.callback(
            Output("quality-results", "children"),
            Output("quality-chart", "figure"),
            Output("quality-issues", "children"),
            Input("quality-btn", "n_clicks"),
            State("dataset-selector", "value"),
            prevent_initial_call=True
        )
        def run_quality_assessment(n_clicks, dataset_id):
            if not dataset_id or dataset_id not in self.loaded_datasets:
                return "Please select a dataset first", {}, ""

            df = self.loaded_datasets[dataset_id]['data']
            quality_report = assess_data_quality(df)

            # Quality results summary
            results = dbc.Card([
                dbc.CardBody([
                    html.H5("Quality Assessment Results"),
                    html.P(f"Completeness Score: {quality_report['completeness_score']:.2f}"),
                    html.P(f"Missing Rate: {quality_report['missing_rate']:.2%}"),
                    html.P(f"Duplicate Rate: {quality_report['duplicate_rate']:.2%}")
                ])
            ])

            # Quality visualization
            fig = go.Figure()
            fig.add_trace(go.Bar(
                x=['Completeness', 'Missing Rate', 'Duplicate Rate'],
                y=[quality_report['completeness_score'],
                   quality_report['missing_rate'],
                   quality_report['duplicate_rate']],
                name='Quality Metrics'
            ))
            fig.update_layout(title="Data Quality Metrics")

            # Issues summary
            issues = []
            if quality_report['missing_rate'] > 0.1:
                issues.append(dbc.Alert("High missing data rate detected", color="warning"))
            if quality_report['duplicate_rate'] > 0.05:
                issues.append(dbc.Alert("Significant duplicate data detected", color="warning"))

            return results, fig, html.Div(issues)

        @self.app.callback(
            Output("pii-results", "children"),
            Output("pii-details", "children"),
            Output("anonymization-options", "children"),
            Input("pii-btn", "n_clicks"),
            State("dataset-selector", "value"),
            prevent_initial_call=True
        )
        def run_pii_analysis(n_clicks, dataset_id):
            if not dataset_id or dataset_id not in self.loaded_datasets:
                return "Please select a dataset first", "", ""

            df = self.loaded_datasets[dataset_id]['data']
            pii_report = detect_pii(df)

            if not pii_report:
                results = dbc.Alert("No PII detected in the dataset", color="success")
                return results, "", ""

            results = dbc.Alert(f"PII detected in {len(pii_report)} columns", color="warning")

            # PII details
            details = []
            for col, pii_type in pii_report.items():
                details.append(dbc.Card([
                    dbc.CardBody([
                        html.H6(f"Column: {col}"),
                        html.P(f"PII Type: {pii_type}"),
                        html.P(f"Sample values: {df[col].dropna().head(3).tolist()}")
                    ])
                ], className="mb-2"))

            # Anonymization options
            options = dbc.Card([
                dbc.CardBody([
                    html.H6("Anonymization Options"),
                    dbc.Button("Hash Sensitive Data", id="hash-btn", color="primary", className="me-2"),
                    dbc.Button("Mask PII", id="mask-btn", color="secondary", className="me-2"),
                    dbc.Button("Redact Columns", id="redact-btn", color="danger")
                ])
            ])

            return results, html.Div(details), options

        @self.app.callback(
            Output("x-column", "options"),
            Output("y-column", "options"),
            Input("dataset-selector", "value")
        )
        def update_column_options(dataset_id):
            if not dataset_id or dataset_id not in self.loaded_datasets:
                return [], []

            df = self.loaded_datasets[dataset_id]['data']
            options = [{"label": col, "value": col} for col in df.columns]
            return options, options

        @self.app.callback(
            Output("main-chart", "figure"),
            Input("chart-btn", "n_clicks"),
            State("dataset-selector", "value"),
            State("chart-type", "value"),
            State("x-column", "value"),
            State("y-column", "value"),
            prevent_initial_call=True
        )
        def generate_chart(n_clicks, dataset_id, chart_type, x_col, y_col):
            if not dataset_id or dataset_id not in self.loaded_datasets:
                return {}

            df = self.loaded_datasets[dataset_id]['data']

            if not x_col:
                return {}

            try:
                if chart_type == "histogram":
                    fig = px.histogram(df, x=x_col, title=f"Distribution of {x_col}")
                elif chart_type == "scatter" and y_col:
                    fig = px.scatter(df, x=x_col, y=y_col, title=f"{y_col} vs {x_col}")
                elif chart_type == "box":
                    fig = px.box(df, x=x_col, title=f"Box plot of {x_col}")
                elif chart_type == "correlation":
                    corr_matrix = df.select_dtypes(include=[float, int]).corr()
                    fig = px.imshow(corr_matrix, title="Correlation Matrix")
                elif chart_type == "timeseries" and x_col in df.columns:
                    if pd.api.types.is_datetime64_any_dtype(df[x_col]):
                        fig = px.line(df, x=x_col, y=y_col or df.select_dtypes(include=[float, int]).columns[0],
                                    title=f"Time Series of {y_col or 'First Numeric Column'}")
                    else:
                        fig = {}
                else:
                    fig = {}

                return fig
            except Exception as e:
                return {"data": [], "layout": {"title": f"Error generating chart: {str(e)}"}}

        @self.app.callback(
            Output("search-results", "children"),
            Input("search-btn", "n_clicks"),
            State("search-query", "value"),
            prevent_initial_call=True
        )
        def perform_search(n_clicks, query):
            if not query:
                return "Please enter a search query"

            try:
                # Index loaded datasets
                for ds_id, info in self.loaded_datasets.items():
                    self.search_engine.index_dataset(info['data'], ds_id)

                # Perform search
                results = self.search_engine.search_datasets(query)

                if not results:
                    return dbc.Alert("No matching datasets found", color="info")

                result_cards = []
                for result in results[:5]:  # Show top 5 results
                    card = dbc.Card([
                        dbc.CardBody([
                            html.H6(result['dataset_id']),
                            html.P(f"Similarity: {result['similarity_score']:.3f}"),
                            html.P(f"Rows: {len(self.loaded_datasets[result['dataset_id']]['data'])}")
                        ])
                    ], className="mb-2")
                    result_cards.append(card)

                return html.Div(result_cards)
            except Exception as e:
                return dbc.Alert(f"Search error: {str(e)}", color="danger")

    def _parse_uploaded_file(self, contents, filename):
        """Parse uploaded file content"""
        import base64
        import io

        content_type, content_string = contents.split(',')
        decoded = base64.b64decode(content_string)

        if filename.endswith('.csv'):
            df = pd.read_csv(io.StringIO(decoded.decode('utf-8')))
        elif filename.endswith('.json'):
            df = pd.read_json(io.StringIO(decoded.decode('utf-8')))
        elif filename.endswith(('.xlsx', '.xls')):
            df = pd.read_excel(io.BytesIO(decoded))
        else:
            raise ValueError("Unsupported file format")

        return df

    def _get_dataset_list(self):
        """Get list of loaded datasets"""
        if not self.loaded_datasets:
            return html.P("No datasets loaded yet")

        items = []
        for ds_id, info in self.loaded_datasets.items():
            item = dbc.ListGroupItem([
                html.H6(info['filename']),
                html.P(f"Rows: {len(info['data'])}, Columns: {len(info['data'].columns)}"),
                html.Small(f"Loaded: {info['uploaded_at'].strftime('%Y-%m-%d %H:%M:%S')}")
            ])
            items.append(item)

        return dbc.ListGroup(items)

    def run_server(self, debug: bool = False, open_browser: bool = True):
        """Run the web server"""
        if open_browser:
            def open_browser_tab():
                import time
                time.sleep(2)  # Wait for server to start
                webbrowser.open(f"http://{self.host}:{self.port}")

            threading.Thread(target=open_browser_tab, daemon=True).start()

        self.app.run_server(host=self.host, port=self.port, debug=debug)


def launch_web_ui(host: str = "127.0.0.1", port: int = 8050, debug: bool = False):
    """Launch the web UI for dataset exploration"""
    explorer = DatasetExplorer(host=host, port=port)
    print(f"Starting OpenML Crawler Web UI at http://{host}:{port}")
    print("Press Ctrl+C to stop the server")
    explorer.run_server(debug=debug)


if __name__ == "__main__":
    launch_web_ui()