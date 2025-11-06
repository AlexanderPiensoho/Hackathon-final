"""
Background task for polling and broadcasting shipment events to SSE connections.
"""

import asyncio
from datetime import datetime, timedelta
from typing import Dict, Set
from ..db.couchbase import EventRepository, ShipmentRepository
from ..utils.log import get_logger
from ..utils.sse import get_sse_manager

logger = get_logger(__name__)


class EventBroadcaster:
    """
    Background task that polls for new events and broadcasts them to connected clients.
    """
    
    def __init__(self, poll_interval: float = 2.0):
        """
        Initialize the event broadcaster.
        
        Args:
            poll_interval: How often to poll for new events (in seconds)
        """
        self.poll_interval = poll_interval
        self._running = False
        self._task = None
        self._last_check_times: Dict[str, datetime] = {}
        self._event_repo = EventRepository()
        self._shipment_repo = ShipmentRepository()
        self._sse_manager = get_sse_manager()
    
    async def start(self):
        """Start the background event broadcaster task."""
        if self._running:
            logger.warning("Event broadcaster is already running")
            return
        
        self._running = True
        self._task = asyncio.create_task(self._run())
        logger.info("Event broadcaster started")
    
    async def stop(self):
        """Stop the background event broadcaster task."""
        if not self._running:
            return
        
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        
        logger.info("Event broadcaster stopped")
    
    async def _run(self):
        """Main loop for the event broadcaster."""
        logger.info("Event broadcaster loop started")
        
        while self._running:
            try:
                await self._check_for_updates()
                await asyncio.sleep(self.poll_interval)
            except asyncio.CancelledError:
                logger.info("Event broadcaster task cancelled")
                break
            except Exception as e:
                logger.error(f"Error in event broadcaster loop: {e}", exc_info=True)
                # Continue running even if there's an error
                await asyncio.sleep(self.poll_interval)
    
    async def _check_for_updates(self):
        """Check for new events and shipment updates for active connections."""
        # Get all shipment IDs with active SSE connections
        active_shipments = self._sse_manager.get_active_shipments()
        
        if not active_shipments:
            # No active connections, skip checking
            return
        
        logger.debug(f"Checking for updates on {len(active_shipments)} active shipments")
        
        for shipment_id in active_shipments:
            try:
                await self._check_shipment_updates(shipment_id)
            except Exception as e:
                logger.error(f"Error checking updates for shipment {shipment_id}: {e}")
    
    async def _check_shipment_updates(self, shipment_id: str):
        """
        Check for new events and status updates for a specific shipment.
        
        Args:
            shipment_id: The shipment ID to check
        """
        # Get the last check time for this shipment
        last_check = self._last_check_times.get(shipment_id)
        
        if last_check is None:
            # First check for this shipment, set to a recent time to avoid flooding
            # with historical events
            last_check = datetime.utcnow() - timedelta(seconds=5)
            self._last_check_times[shipment_id] = last_check
        
        # Check for new events
        try:
            events = self._event_repo.get_events_by_shipment(shipment_id)
            
            # Filter events newer than last check
            new_events = [e for e in events if e.timestamp > last_check]
            
            if new_events:
                logger.info(f"Found {len(new_events)} new events for shipment {shipment_id}")
                
                # Broadcast each new event
                for event in sorted(new_events, key=lambda e: e.timestamp):
                    event_data = {
                        "id": str(event.id),
                        "shipment_id": str(event.shipment_id),
                        "event_type": event.event_type,
                        "description": event.description,
                        "timestamp": event.timestamp.isoformat(),
                        "metadata": event.event_metadata,
                    }
                    
                    await self._sse_manager.broadcast(
                        shipment_id,
                        "update",
                        event_data
                    )
                
                # Update last check time to the most recent event
                self._last_check_times[shipment_id] = max(e.timestamp for e in new_events)
        
        except Exception as e:
            logger.error(f"Error checking events for shipment {shipment_id}: {e}")
        
        # Check for shipment status changes
        try:
            shipment = self._shipment_repo.get_shipment(shipment_id)
            
            if shipment:
                # We'll broadcast status changes if we detect them
                # You can enhance this by storing previous states and comparing
                # For now, we'll let the endpoint handle initial state
                pass
                
        except Exception as e:
            logger.error(f"Error checking shipment status for {shipment_id}: {e}")
    
    def cleanup_inactive_shipments(self):
        """Clean up tracking data for shipments that no longer have active connections."""
        active_shipments = self._sse_manager.get_active_shipments()
        
        # Remove last check times for shipments that are no longer active
        inactive_shipments = set(self._last_check_times.keys()) - active_shipments
        
        for shipment_id in inactive_shipments:
            del self._last_check_times[shipment_id]
        
        if inactive_shipments:
            logger.debug(f"Cleaned up {len(inactive_shipments)} inactive shipment trackers")


# Global broadcaster instance
_broadcaster = None


def get_event_broadcaster() -> EventBroadcaster:
    """
    Get the global event broadcaster instance.
    
    Returns:
        The global EventBroadcaster instance
    """
    global _broadcaster
    if _broadcaster is None:
        _broadcaster = EventBroadcaster()
    return _broadcaster


async def start_event_broadcaster():
    """Start the global event broadcaster."""
    broadcaster = get_event_broadcaster()
    await broadcaster.start()


async def stop_event_broadcaster():
    """Stop the global event broadcaster."""
    broadcaster = get_event_broadcaster()
    await broadcaster.stop()
