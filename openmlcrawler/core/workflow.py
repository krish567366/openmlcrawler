"""
Workflow Engine Module for openmlcrawler.

Provides YAML-based workflow orchestration with conditional branching and error handling.
"""

import yaml
import json
import logging
from typing import Dict, Any, List, Optional, Union, Callable
from pathlib import Path
import pandas as pd
from datetime import datetime
import asyncio
from concurrent.futures import ThreadPoolExecutor
import traceback

logger = logging.getLogger(__name__)

class WorkflowStep:
    """Represents a single step in a workflow."""

    def __init__(self,
                 step_id: str,
                 step_type: str,
                 config: Dict[str, Any],
                 conditions: Optional[List[Dict[str, Any]]] = None):
        self.step_id = step_id
        self.step_type = step_type
        self.config = config
        self.conditions = conditions or []
        self.status = 'pending'  # pending, running, completed, failed, skipped
        self.result: Optional[Any] = None
        self.error: Optional[str] = None
        self.start_time: Optional[datetime] = None
        self.end_time: Optional[datetime] = None

    def should_execute(self, context: Dict[str, Any]) -> bool:
        """Check if step should execute based on conditions."""
        if not self.conditions:
            return True

        for condition in self.conditions:
            if not self._evaluate_condition(condition, context):
                return False

        return True

    def _evaluate_condition(self, condition: Dict[str, Any], context: Dict[str, Any]) -> bool:
        """Evaluate a single condition."""
        condition_type = condition.get('type', 'value')
        field = condition.get('field')
        operator = condition.get('operator', 'equals')
        value = condition.get('value')

        if field is None:
            return False

        if condition_type == 'value':
            actual_value = self._get_nested_value(context, field)
        elif condition_type == 'step_status':
            step_id = condition.get('step_id')
            if step_id in context.get('step_results', {}):
                actual_value = context['step_results'][step_id].get('status')
            else:
                return False
        else:
            return False

        return self._compare_values(actual_value, operator, value)

    def _get_nested_value(self, obj: Any, path: str) -> Any:
        """Get nested value from object using dot notation."""
        try:
            for key in path.split('.'):
                if isinstance(obj, dict):
                    obj = obj[key]
                elif isinstance(obj, list) and key.isdigit():
                    obj = obj[int(key)]
                else:
                    return None
            return obj
        except (KeyError, IndexError, TypeError):
            return None

    def _compare_values(self, actual: Any, operator: str, expected: Any) -> bool:
        """Compare values using specified operator."""
        if operator == 'equals':
            return actual == expected
        elif operator == 'not_equals':
            return actual != expected
        elif operator == 'greater_than':
            return actual > expected if actual is not None and expected is not None else False
        elif operator == 'less_than':
            return actual < expected if actual is not None and expected is not None else False
        elif operator == 'contains':
            return expected in actual if isinstance(actual, (str, list)) else False
        elif operator == 'not_contains':
            return expected not in actual if isinstance(actual, (str, list)) else False
        elif operator == 'is_null':
            return actual is None
        elif operator == 'is_not_null':
            return actual is not None
        else:
            return False

