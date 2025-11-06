# Temporal Workflow Implementation

This document describes the implementation of the Temporal workflow for shipment tracking.

## Overview

The shipment tracking workflow (`ShipmentTrackingWorkflow`) orchestrates the end-to-end lifecycle of a shipment through seven sequential stages, with built-in pause/resume capabilities for handling customs issues.

## Architecture

### Components

1. **Workflow** (`backend/workflows/shipment_tracking.py`)
   - Main orchestration logic
   - Executes activities sequentially
   - Handles pause/resume signals
   - Manages issue detection and resolution

2. **Activities** (`backend/temporal/activities.py`)
   - Seven activities corresponding to shipment stages
   - Each activity updates shipment status and creates events
   - `customs_processing` has 50% chance to inject an issue

3. **Client** (`backend/temporal/client.py`)
   - Wrapper for Temporal client connection
   - Provides methods for workflow management
   - Health check functionality

4. **Worker** (`backend/temporal/worker.py`)
   - Registers workflows and activities
   - Processes workflow executions in background
   - Graceful startup/shutdown

## Workflow Stages

The workflow executes the following activities in sequence:

1. **Pickup from Supplier** (10s simulated time)
   - Picks up shipment from supplier location in China
   - Updates location and timeline

2. **Transit to Port** (20s simulated time)
   - Transports shipment to Shanghai Port
   - Updates location and timeline

3. **Departure from China** (15s simulated time)
   - Departs from Shanghai Port
   - Records vessel information

4. **In Transit to Sweden** (30s simulated time)
   - Crossing international waters
   - Progress tracking

5. **Arrival in Sweden** (15s simulated time)
   - Arrives at Gothenburg Port
   - Sets customs status to pending

6. **Customs Processing** (30s simulated time) **[Critical Stage]**
   - Processes through customs
   - 50% chance to generate customs hold issue
   - **If issue detected:**
     - Workflow automatically pauses
     - Waits for `resume_workflow` signal with `issue_resolved=True`
     - Maximum wait time: 7 days
   - **If no issue:**
     - Continues to next stage immediately

7. **Final Delivery** (20s simulated time)
   - Delivers to final destination
   - Marks shipment as completed

## Workflow Features

### Signals

The workflow supports two signals for external control:

#### `pause_workflow()`
- Manually pause the workflow at any stage
- Useful for manual intervention or debugging
- Workflow waits up to 30 days for resume signal

#### `resume_workflow(issue_resolved: bool = False)`
- Resume a paused workflow
- `issue_resolved=True` signals that a customs issue has been resolved
- Workflow continues from the paused stage

### Queries

The workflow exposes three queries for status inspection:

#### `get_current_stage() -> str`
- Returns the current stage name
- Possible values: initialized, pickup_from_supplier, transit_to_port, etc.

#### `is_paused() -> bool`
- Check if workflow is currently paused
- Returns True/False

#### `is_completed() -> bool`
- Check if workflow has completed
- Returns True/False

### Retry Policies

#### Standard Activities
- **Timeout:** 5 minutes
- **Initial Interval:** 1 second
- **Maximum Interval:** 30 seconds
- **Maximum Attempts:** 3
- **Backoff Coefficient:** 2.0

#### Customs Processing
- **Timeout:** 10 minutes (extended)
- **Initial Interval:** 2 seconds
- **Maximum Interval:** 1 minute
- **Maximum Attempts:** 3
- **Backoff Coefficient:** 2.0

## Configuration

The workflow system is configured via environment variables:

```bash
# Temporal Server Connection
TEMPORAL_HOST=localhost:7233       # Default: localhost:7233
TEMPORAL_NAMESPACE=default          # Default: default
TEMPORAL_TASK_QUEUE=shipment-tracking  # Default: shipment-tracking
```

## Integration

### Starting a Workflow

Workflows are automatically started when a shipment is created via the API:

```python
POST /shipments

# The API creates a shipment and starts the workflow with ID:
workflow_id = f"shipment-{shipment_id}"
```

### Signaling a Workflow

To resolve a customs issue and resume the workflow:

```python
# Get workflow handle
handle = temporal_client.get_workflow_handle(f"shipment-{shipment_id}")

# Send resume signal
await handle.signal("resume_workflow", issue_resolved=True)
```

### Querying Workflow Status

```python
# Get workflow handle
handle = temporal_client.get_workflow_handle(f"shipment-{shipment_id}")

# Query current stage
current_stage = await handle.query("get_current_stage")

# Check if paused
is_paused = await handle.query("is_paused")

# Check if completed
is_completed = await handle.query("is_completed")
```

## Worker Registration

The Temporal worker is automatically started with the FastAPI application:

### Registered Workflows
- `ShipmentTrackingWorkflow`

### Registered Activities
- `pickup_from_supplier`
- `transit_to_port`
- `departure_from_china`
- `in_transit_to_sweden`
- `arrival_in_sweden`
- `customs_processing`
- `final_delivery`

### Task Queue
- `shipment-tracking` (configurable via `TEMPORAL_TASK_QUEUE`)

## Error Handling

### Activity Failures
- Activities automatically retry based on retry policy
- After max attempts, workflow fails with error details
- Failed workflows can be inspected via Temporal UI

### Workflow Failures
- All exceptions are caught and logged
- Workflow result includes error information
- Status set to "failed" with error message

### Timeout Handling
- Issue resolution has 7-day timeout
- Workflow pause has 30-day timeout
- After timeout, workflow throws `TimeoutError`

## Monitoring

### Logs
All workflow and activity executions are logged:
- Workflow start/completion
- Each stage transition
- Issue detection
- Pause/resume events
- Error conditions

