# Real-Time Functionality Implementation

This document describes the real-time functionality added to the frontend application for live shipment tracking and issue notifications.

## Overview

The implementation adds three main real-time features:
1. **SSE Connection Hook** - Custom React hook for managing Server-Sent Events
2. **Dashboard Auto-Refresh** - Polling with issue notifications
3. **Shipment Detail Live Updates** - Real-time event stream with automatic UI updates

## 1. useSSE Hook (`app/hooks/useSSE.ts`)

A comprehensive custom React hook for managing SSE connections with automatic reconnection and error handling.

### Features

- **Automatic Connection Management** - Connects on mount, disconnects on unmount
- **Reconnection Strategy** - Automatically attempts to reconnect on disconnect (configurable)
- **Event Buffering** - Maintains last 100 events to prevent memory issues
- **Multiple Event Types** - Handles `shipment`, `update`, and `status_change` events
- **Type-Safe** - Full TypeScript support with proper types
- **Error Handling** - Comprehensive error handling with callbacks

### API

```typescript
const { 
  events,           // Array of received events
  status,           // Connection status: 'connecting' | 'connected' | 'disconnected' | 'error'
  isConnected,      // Boolean: true if connected
  error,            // Last error if any
  reconnect,        // Manual reconnect function
  disconnect,       // Manual disconnect function
  clearEvents       // Clear all events
} = useSSE(shipmentId, {
  onEvent: (event) => {},           // Callback for new events
  onShipmentData: (data) => {},     // Callback for initial shipment data
  onStatusChange: (status) => {},   // Callback for status changes
  onError: (error) => {},           // Callback for errors
  autoReconnect: true,              // Auto-reconnect on disconnect
  maxReconnectAttempts: 5,          // Max reconnection attempts
  reconnectDelay: 3000,             // Delay between reconnections (ms)
});
```

### Usage Example

```typescript
const { events, isConnected } = useSSE("shipment-123", {
  onEvent: (event) => {
    if (event.event_type === "status_change") {
      refetchShipmentData();
    }
  },
  autoReconnect: true,
});
```

## 2. Dashboard Real-Time Updates

The Dashboard component now includes:

### Polling Strategy

- **Stats Polling** - Fetches dashboard stats every 5 seconds
- **Shipments Polling** - Fetches shipment list every 3 seconds based on active filter
- **React Query Integration** - Uses `refetchInterval` for automatic updates

### Issue Notifications

```typescript
// Monitors pending issues count
useEffect(() => {
  if (stats?.pending_issues !== undefined) {
    if (
      previousPendingIssuesRef.current !== null &&
      stats.pending_issues > previousPendingIssuesRef.current
    ) {
      const newIssuesCount = stats.pending_issues - previousPendingIssuesRef.current;
      toast.error("New Issue Detected!", {
        description: `${newIssuesCount} ${newIssuesCount === 1 ? "issue" : "issues"} requiring attention`,
        icon: <AlertTriangle className="h-5 w-5" />,
        action: {
          label: "View Issues",
          onClick: () => setActiveFilter("issues"),
        },
      });
    }
    previousPendingIssuesRef.current = stats.pending_issues;
  }
}, [stats?.pending_issues]);
```

**Features:**
- Detects when new issues appear (count increases)
- Shows toast notification with issue count
- Provides "View Issues" action to switch to issues tab
- Prevents duplicate notifications on initial load

## 3. Shipment Detail Real-Time Updates

The ShipmentDetail page uses the useSSE hook for live updates:

### SSE Integration

```typescript
const { events, isConnected, status, error: sseError } = useSSE(id!, {
  onEvent: (event: Event) => {
    // Handle different event types
    if (event.event_type === "status_change") {
      refetchShipment();
      toast.info("Status Updated", {
        description: event.description,
      });
    } else if (event.event_type === "issue_created") {
      refetchIssues();
      toast.error("New Issue Detected", {
        description: event.description,
      });
    } else if (event.event_type === "location_update") {
      refetchShipment();
      toast.info("Location Updated", {
        description: event.description,
      });
    }
  },
  onShipmentData: (data) => {
    // Update query cache with SSE data
    queryClient.setQueryData(["shipment", id], (oldData: Shipment | undefined) => {
      if (!oldData) return oldData;
      return {
        ...oldData,
        status: data.status,
        customs_status: data.customs_status,
        current_location: data.current_location,
        has_issues: data.has_issues,
        timeline: data.timeline,
      };
    });
  },
  autoReconnect: true,
  maxReconnectAttempts: 5,
});
```

