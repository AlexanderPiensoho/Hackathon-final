# Workflow Status & Human Intervention Implementation

## Overview
This document describes the implementation of real-time workflow status tracking on the frontend and the human-in-the-loop failure handling system that escalates failed workflows to human intervention after 3 retry attempts.

## Key Features Implemented

### 1. **Retry Logic with Human Fallback**
- Workflows now attempt to retry failed activities up to 3 times
- After 3 failed attempts, instead of failing the workflow, it creates a human intervention issue
- The workflow pauses and waits for human resolution before continuing

### 2. **Real-time Workflow Status Updates**
- Each workflow stage emits status events (running, retrying, completed, failed, needs_human_intervention)
- Status updates are broadcast via SSE to the frontend in real-time
- Frontend displays a visual workflow progress tracker with live updates

### 3. **Human Intervention Options**
All human intervention issues include these resolution options:
- **Call Supplier** - Contact the supplier directly to resolve the issue at source (Free, 2-4 hours)
- **Call Customs** - Contact customs authorities to expedite/clarify shipment (Free, 1-3 business days)  
- **Auto-pay Extra Fees** - Automatically pay additional fees to resolve delays ($750, 24 hours)
- **Manual Resolution** - Manually investigate and resolve through custom actions (Free, Variable time)

## Backend Changes

### Modified Files

#### 1. `modules/api/src/backend/workflows/shipment_tracking.py`
**Changes:**
- Added `_retry_counts` dictionary to track retry attempts per stage
- Created `_execute_activity_with_human_fallback()` method that:
  - Tracks retry attempts (up to 3)
  - Emits status events for each retry attempt
  - Escalates to human intervention after max retries
  - Creates human intervention issues with resolution options
  - Pauses workflow until human resolves the issue
  - Resumes workflow after resolution
- Added workflow status emission at each stage transition
- Integrated status tracking for all workflow stages

**Key Logic:**
```python
async def _execute_activity_with_human_fallback(
    self,
    activity_fn,
    stage_name: str,
    shipment_id: str,
    activity_options: Dict[str, Any]
) -> Optional[Dict[str, Any]]:
    # Try up to 3 times
    # After 3 failures, create human intervention issue
    # Pause workflow and wait for resolution
    # Resume after human fixes the issue
```

#### 2. `modules/api/src/backend/temporal/activities.py`
**New Activities Added:**

- **`emit_workflow_status()`** - Emits workflow status updates via SSE
  - Creates events in Couchbase
  - Broadcasts to frontend via SSE
  - Includes stage, status, retry count, and workflow type

- **`create_human_intervention_issue()`** - Creates human intervention issues
  - Creates issue with 4 resolution options (call supplier, call customs, autopay extra, manual)
  - Updates shipment status to delayed
  - Broadcasts escalation event via SSE
  - Starts IssueResolutionWorkflow automatically

**Resolution Options Structure:**
```python
ResolutionOption(
    id="call_supplier",
    title="Call Supplier",
    description="Contact the supplier directly to resolve the issue at the source",
    cost=0.0,
    estimated_time="2-4 hours"
),
ResolutionOption(
    id="call_customs",
    title="Call Customs",
    description="Contact customs authorities to expedite or clarify the shipment status",
    cost=0.0,
    estimated_time="1-3 business days"
),
ResolutionOption(
    id="autopay_extra",
    title="Auto-pay Extra Fees",
    description="Automatically pay additional fees or charges to resolve delays",
    cost=750.0,
    estimated_time="24 hours"
),
ResolutionOption(
    id="manual_resolution",
    title="Manual Resolution",
    description="Manually investigate and resolve the issue through custom actions",
    cost=0.0,
    estimated_time="Variable"
)
```

## Frontend Changes

### Modified Files

#### 1. `modules/frontend/app/types/index.ts`
**New Type Added:**
```typescript
export interface WorkflowStatus {
  stage: string;
  status: "running" | "retrying" | "completed" | "failed" | "needs_human_intervention";
  retry_count: number;
  workflow_type: string;
}
```

#### 2. `modules/frontend/app/components/WorkflowStatusCard.tsx` (NEW)
**Features:**
- Visual progress bar showing workflow completion percentage
- Stage-by-stage breakdown with icons showing status
- Real-time status updates (running, retrying, completed, failed, needs intervention)
- Retry count display when retrying
- Special alerts for retry attempts and human intervention requirements
- Animated icons for active stages (spinning loader, pulsing retry icon)
- Color-coded stages (green for completed, blue for running, yellow for retrying, orange for intervention needed)

**Visual Elements:**
- ✅ Completed stages (green checkmark)
- 🔵 Running stage (blue spinning loader)
- 🔄 Retrying stage (yellow pulsing refresh icon)
- ⚠️ Needs intervention (orange pulsing warning triangle)
- ⭕ Pending stages (gray circle)

#### 3. `modules/frontend/app/pages/ShipmentDetail.tsx`
**Changes:**
- Added `workflowStatus` state to track current workflow status
- Enhanced SSE event handler to process `workflow_status` events
- Added handler for `workflow_escalated` events
- Integrated `WorkflowStatusCard` component into the page
- Display workflow status card above the shipment timeline when active

