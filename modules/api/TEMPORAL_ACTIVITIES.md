# Temporal Activities Documentation

## Overview

This document describes the Temporal activities created for the shipment workflow. Each activity represents a stage in the shipment journey from supplier pickup to final delivery.

## Location

Activities are located in: `modules/api/src/backend/temporal/activities.py`

## Activities

### 1. pickup_from_supplier
- **Duration**: 10 seconds
- **Description**: Picks up shipment from supplier location
- **Actions**:
  - Updates shipment status to `in_transit`
  - Sets location to supplier's location in China
  - Creates pickup event in Couchbase
  - Adds timeline entry

### 2. transit_to_port
- **Duration**: 20 seconds
- **Description**: Transports shipment to Shanghai Port
- **Actions**:
  - Updates location to "Shanghai Port, China"
  - Creates transit event
  - Adds timeline entry

### 3. departure_from_china
- **Duration**: 15 seconds
- **Description**: Shipment departs from China port
- **Actions**:
  - Updates location to "Departed Shanghai Port, China"
  - Creates departure event with vessel information
  - Adds timeline entry

### 4. in_transit_to_sweden
- **Duration**: 30 seconds
- **Description**: Shipment crosses international waters
- **Actions**:
  - Updates location to "En route to Sweden (International Waters)"
  - Creates transit event with progress indicator
  - Adds timeline entry

### 5. arrival_in_sweden
- **Duration**: 15 seconds
- **Description**: Shipment arrives at Swedish port
- **Actions**:
  - Updates location to "Gothenburg Port, Sweden"
  - Sets customs status to `pending`
  - Creates arrival event
  - Adds timeline entry

### 6. customs_processing
- **Duration**: 30 seconds
- **Description**: Processes shipment through customs with 50% chance of issue
- **Actions**:
  - **If issue occurs (50% chance)**:
    - Sets customs status to `hold`
    - Sets shipment status to `delayed`
    - Creates issue document with 3 resolution options:
      1. Expedited Processing ($500, 24 hours)
      2. Standard Resolution ($0, 3-5 days)
      3. Customs Broker ($350, 48 hours)
    - Updates shipment with `has_issues: true`
    - Creates customs_hold event
    - Returns issue_id
  - **If no issue (50% chance)**:
    - Sets customs status to `cleared`
    - Updates location to "Cleared Customs - Gothenburg Port, Sweden"
    - Creates customs_cleared event
  - Adds timeline entry

### 7. final_delivery
- **Duration**: 20 seconds
- **Description**: Delivers shipment to final destination
- **Actions**:
  - Updates shipment status to `delivered`
  - Sets location to destination address
  - Creates delivery event with signature
  - Adds timeline entry

## Common Functionality

All activities share these characteristics:

1. **Error Handling**: Try-catch blocks with logging
2. **Couchbase Integration**: 
   - Update shipment documents
   - Create event documents
3. **Timeline Tracking**: Add entries to shipment timeline
4. **Time Simulation**: Use `asyncio.sleep()` for realistic progression
5. **Return Format**: JSON-serializable dictionary with:
   - `status`: "success" or error
   - `stage`: Activity name
   - `location`: Current location
   - `timestamp`: ISO format timestamp
   - `message`: Human-readable status

## Usage Example

```python
from temporalio import activity
from backend.temporal.activities import pickup_from_supplier

# In a Temporal workflow
result = await workflow.execute_activity(
    pickup_from_supplier,
    args=[shipment_id],
    start_to_close_timeout=timedelta(seconds=60)
)
```

## Database Schema

### Shipment Updates
Each activity updates the shipment document with:
- `current_location`: String
- `status`: Enum (in_transit, customs, delivered, delayed)
- `customs_status`: Enum (pending, cleared, hold)
- `timeline`: List of TimelineEvent objects
- `has_issues`: Boolean (only in customs_processing)

### Event Creation
Each activity creates an event document with:
- `id`: UUID (auto-generated)
- `shipment_id`: UUID (foreign key)
- `event_type`: String (pickup, transit, departure, arrival, customs_hold, customs_cleared, delivery)
- `description`: Human-readable description
- `timestamp`: DateTime (auto-generated)
- `event_metadata`: JSON object with additional details

### Issue Creation (customs_processing only)
When an issue occurs, creates an issue document with:
- `id`: UUID (auto-generated)
- `shipment_id`: UUID (foreign key)
- `type`: IssueType.customs_hold
- `description`: Issue description
- `status`: IssueStatus.pending
- `resolution_options`: List of ResolutionOption objects
- `created_at`: DateTime (auto-generated)

## Integration with Event Broadcasting

All events created by activities are automatically picked up by the EventBroadcaster and sent to connected SSE clients for real-time updates.

## Dependencies

- `temporalio`: Temporal SDK for Python
- `backend.db.couchbase`: Repository layer
- `backend.models`: Data models
- `backend.utils.log`: Logging utilities
- `asyncio`: Async sleep simulation
- `random`: Issue injection randomization