### Automatic UI Updates

1. **Timeline Updates** - When `status_change` events occur, the shipment data is refetched and the timeline is automatically updated
2. **Issue Detection** - When `issue_created` events occur:
   - Issues are refetched
   - Toast notification is shown
   - IssueResolutionDialog automatically opens (via existing useEffect)
3. **Location Updates** - When `location_update` events occur, the current location is updated
4. **Cache Synchronization** - SSE data is used to update React Query cache for instant UI updates

### Issue Resolution Flow

1. User clicks resolve option in dialog
2. API call is made to resolve the issue
3. `refetchShipment()` and `refetchIssues()` are called
4. UI updates with resolved status
5. If more issues exist, next issue is shown

## 4. EventStream Component

The EventStream component has been refactored to use the useSSE hook:

**Before:** Manual EventSource management with state
**After:** Clean hook-based implementation

```typescript
export function EventStream({ shipmentId, onNewEvent }: EventStreamProps) {
  const scrollAreaRef = useRef<HTMLDivElement>(null);

  const { events, isConnected, status, error: sseError } = useSSE(shipmentId, {
    onEvent: onNewEvent,
    autoReconnect: true,
  });

  // Auto-scroll to top when new events arrive
  useEffect(() => {
    if (scrollAreaRef.current) {
      scrollAreaRef.current.scrollTop = 0;
    }
  }, [events]);

  // ... render logic
}
```

**Benefits:**
- Cleaner code (removed ~100 lines)
- Better error handling
- Automatic reconnection
- Consistent with other components

## Event Types

The system handles the following SSE event types:

1. **`shipment`** - Initial shipment data when connection opens
2. **`update`** - Real-time event updates (location, status, etc.)
3. **`status_change`** - Shipment status changes

## Data Flow

```
Backend Workflow → Event Broadcaster → SSE Endpoint
                                           ↓
                                      useSSE Hook
                                           ↓
                            ┌──────────────┴──────────────┐
                            ↓                             ↓
                    ShipmentDetail                 EventStream
                    (refetch data)              (display events)
                            ↓
                      React Query Cache
                            ↓
                    UI Components Update
```

## Best Practices

1. **Always use useSSE hook** - Don't create raw EventSource connections
2. **Handle all event types** - Implement callbacks for `status_change`, `issue_created`, etc.
3. **Refetch on important events** - Call `refetch()` when data changes
4. **Update query cache** - Use `queryClient.setQueryData()` for instant updates
5. **Show user feedback** - Use toast notifications for important events
6. **Clean up connections** - useSSE handles this automatically

## Error Handling

The implementation includes comprehensive error handling:

1. **Connection Errors** - Automatic reconnection with exponential backoff
2. **Parse Errors** - Logged to console, doesn't break the connection
3. **Network Errors** - Reconnection attempts with max limit
4. **User Feedback** - Error states displayed in UI

## Performance Considerations

1. **Event Buffer Limit** - Only keeps last 100 events to prevent memory leaks
2. **Polling Intervals** - Balanced for real-time feel without overwhelming server
3. **Selective Refetching** - Only refetch data when necessary
4. **Connection Pooling** - One SSE connection per shipment detail page

## Testing Checklist

- [ ] Dashboard polls and updates automatically
- [ ] New issue notification appears when issue count increases
- [ ] "View Issues" action in notification works
- [ ] ShipmentDetail connects with SSE on load
- [ ] Events appear in EventStream in real-time
- [ ] Timeline updates when status changes
- [ ] IssueResolutionDialog appears automatically for new issues
- [ ] Issue resolution refreshes data
- [ ] SSE reconnects automatically on disconnect
- [ ] Error states are displayed properly
- [ ] Connection status indicator shows correct state

## Future Enhancements

Potential improvements:
- WebSocket support for bidirectional communication
- Event filtering/search in EventStream
- Export events functionality
- Sound notifications for critical events
- Mobile push notifications integration
- Event aggregation for high-frequency updates