**Event Handling:**
```typescript
if (event.event_type === "workflow_status") {
  setWorkflowStatus({
    stage: event.metadata.stage,
    status: event.metadata.status,
    retry_count: event.metadata.retry_count,
    workflow_type: event.metadata.workflow_type,
  });
}
```

## Workflow Stages Tracked

The system tracks these workflow stages:
1. **pickup_from_supplier** - Pickup from Supplier
2. **transit_to_port** - Transit to Port
3. **departure_from_china** - Departure from China
4. **in_transit_to_sweden** - In Transit to Sweden
5. **arrival_in_sweden** - Arrival in Sweden
6. **customs_processing** - Customs Processing
7. **final_delivery** - Final Delivery
8. **completed** - Completed

## Status Types

Each stage can have one of these statuses:
- **running** - Stage is currently executing
- **retrying** - Stage failed and is being retried (shows attempt count)
- **completed** - Stage completed successfully
- **failed** - Stage failed (should transition to needs_human_intervention)
- **needs_human_intervention** - Stage failed after 3 retries, human action required

## Event Flow

### Normal Flow:
1. Workflow starts → emit "running" status
2. Activity executes → emit "completed" status
3. Move to next stage → repeat

### Retry Flow:
1. Activity fails → emit "retrying" status with retry count
2. Wait and retry (up to 3 times)
3. If succeeds → emit "completed" status
4. If fails again → increment retry count and repeat

### Human Intervention Flow:
1. Activity fails 3 times
2. Emit "needs_human_intervention" status
3. Create human intervention issue with 4 resolution options
4. Broadcast "workflow_escalated" event via SSE
5. Pause workflow and wait for signal
6. Human selects resolution option
7. Issue resolution workflow processes the resolution
8. Send resume signal to main workflow
9. Workflow attempts activity one more time
10. Continue or fail permanently

## UI/UX Features

### Real-time Updates
- Workflow status card updates live as the workflow progresses
- Toast notifications for important events (retries, escalations)
- Visual progress bar shows completion percentage
- Stage icons animate to indicate activity (spinning, pulsing)

### Alert System
- **Yellow Alert** - Appears during retry attempts, shows "Retry X/3"
- **Orange Alert** - Appears when human intervention is required
- **Toast Notifications** - Show for all workflow events

### Issue Resolution
- Human intervention issues automatically display in IssueResolutionDialog
- Shows all 4 resolution options with costs and time estimates
- Selection triggers issue resolution workflow
- Workflow resumes automatically after resolution

## Testing Recommendations

### Test Scenarios:

1. **Normal Workflow Execution**
   - Create a shipment
   - Watch workflow progress through all stages
   - Verify status card updates in real-time
   - Confirm all stages complete successfully

2. **Retry Behavior** (requires code modification to force failures)
   - Modify an activity to fail on first attempt
   - Verify "retrying" status appears
   - Confirm retry count increments (1/3, 2/3, 3/3)
   - Verify activity succeeds on retry

3. **Human Intervention**
   - Modify an activity to always fail
   - Watch workflow retry 3 times
   - Verify "needs_human_intervention" status appears
   - Confirm issue dialog opens with 4 options:
     * Call Supplier
     * Call Customs
     * Auto-pay Extra Fees ($750)
     * Manual Resolution
   - Select a resolution option
   - Verify workflow resumes

4. **SSE Real-time Updates**
   - Open shipment detail page
   - Start a workflow
   - Verify workflow status card appears
   - Confirm status updates without page refresh
   - Check toast notifications appear for events

5. **Multiple Shipments**
   - Create multiple shipments
   - Start workflows for each
   - Verify each tracks independently
   - Confirm SSE only shows updates for viewed shipment

## Benefits

### For Operations Team:
- **Visibility** - See exactly where workflows are in real-time
- **Proactive** - Get alerted immediately when intervention is needed
- **Flexible** - Multiple resolution options for different scenarios
- **Audit Trail** - All events logged in Couchbase

### For End Users:
- **Transparency** - Visual progress tracking
- **Real-time** - Live updates without refreshing
- **Informative** - Clear status indicators and alerts

### For System:
- **Resilience** - Workflows don't fail permanently
- **Automation** - Most issues resolved automatically
- **Escalation** - Human intervention only when necessary
- **Recovery** - Workflows can resume after fixes

## Configuration

### Retry Policy
- Initial interval: 1 second
- Maximum interval: 30 seconds  
- Maximum attempts: 3
- Backoff coefficient: 2.0

### Timeout Settings
- Activity timeout: 5 minutes (standard)
- Customs processing timeout: 10 minutes (extended)
- Human intervention wait: 7 days (maximum)

### SSE Configuration
- Auto-reconnect: Enabled
- Max reconnect attempts: 5
- Event buffering: Client-side

## Future Enhancements

Potential improvements:
- Add manual workflow pause/resume controls
- Implement workflow history view
- Add retry configuration per activity type
- Create workflow performance analytics
- Add webhook notifications for escalations
- Implement SLA tracking and alerts
- Add batch resolution for multiple issues
