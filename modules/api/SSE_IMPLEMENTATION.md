# Server-Sent Events (SSE) Implementation

This document describes the real-time updates implementation using Server-Sent Events (SSE) for the shipment tracking API.

## Overview

The SSE implementation provides real-time updates to clients when shipment events occur. It consists of three main components:

1. **SSEManager** (`utils/sse.py`) - Manages client connections and broadcasts events
2. **EventBroadcaster** (`utils/event_broadcaster.py`) - Background task that polls for new events
3. **SSE Endpoint** (`routes/shipments.py`) - `/shipments/{id}/events` endpoint that clients connect to

## Architecture

### SSEManager

The `SSEManager` class maintains a mapping of shipment IDs to connected clients:

- Each client connection is represented by an `asyncio.Queue`
- When events occur, they are pushed to all queues for the relevant shipment
- Automatically handles connection/disconnection lifecycle
- Cleans up empty connection sets

**Key Methods:**
- `connect(shipment_id)` - Register a new client connection
- `disconnect(shipment_id, queue)` - Unregister a client
- `broadcast(shipment_id, event_type, data)` - Send event to all clients for a shipment
- `get_active_shipments()` - Get shipments with active connections

### EventBroadcaster

The `EventBroadcaster` runs as a background task that:

1. Polls for new events every 2 seconds
2. Only checks shipments with active SSE connections (optimized)
3. Tracks last check time per shipment to avoid duplicate events
4. Broadcasts new events through the SSEManager
5. Automatically cleans up inactive shipment trackers

**Configuration:**
- Poll interval: 2 seconds (configurable)
- Started automatically during application startup
- Stopped gracefully during shutdown

### SSE Endpoint

**Endpoint:** `GET /shipments/{shipment_id}/events`

**Event Types:**
- `shipment` - Initial shipment data (sent once on connection)
- `update` - New event occurred (location update, status change, etc.)
- `status_change` - Shipment status changed
- `error` - Error occurred

**Features:**
- Verifies shipment exists before streaming
- Sends initial shipment state immediately
- Sends last 10 historical events
- Keeps connection alive with 30-second keepalive
- Handles client disconnections gracefully
- Uses `EventSourceResponse` from `sse-starlette`

## Client Usage

### JavaScript/TypeScript Example

```javascript
// Connect to SSE endpoint
const shipmentId = '12345678-1234-1234-1234-123456789abc';
const eventSource = new EventSource(`http://localhost:8000/shipments/${shipmentId}/events`);

// Listen for initial shipment data
eventSource.addEventListener('shipment', (event) => {
    const shipment = JSON.parse(event.data);
    console.log('Initial shipment state:', shipment);
    // Update UI with initial data
});

// Listen for event updates
eventSource.addEventListener('update', (event) => {
    const eventData = JSON.parse(event.data);
    console.log('New event:', eventData);
    // Add event to timeline
});

// Listen for status changes
eventSource.addEventListener('status_change', (event) => {
    const statusData = JSON.parse(event.data);
    console.log('Status changed:', statusData);
    // Update shipment status in UI
});

// Handle errors
eventSource.addEventListener('error', (event) => {
    const errorData = JSON.parse(event.data);
    console.error('SSE Error:', errorData);
});

// Handle connection errors
eventSource.onerror = (error) => {
    console.error('Connection error:', error);
    // Optionally reconnect or show error to user
};

// Close connection when done
// eventSource.close();
```

### React Example

```typescript
import { useEffect, useState } from 'react';

interface ShipmentEvent {
    id: string;
    event_type: string;
    description: string;
    timestamp: string;
    metadata?: any;
}

function useShipmentEvents(shipmentId: string) {
    const [events, setEvents] = useState<ShipmentEvent[]>([]);
    const [shipment, setShipment] = useState<any>(null);
    const [error, setError] = useState<string | null>(null);

    useEffect(() => {
        const eventSource = new EventSource(
            `http://localhost:8000/shipments/${shipmentId}/events`
        );

        eventSource.addEventListener('shipment', (event) => {
            const data = JSON.parse(event.data);
            setShipment(data);
        });

        eventSource.addEventListener('update', (event) => {
            const data = JSON.parse(event.data);
            setEvents(prev => [...prev, data]);
        });

        eventSource.addEventListener('status_change', (event) => {
            const data = JSON.parse(event.data);
            setShipment(prev => ({ ...prev, ...data }));
        });

        eventSource.addEventListener('error', (event) => {
            const data = JSON.parse(event.data);
            setError(data.error);
        });

        eventSource.onerror = () => {
            setError('Connection error');
            eventSource.close();
        };

        return () => {
            eventSource.close();
        };
    }, [shipmentId]);

    return { shipment, events, error };
}
```

## Testing

### Manual Testing with cURL

```bash
# Connect to SSE endpoint (will stream events)
curl -N http://localhost:8000/shipments/{shipment_id}/events
```

### Testing with Browser DevTools

1. Open browser console
2. Paste the JavaScript example above
3. Watch events stream in real-time
4. Create new events using the API to see them appear

### Testing the Broadcaster

1. Start the API server
2. Connect a client to the SSE endpoint
3. Create a new event for the shipment (via another API call)
4. Within 2 seconds, the event should appear in the SSE stream

## Benefits

1. **Real-time Updates** - Clients receive updates immediately without polling
2. **Efficient** - Only polls for shipments with active connections
3. **Scalable** - Uses asyncio queues for non-blocking event distribution
4. **Reliable** - Handles disconnections gracefully with automatic cleanup
5. **Standards-based** - Uses EventSource API (built into browsers)
6. **Low Overhead** - Keepalive messages prevent connection timeouts

## Performance Considerations

- **Memory Usage**: Each connection uses an asyncio.Queue (max 100 items)
- **CPU Usage**: Background task polls every 2 seconds (only for active shipments)
- **Network**: Long-lived HTTP connections (design consideration for load balancers)
- **Database**: Queries only run for shipments with active SSE connections

## Production Recommendations

1. **Use Redis Pub/Sub** - For multi-server deployments, replace polling with Redis Pub/Sub
2. **Rate Limiting** - Add rate limiting to prevent abuse
3. **Authentication** - Verify client authorization to view shipment events
4. **Load Balancer** - Configure for long-lived connections (disable timeouts)
5. **Monitoring** - Track active connection count and event broadcast rate
6. **Connection Limits** - Set max connections per shipment/user

## Troubleshooting

### Events Not Appearing

- Check that the EventBroadcaster is running (logs show "Event broadcaster started")
- Verify events are being created in Couchbase
- Check timestamps - events must be newer than last check time

### Connection Drops

- Check load balancer/proxy timeout settings
- Verify keepalive messages are being sent (every 30 seconds)
- Check network stability

### High CPU Usage

- Reduce poll interval if many inactive shipments are tracked
- Implement Redis Pub/Sub to eliminate polling

## Future Enhancements

1. **Redis Pub/Sub Integration** - Eliminate polling for true event-driven architecture
2. **WebSocket Support** - Add WebSocket option for bi-directional communication
3. **Event Filtering** - Allow clients to subscribe to specific event types
4. **Batch Updates** - Group multiple events into single message
5. **Connection Pooling** - Reuse connections for multiple shipments
6. **Metrics** - Add Prometheus metrics for monitoring
