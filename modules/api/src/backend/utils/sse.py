"""
Server-Sent Events (SSE) manager for handling real-time client connections.
"""

import asyncio
import json
from typing import Dict, Set, Any, Optional
from uuid import UUID
from datetime import datetime
from sse_starlette.sse import EventSourceResponse
from ..utils.log import get_logger

logger = get_logger(__name__)


class SSEManager:
    """
    Manages Server-Sent Events connections for real-time updates.
    
    This class maintains active connections for each shipment and provides
    methods to broadcast events to all connected clients.
    """
    
    def __init__(self):
        # Dictionary mapping shipment_id to set of asyncio.Queue objects
        # Each queue represents a connected client
        self._connections: Dict[str, Set[asyncio.Queue]] = {}
        self._lock = asyncio.Lock()
    
    async def connect(self, shipment_id: str) -> asyncio.Queue:
        """
        Register a new client connection for a shipment.
        
        Args:
            shipment_id: The shipment ID to subscribe to
            
        Returns:
            An asyncio.Queue that will receive events for this shipment
        """
        async with self._lock:
            if shipment_id not in self._connections:
                self._connections[shipment_id] = set()
            
            # Create a queue for this client connection
            queue: asyncio.Queue = asyncio.Queue(maxsize=100)
            self._connections[shipment_id].add(queue)
            
            logger.info(f"Client connected to shipment {shipment_id}. "
                       f"Total connections: {len(self._connections[shipment_id])}")
            
            return queue
    
    async def disconnect(self, shipment_id: str, queue: asyncio.Queue):
        """
        Unregister a client connection.
        
        Args:
            shipment_id: The shipment ID being unsubscribed from
            queue: The queue representing the client connection
        """
        async with self._lock:
            if shipment_id in self._connections:
                self._connections[shipment_id].discard(queue)
                
                # Clean up empty connection sets
                if not self._connections[shipment_id]:
                    del self._connections[shipment_id]
                
                logger.info(f"Client disconnected from shipment {shipment_id}. "
                           f"Remaining connections: {len(self._connections.get(shipment_id, []))}")
    
    async def broadcast(self, shipment_id: str, event_type: str, data: Dict[str, Any]):
        """
        Broadcast an event to all connected clients for a shipment.
        
        Args:
            shipment_id: The shipment ID to broadcast to
            event_type: The type of event (e.g., 'update', 'status_change')
            data: The event data to send
        """
        async with self._lock:
            if shipment_id not in self._connections:
                logger.debug(f"No active connections for shipment {shipment_id}")
                return
            
            # Prepare the event message
            message = {
                "event": event_type,
                "data": data,
                "timestamp": datetime.utcnow().isoformat()
            }
            
            # Send to all connected clients
            disconnected_queues = []
            for queue in self._connections[shipment_id]:
                try:
                    # Use put_nowait to avoid blocking
                    # If queue is full, skip this message (client is too slow)
                    if queue.full():
                        logger.warning(f"Queue full for shipment {shipment_id}, "
                                     f"client may be lagging")
                        continue
                    
                    queue.put_nowait(message)
                except Exception as e:
                    logger.error(f"Failed to queue message for shipment {shipment_id}: {e}")
                    disconnected_queues.append(queue)
            
            # Clean up any disconnected queues
            for queue in disconnected_queues:
                self._connections[shipment_id].discard(queue)
            
            logger.debug(f"Broadcasted {event_type} event to "
                        f"{len(self._connections[shipment_id]) - len(disconnected_queues)} "
                        f"clients for shipment {shipment_id}")
    
    async def broadcast_to_all(self, event_type: str, data: Dict[str, Any]):
        """
        Broadcast an event to all connected clients across all shipments.
        
        Args:
            event_type: The type of event
            data: The event data to send
        """
        async with self._lock:
            shipment_ids = list(self._connections.keys())
        
        for shipment_id in shipment_ids:
            await self.broadcast(shipment_id, event_type, data)
    
    def get_connection_count(self, shipment_id: Optional[str] = None) -> int:
        """
        Get the number of active connections.
        
        Args:
            shipment_id: If provided, returns connections for this shipment only.
                        If None, returns total connections across all shipments.
        
        Returns:
            The number of active connections
        """
        if shipment_id:
            return len(self._connections.get(shipment_id, []))
        else:
            return sum(len(queues) for queues in self._connections.values())
    
    def get_active_shipments(self) -> Set[str]:
        """
        Get the set of shipment IDs with active connections.
        
        Returns:
            A set of shipment IDs
        """
        return set(self._connections.keys())


# Global SSE manager instance
_sse_manager: Optional[SSEManager] = None


def get_sse_manager() -> SSEManager:
    """
    Get the global SSE manager instance.
    
    Returns:
        The global SSEManager instance
    """
    global _sse_manager
    if _sse_manager is None:
        _sse_manager = SSEManager()
    return _sse_manager