class WorkflowEngine:
    """YAML-based workflow orchestration engine."""

    def __init__(self, workflow_path: Optional[str] = None):
        self.workflow_path = Path(workflow_path) if workflow_path else None
        self.workflow_config = {}
        self.steps = {}
        self.context = {}
        self.step_results = {}
        self.executor = ThreadPoolExecutor(max_workers=4)

        if self.workflow_path and self.workflow_path.exists():
            self.load_workflow(self.workflow_path)

    def load_workflow(self, workflow_path: Union[str, Path]):
        """Load workflow configuration from YAML file."""
        workflow_path = Path(workflow_path)

        try:
            with open(workflow_path, 'r', encoding='utf-8') as f:
                self.workflow_config = yaml.safe_load(f)

            self._parse_steps()
            logger.info(f"Loaded workflow: {workflow_path}")

        except Exception as e:
            logger.error(f"Error loading workflow: {e}")
            raise

    def _parse_steps(self):
        """Parse workflow steps from configuration."""
        self.steps = {}

        for step_config in self.workflow_config.get('steps', []):
            step_id = step_config['id']
            step_type = step_config['type']
            config = step_config.get('config', {})
            conditions = step_config.get('conditions', [])

            self.steps[step_id] = WorkflowStep(
                step_id=step_id,
                step_type=step_type,
                config=config,
                conditions=conditions
            )

    def execute_workflow(self,
                        input_data: Optional[Any] = None,
                        async_execution: bool = False) -> Dict[str, Any]:
        """
        Execute the workflow.

        Args:
            input_data: Initial input data for the workflow
            async_execution: Whether to execute steps asynchronously

        Returns:
            Workflow execution results
        """
        self.context = {
            'input_data': input_data,
            'step_results': {},
            'workflow_start_time': datetime.now(),
            'global_variables': self.workflow_config.get('variables', {})
        }

        try:
            if async_execution:
                return asyncio.run(self._execute_async())
            else:
                return self._execute_sync()

        except Exception as e:
            logger.error(f"Workflow execution failed: {e}")
            return {
                'status': 'failed',
                'error': str(e),
                'step_results': self.step_results,
                'execution_time': (datetime.now() - self.context['workflow_start_time']).total_seconds()
            }

    def _execute_sync(self) -> Dict[str, Any]:
        """Execute workflow synchronously."""
        execution_order = self._get_execution_order()

        for step_id in execution_order:
            step = self.steps[step_id]

            if step.should_execute(self.context):
                self._execute_step(step)
            else:
                step.status = 'skipped'
                logger.info(f"Skipped step: {step_id}")

        return self._build_execution_result()

    async def _execute_async(self) -> Dict[str, Any]:
        """Execute workflow asynchronously."""
        execution_order = self._get_execution_order()

        for step_id in execution_order:
            step = self.steps[step_id]

            if step.should_execute(self.context):
                await self._execute_step_async(step)
            else:
                step.status = 'skipped'
                logger.info(f"Skipped step: {step_id}")

        return self._build_execution_result()

    def _get_execution_order(self) -> List[str]:
        """Get the execution order of steps based on dependencies."""
        # Simple topological sort (can be enhanced for complex dependencies)
        executed = set()
        order = []

        def can_execute(step_id: str) -> bool:
            step = self.steps[step_id]
            if not step.conditions:
                return True

            # Check if all dependent steps are executed
            for condition in step.conditions:
                if condition.get('type') == 'step_status':
                    dep_step_id = condition.get('step_id')
                    if dep_step_id and dep_step_id not in executed:
                        return False

            return True

        while len(order) < len(self.steps):
            progress = False

            for step_id in self.steps:
                if step_id not in executed and can_execute(step_id):
                    order.append(step_id)
                    executed.add(step_id)
                    progress = True

            if not progress:
                # Handle circular dependencies or remaining steps
                remaining = [s for s in self.steps if s not in executed]
                order.extend(remaining)
                break

        return order

    def _execute_step(self, step: WorkflowStep):
        """Execute a single workflow step."""
        step.status = 'running'
        step.start_time = datetime.now()

        try:
            result = self._run_step_function(step)
            step.result = result
            step.status = 'completed'

            # Update context with step result
            self.context['step_results'][step.step_id] = {
                'status': 'completed',
                'result': result,
                'execution_time': (datetime.now() - step.start_time).total_seconds()
            }

            logger.info(f"Completed step: {step.step_id}")

        except Exception as e:
            step.status = 'failed'
            step.error = str(e)

            self.context['step_results'][step.step_id] = {
                'status': 'failed',
                'error': str(e),
                'execution_time': (datetime.now() - step.start_time).total_seconds()
            }

            logger.error(f"Failed step {step.step_id}: {e}")

        finally:
            step.end_time = datetime.now()

    async def _execute_step_async(self, step: WorkflowStep):
        """Execute a single workflow step asynchronously."""
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(self.executor, self._execute_step, step)

    def _run_step_function(self, step: WorkflowStep) -> Any:
        """Run the actual step function based on step type."""
        step_type = step.step_type

        if step_type == 'load_dataset':
            return self._step_load_dataset(step.config)
        elif step_type == 'crawl_and_prepare':
            return self._step_crawl_and_prepare(step.config)
        elif step_type == 'clean_data':
            return self._step_clean_data(step.config)
        elif step_type == 'validate_data':
            return self._step_validate_data(step.config)
        elif step_type == 'export_dataset':
            return self._step_export_dataset(step.config)
        elif step_type == 'run_quality_check':
            return self._step_run_quality_check(step.config)
        elif step_type == 'generate_report':
            return self._step_generate_report(step.config)
        elif step_type == 'upload_to_cloud':
            return self._step_upload_to_cloud(step.config)
        elif step_type == 'custom_function':
            return self._step_custom_function(step.config)
        else:
            raise ValueError(f"Unknown step type: {step_type}")

    def _step_load_dataset(self, config: Dict[str, Any]) -> pd.DataFrame:
        """Load dataset step."""
        try:
            from .. import load_dataset
        except ImportError:
            raise ImportError("load_dataset function not available. Please check main module.")

        url = config.get('url')
        if not url:
            raise ValueError("URL required for load_dataset step")

        return load_dataset(url, **config.get('options', {}))

    def _step_crawl_and_prepare(self, config: Dict[str, Any]) -> pd.DataFrame:
        """Crawl and prepare dataset step."""
        from ..core.crawler import crawl_and_prepare

        urls = config.get('urls', [])
        if not urls:
            raise ValueError("URLs required for crawl_and_prepare step")

        return crawl_and_prepare(urls, **config.get('options', {}))

    def _step_clean_data(self, config: Dict[str, Any]) -> pd.DataFrame:
        """Clean data step."""
        from ..core.cleaners import clean_dataset

        # Get input data from previous step or context
        input_data = self._get_input_data(config)
        if not isinstance(input_data, pd.DataFrame):
            raise ValueError("Input data must be a DataFrame for clean_data step")

        return clean_dataset(input_data, **config.get('options', {}))

    def _step_validate_data(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """Validate data step."""
        try:
            from ..core.quality import validate_dataset_schema
        except ImportError:
            raise ImportError("validate_dataset_schema function not available. Please check quality module.")

        input_data = self._get_input_data(config)
        if not isinstance(input_data, pd.DataFrame):
            raise ValueError("Input data must be a DataFrame for validate_data step")

        expected_schema = config.get('expected_schema', {})
        return validate_dataset_schema(input_data, expected_schema)

    def _step_export_dataset(self, config: Dict[str, Any]) -> str:
        """Export dataset step."""
        from ..core.exporter import export_dataset

        input_data = self._get_input_data(config)
        if not isinstance(input_data, pd.DataFrame):
            raise ValueError("Input data must be a DataFrame for export_dataset step")

        output_path = config.get('output_path')
        if not output_path:
            raise ValueError("Output path required for export_dataset step")

        return export_dataset(input_data, output_path, **config.get('options', {}))

    def _step_run_quality_check(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """Run quality check step."""
        try:
            from ..core.quality import check_data_quality
        except ImportError:
            raise ImportError("check_data_quality function not available. Please check quality module.")

        input_data = self._get_input_data(config)
        if not isinstance(input_data, pd.DataFrame):
            raise ValueError("Input data must be a DataFrame for quality_check step")

        return check_data_quality(input_data, **config.get('options', {}))

    def _step_generate_report(self, config: Dict[str, Any]) -> str:
        """Generate report step."""
        try:
            from ..core.reporting import generate_cli_report
        except ImportError:
            raise ImportError("generate_cli_report function not available. Please check reporting module.")

        input_data = self._get_input_data(config)
        if not isinstance(input_data, pd.DataFrame):
            raise ValueError("Input data must be a DataFrame for generate_report step")

        output_path = config.get('output_path')
        if not output_path:
            raise ValueError("Output path required for generate_report step")

        return generate_cli_report(input_data, output_path, **config.get('options', {}))

    def _step_upload_to_cloud(self, config: Dict[str, Any]) -> str:
        """Upload to cloud step."""
        from ..core.cloud import create_cloud_manager

        input_data = self._get_input_data(config)
        if not isinstance(input_data, pd.DataFrame):
            raise ValueError("Input data must be a DataFrame for upload_to_cloud step")

        provider = config.get('provider')
        if not provider:
            raise ValueError("Provider required for upload_to_cloud step")

        cloud_manager = create_cloud_manager()
        # Note: This would need proper connector setup in practice
        return cloud_manager.upload_dataset(
            input_data,
            config.get('dataset_id', 'workflow_dataset'),
            provider,
            **config.get('options', {})
        )

    def _step_custom_function(self, config: Dict[str, Any]) -> Any:
        """Execute custom function step."""
        function_name = config.get('function')
        if not function_name:
            raise ValueError("Function name required for custom_function step")

        # This would need a function registry in practice
        # For now, just return a placeholder
        logger.warning(f"Custom function {function_name} not implemented")
        return {"message": f"Custom function {function_name} executed"}

    def _get_input_data(self, config: Dict[str, Any]) -> Any:
        """Get input data for a step from previous steps or context."""
        input_from = config.get('input_from')

        if input_from == 'previous_step':
            # Get from last completed step
            for step_id in reversed(list(self.step_results.keys())):
                if self.step_results[step_id]['status'] == 'completed':
                    return self.step_results[step_id]['result']
        elif input_from and input_from in self.step_results:
            return self.step_results[input_from]['result']
        elif 'input_data' in self.context:
            return self.context['input_data']
        else:
            raise ValueError("No input data available for step")

    def _build_execution_result(self) -> Dict[str, Any]:
        """Build the final execution result."""
        total_time = (datetime.now() - self.context['workflow_start_time']).total_seconds()

        completed_steps = [s for s in self.steps.values() if s.status == 'completed']
        failed_steps = [s for s in self.steps.values() if s.status == 'failed']
        skipped_steps = [s for s in self.steps.values() if s.status == 'skipped']

        status = 'completed'
        if failed_steps:
            status = 'failed'
        elif not completed_steps:
            status = 'no_steps_completed'

        return {
            'status': status,
            'total_steps': len(self.steps),
            'completed_steps': len(completed_steps),
            'failed_steps': len(failed_steps),
            'skipped_steps': len(skipped_steps),
            'execution_time': total_time,
            'step_results': {
                step_id: {
                    'status': step.status,
                    'result': step.result,
                    'error': step.error,
                    'execution_time': (step.end_time - step.start_time).total_seconds() if step.end_time and step.start_time else None
                }
                for step_id, step in self.steps.items()
            }
        }

    def get_workflow_status(self) -> Dict[str, Any]:
        """Get current workflow execution status."""
        return {
            'total_steps': len(self.steps),
            'step_statuses': {
                step_id: {
                    'status': step.status,
                    'start_time': step.start_time,
                    'end_time': step.end_time
                }
                for step_id, step in self.steps.items()
            },
            'context': self.context
        }

# Workflow template functions
def create_data_processing_workflow() -> Dict[str, Any]:
    """Create a standard data processing workflow template."""
    return {
        'name': 'Data Processing Pipeline',
        'description': 'Standard workflow for loading, cleaning, validating, and exporting datasets',
        'variables': {
            'input_format': 'auto',
            'output_format': 'parquet',
            'enable_validation': True
        },
        'steps': [
            {
                'id': 'load_data',
                'type': 'load_dataset',
                'config': {
                    'url': '${input_url}',
                    'options': {
                        'format': '${input_format}'
                    }
                }
            },
            {
                'id': 'clean_data',
                'type': 'clean_data',
                'config': {
                    'input_from': 'load_data',
                    'options': {
                        'remove_duplicates': True,
                        'handle_missing': 'interpolate'
                    }
                }
            },
            {
                'id': 'validate_data',
                'type': 'validate_data',
                'config': {
                    'input_from': 'clean_data',
                    'options': {
                        'strict_mode': '${enable_validation}'
                    }
                },
                'conditions': [
                    {
                        'type': 'value',
                        'field': 'variables.enable_validation',
                        'operator': 'equals',
                        'value': True
                    }
                ]
            },
            {
                'id': 'quality_check',
                'type': 'run_quality_check',
                'config': {
                    'input_from': 'clean_data',
                    'options': {
                        'generate_report': True
                    }
                }
            },
            {
                'id': 'export_data',
                'type': 'export_dataset',
                'config': {
                    'input_from': 'clean_data',
                    'output_path': '${output_path}',
                    'options': {
                        'format': '${output_format}'
                    }
                }
            }
        ]
    }

def create_ml_preparation_workflow() -> Dict[str, Any]:
    """Create a machine learning data preparation workflow template."""
    return {
        'name': 'ML Data Preparation Pipeline',
        'description': 'Workflow for preparing datasets for machine learning',
        'variables': {
            'target_column': None,
            'test_split': 0.2,
            'validation_split': 0.1
        },
        'steps': [
            {
                'id': 'load_data',
                'type': 'load_dataset',
                'config': {
                    'url': '${input_url}'
                }
            },
            {
                'id': 'clean_data',
                'type': 'clean_data',
                'config': {
                    'input_from': 'load_data',
                    'options': {
                        'remove_duplicates': True,
                        'handle_missing': 'drop'
                    }
                }
            },
            {
                'id': 'validate_data',
                'type': 'validate_data',
                'config': {
                    'input_from': 'clean_data'
                }
            },
            {
                'id': 'prepare_for_ml',
                'type': 'custom_function',
                'config': {
                    'function': 'prepare_ml_dataset',
                    'input_from': 'clean_data',
                    'options': {
                        'target_column': '${target_column}',
                        'test_split': '${test_split}',
                        'validation_split': '${validation_split}'
                    }
                }
            },
            {
                'id': 'generate_report',
                'type': 'generate_report',
                'config': {
                    'input_from': 'clean_data',
                    'output_path': '${report_path}'
                }
            }
        ]
    }

# Convenience functions
def execute_workflow_from_file(workflow_path: str,
                              input_data: Optional[Any] = None,
                              async_execution: bool = False) -> Dict[str, Any]:
    """Execute a workflow from a YAML file."""
    engine = WorkflowEngine(workflow_path)
    return engine.execute_workflow(input_data, async_execution)

def execute_workflow_from_config(config: Dict[str, Any],
                                input_data: Optional[Any] = None,
                                async_execution: bool = False) -> Dict[str, Any]:
    """Execute a workflow from a configuration dictionary."""
    engine = WorkflowEngine()
    engine.workflow_config = config
    engine._parse_steps()
    return engine.execute_workflow(input_data, async_execution)