### Temporal UI
Access the Temporal UI at `http://localhost:8233` to:
- View workflow execution history
- Inspect workflow state
- See activity results
- Debug failures
- Manually signal workflows

## Testing the Workflow

### 1. Start Services
```bash
# Ensure Temporal server is running
# Ensure Couchbase is running
# Start the API (which starts the worker)
cd modules/api
./bin/run
```

### 2. Create a Shipment
```bash
curl -X POST http://localhost:8000/shipments \
  -H "Content-Type: application/json" \
  -d '{
    "tracking_number": "TEST123",
    "supplier": {
      "name": "Test Supplier",
      "location": "Shanghai"
    },
    "destination": {
      "address": "123 Test St",
      "city": "Stockholm",
      "country": "Sweden",
      "postal_code": "12345"
    },
    "current_location": "Shanghai, China"
  }'
```

### 3. Monitor Progress
```bash
# Get shipment status
curl http://localhost:8000/shipments/{shipment_id}

# Watch real-time events via SSE
# Open in browser or use EventSource in JavaScript
http://localhost:8000/shipments/{shipment_id}/events
```

### 4. Handle Customs Issue (if generated)
```bash
# List issues for the shipment
curl http://localhost:8000/issues?shipment_id={shipment_id}

# Resolve the issue
curl -X POST http://localhost:8000/issues/{issue_id}/resolve \
  -H "Content-Type: application/json" \
  -d '{
    "resolution_option_id": "expedite",
    "notes": "Paid for expedited processing"
  }'
```

## Troubleshooting

### Worker Not Starting
- Check Temporal server is accessible
- Verify `TEMPORAL_HOST` environment variable
- Check logs for connection errors

### Workflow Not Executing
- Verify worker is running: Check logs for "Temporal worker started successfully"
- Check task queue matches: Default is `shipment-tracking`
- Verify workflow is registered: Check worker logs

### Activities Failing
- Check Couchbase connection
- Verify shipment exists in database
- Check activity logs for specific errors

### Workflow Stuck
- Query workflow status: `get_current_stage`, `is_paused`
- Check Temporal UI for workflow state
- Verify signal was sent correctly if paused

## Best Practices

1. **Always use workflow.logger** instead of direct logging in workflows
2. **Never use asyncio.sleep()** in workflows - use workflow.sleep() instead
3. **Keep activity timeouts reasonable** - activities should be idempotent
4. **Use signals for external events** - don't poll from within workflows
5. **Monitor workflow executions** via Temporal UI
6. **Handle timeouts gracefully** - especially for long-running waits

## Issue Resolution Workflow

### Overview

The `IssueResolutionWorkflow` handles customs issues that occur during shipment processing. It presents resolution options to humans, waits for a decision (with timeout), and applies the selected resolution.

### Resolution Options

When an issue is created during customs processing, the workflow presents 3 options:

1. **Express Customs Processing** (€500)
   - Expedited customs review
   - 10 seconds processing time (simulated)
   - Estimated time: 24 hours

2. **Standard Resolution** (Free)
   - Standard customs procedures
   - 30 seconds processing time (simulated)
   - Estimated time: 3-5 business days

3. **Cancel and Order from EU** (Free)
   - Cancel shipment and order replacement from EU
   - 5 seconds processing time (simulated)
   - Immediate cancellation

### Workflow Flow

1. **Define Options** - Create resolution options with costs and timelines
2. **Wait for Decision** - Wait up to 5 minutes for human decision
3. **Timeout Handling** - If no decision, trigger escalation workflow
4. **Apply Resolution** - Execute the selected option
5. **Notify Shipment** - Send resume signal to shipment workflow

### Escalation Workflow

If no decision is made within 5 minutes, the `IssueEscalationWorkflow` is triggered:

1. **Log Escalation** - Record escalation event
2. **Notify Stakeholders** - Alert supervisors/managers
3. **Apply Default** - Use standard resolution (30s processing)
4. **Resume Shipment** - Signal shipment workflow to continue

### Integration

#### Automatic Start

The issue resolution workflow is automatically started when an issue is created:

```python
# In customs_processing activity
workflow_id = f"issue-resolution-{issue_id}"
await temporal_client.start_workflow(
    "IssueResolutionWorkflow",
    args=[issue_id, shipment_id],
    id=workflow_id,
    task_queue="shipment-tracking"
)
```

#### Human Decision

Users submit decisions via the API:

```bash
POST /issues/{issue_id}/resolve
{
  "selected_option": "express"
}
```

This signals the workflow:

```python
handle = temporal_client.get_workflow_handle(f"issue-resolution-{issue_id}")
await handle.signal("submit_resolution", option_id="express", notes=None)
```

### Queries

The issue resolution workflow exposes queries:

- `get_current_stage()` - Returns current stage
- `is_awaiting_decision()` - Check if waiting for decision
- `get_selected_option()` - Get selected option ID

## Future Enhancements

Possible improvements to consider:

1. **Child Workflows** - Break down complex stages into child workflows
2. **Parallel Execution** - Run independent activities in parallel where possible
3. **Dynamic Activities** - Support configurable shipment routes
4. **Advanced Retry** - Custom retry logic based on error types
5. **Saga Pattern** - Implement compensation for failed activities
6. **Workflow Versioning** - Support multiple workflow versions simultaneously
7. **Multi-Level Escalation** - Escalate through multiple tiers based on timeout/priority
8. **Notification Activities** - Dedicated activities for email/SMS notifications
9. **Cost Tracking** - Track resolution costs and generate reports
10. **Dynamic Timeout** - Adjust timeout based on issue severity/priority
