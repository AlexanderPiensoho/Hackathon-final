"""
Temporal worker for executing workflows and activities.
"""

import asyncio
from typing import Optional
from temporalio.client import Client
from temporalio.worker import Worker

from backend.utils.log import get_logger
from backend.temporal.client import TemporalConfig

# Import workflows
from backend.workflows.shipment_tracking import ShipmentTrackingWorkflow
from backend.workflows.issue_resolution import (
    IssueResolutionWorkflow,
    IssueEscalationWorkflow,
)

# Import activities
from backend.temporal.activities import (
    pickup_from_supplier,
    transit_to_port,
    departure_from_china,
    in_transit_to_sweden,
    arrival_in_sweden,
    customs_processing,
    final_delivery,
    emit_workflow_status,
    create_human_intervention_issue,
)

logger = get_logger(__name__)


class TemporalWorker:
    """
    Temporal worker that processes workflows and activities.
    """
    
    def __init__(self, client: Client, config: TemporalConfig):
        """
        Initialize the Temporal worker.
        
        Args:
            client: Connected Temporal client
            config: Temporal configuration
        """
        self._client = client
        self._config = config
        self._worker: Optional[Worker] = None
        self._worker_task: Optional[asyncio.Task] = None
    
    def create_worker(self) -> Worker:
        """
        Create a Temporal worker with registered workflows and activities.
        
        Returns:
            Configured Worker instance
        """
        worker = Worker(
            self._client,
            task_queue=self._config.task_queue,
            workflows=[
                ShipmentTrackingWorkflow,
                IssueResolutionWorkflow,
                IssueEscalationWorkflow,
            ],
            activities=[
                pickup_from_supplier,
                transit_to_port,
                departure_from_china,
                in_transit_to_sweden,
                arrival_in_sweden,
                customs_processing,
                final_delivery,
                emit_workflow_status,
                create_human_intervention_issue,
            ],
        )
        
        logger.info(
            f"Created Temporal worker for task queue: {self._config.task_queue}"
        )
        
        return worker
    
    async def start(self) -> None:
        """
        Start the Temporal worker.
        The worker runs in the background processing workflows and activities.
        """
        if self._worker_task is not None:
            logger.warning("Worker is already running")
            return
        
        try:
            self._worker = self.create_worker()
            
            # Start the worker in a background task
            self._worker_task = asyncio.create_task(self._worker.run())
            
            logger.info("Temporal worker started successfully")
            
        except Exception as e:
            logger.error(f"Failed to start Temporal worker: {e}")
            raise
    
    async def stop(self) -> None:
        """
        Stop the Temporal worker gracefully.
        """
        if self._worker_task is None:
            logger.warning("Worker is not running")
            return
        
        try:
            logger.info("Stopping Temporal worker...")
            
            # Cancel the worker task
            self._worker_task.cancel()
            
            try:
                await self._worker_task
            except asyncio.CancelledError:
                logger.info("Temporal worker stopped successfully")
            
            self._worker_task = None
            self._worker = None
            
        except Exception as e:
            logger.error(f"Error stopping Temporal worker: {e}")
            raise
    
    def is_running(self) -> bool:
        """
        Check if the worker is currently running.
        
        Returns:
            True if running, False otherwise
        """
        return self._worker_task is not None and not self._worker_task.done()


async def start_worker(client: Client, config: TemporalConfig) -> TemporalWorker:
    """
    Create and start a Temporal worker.
    
    Args:
        client: Connected Temporal client
        config: Temporal configuration
        
    Returns:
        Started TemporalWorker instance
    """
    worker = TemporalWorker(client, config)
    await worker.start()
    return worker
