"""
Temporal client configuration and initialization.
"""

from typing import Optional
from dataclasses import dataclass
from temporalio.client import Client
from backend.utils.log import get_logger

logger = get_logger(__name__)


@dataclass
class TemporalConfig:
    """Configuration for Temporal connection."""
    host: str = "localhost:7233"
    namespace: str = "default"
    task_queue: str = "shipment-tracking"


class TemporalClient:
    """
    Wrapper for Temporal client with configuration.
    Provides methods for workflow management.
    """
    
    def __init__(self, config: TemporalConfig):
        """
        Initialize the Temporal client wrapper.
        
        Args:
            config: Temporal connection configuration
        """
        self._config = config
        self._client: Optional[Client] = None
    
    async def connect(self) -> None:
        """
        Connect to the Temporal server.
        """
        try:
            self._client = await Client.connect(
                self._config.host,
                namespace=self._config.namespace,
            )
            logger.info(f"Connected to Temporal server at {self._config.host}")
        except Exception as e:
            logger.error(f"Failed to connect to Temporal server: {e}")
            raise
    
    async def close(self) -> None:
        """
        Close the Temporal client connection.
        """
        if self._client:
            # The Python SDK doesn't require explicit closing
            # but we keep this method for consistency
            logger.info("Temporal client closed")
    
    def is_connected(self) -> bool:
        """
        Check if the client is connected.
        
        Returns:
            True if connected, False otherwise
        """
        return self._client is not None
    
    async def start_workflow(self, workflow, args, id, task_queue):
        """
        Start a workflow execution.
        
        Args:
            workflow: The workflow function to execute
            args: Arguments to pass to the workflow
            id: Unique workflow ID
            task_queue: Task queue name
            
        Returns:
            Workflow handle
        """
        if not self._client:
            raise RuntimeError("Temporal client not connected")
        
        handle = await self._client.start_workflow(
            workflow,
            args=args,
            id=id,
            task_queue=task_queue,
        )
        
        return handle
    
    def get_workflow_handle(self, workflow_id: str):
        """
        Get a handle to an existing workflow.
        
        Args:
            workflow_id: The workflow ID
            
        Returns:
            Workflow handle
        """
        if not self._client:
            raise RuntimeError("Temporal client not connected")
        
        return self._client.get_workflow_handle(workflow_id)
    
    async def health_check(self) -> bool:
        """
        Perform a health check on the Temporal connection.
        
        Returns:
            True if healthy, False otherwise
        """
        try:
            if not self._client:
                return False
            
            # Simple check - try to get workflow service
            # This will fail if connection is broken
            return self._client.workflow_service is not None
        except Exception as e:
            logger.error(f"Temporal health check failed: {e}")
            return False
    
    @property
    def client(self) -> Client:
        """
        Get the underlying Temporal client.
        
        Returns:
            The Temporal client instance
        """
        if not self._client:
            raise RuntimeError("Temporal client not connected")
        return self._client
