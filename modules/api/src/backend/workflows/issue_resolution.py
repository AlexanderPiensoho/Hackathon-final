"""
Temporal workflow for issue resolution.
Handles customs issues with human decision points and timeout handling.
"""

from datetime import timedelta
from typing import Dict, Any, Optional
from temporalio import workflow
from temporalio.common import RetryPolicy
from temporalio.exceptions import TimeoutError as TemporalTimeoutError

# Import activities with type safety
with workflow.unsafe.imports_passed_through():
    from backend.utils.log import get_logger

logger = get_logger(__name__)


@workflow.defn
class IssueResolutionWorkflow:
    """
    Workflow that manages the resolution of shipment issues.
    
    The workflow presents resolution options to humans, waits for a decision,
    and applies the selected resolution. If no decision is made within the
    timeout period, an escalation workflow is triggered.
    
    Signals:
    - submit_resolution: Receive human decision on issue resolution
    """
    
    def __init__(self) -> None:
        """Initialize workflow state."""
        self._resolution_received = False
        self._selected_option_id: Optional[str] = None
        self._resolution_notes: Optional[str] = None
        self._current_stage = "initialized"
        
    @workflow.run
    async def run(self, issue_id: str, shipment_id: str) -> Dict[str, Any]:
        """
        Execute the issue resolution workflow.
        
        Args:
            issue_id: The unique identifier for the issue
            shipment_id: The shipment associated with this issue
            
        Returns:
            Dictionary containing resolution results and status
        """
        workflow.logger.info(
            f"Starting issue resolution workflow for issue: {issue_id}, "
            f"shipment: {shipment_id}"
        )
        
        result = {
            "issue_id": issue_id,
            "shipment_id": shipment_id,
            "resolution_options": [],
            "selected_option": None,
            "status": "pending",
            "escalated": False
        }
        
        try:
            # Stage 1: Define resolution options
            workflow.logger.info(f"Defining resolution options for issue {issue_id}")
            self._current_stage = "defining_options"
            
            resolution_options = [
                {
                    "id": "pay_extra",
                    "title": "Pay Extra for Faster Handling",
                    "description": "Pay additional fees for expedited customs processing and faster resolution",
                    "cost": 500.0,
                    "currency": "EUR",
                    "estimated_time": "24 hours",
                    "processing_delay_seconds": 10  # Simulated processing time
                },
                {
                    "id": "wait_customs",
                    "title": "Wait for Customs to Handle",
                    "description": "Allow customs to process the issue through standard procedures",
                    "cost": 0.0,
                    "currency": "EUR",
                    "estimated_time": "5-7 business days",
                    "processing_delay_seconds": 30  # Simulated processing time
                },
                {
                    "id": "call_customs",
                    "title": "Call Customs",
                    "description": "Contact customs authorities directly to resolve the issue",
                    "cost": 0.0,
                    "currency": "EUR",
                    "estimated_time": "1-3 business days",
                    "processing_delay_seconds": 15  # Simulated processing time
                }
            ]
            
            result["resolution_options"] = resolution_options
            workflow.logger.info(
                f"Defined {len(resolution_options)} resolution options for issue {issue_id}"
            )
            
            # Stage 2: Wait for human decision
            workflow.logger.info(
                f"Waiting for human decision on issue {issue_id} (5 minute timeout)"
            )
            self._current_stage = "awaiting_decision"
            
            try:
                # Wait for resolution signal with 5-minute timeout
                await workflow.wait_condition(
                    lambda: self._resolution_received,
                    timeout=timedelta(minutes=5)
                )
                
                workflow.logger.info(
                    f"Resolution received for issue {issue_id}: {self._selected_option_id}"
                )
                
            except TemporalTimeoutError:
                # Timeout occurred - trigger escalation
                workflow.logger.warning(
                    f"Timeout waiting for decision on issue {issue_id}. "
                    f"Triggering escalation workflow."
                )
                
                self._current_stage = "escalating"
                result["status"] = "escalated"
                result["escalated"] = True
                
                # Start escalation workflow as a child workflow
                await workflow.execute_child_workflow(
                    "IssueEscalationWorkflow",
                    args=[issue_id, shipment_id],
                    id=f"escalation-{issue_id}",
                    task_queue="shipment-tracking",
                )
                
                workflow.logger.info(f"Escalation workflow started for issue {issue_id}")
                
                # Return early - escalation workflow will handle the issue
                return result
            
            # Stage 3: Apply selected resolution
            workflow.logger.info(
                f"Applying resolution '{self._selected_option_id}' for issue {issue_id}"
            )
            self._current_stage = "applying_resolution"
            
            # Find the selected option
            selected_option = next(
                (opt for opt in resolution_options if opt["id"] == self._selected_option_id),
                None
            )
            
            if not selected_option:
                raise ValueError(f"Invalid resolution option: {self._selected_option_id}")
            
            result["selected_option"] = selected_option
            
            # Simulate processing delay for the selected option
            processing_delay = selected_option["processing_delay_seconds"]
            workflow.logger.info(
                f"Processing resolution (simulated delay: {processing_delay}s)"
            )
            await workflow.sleep(processing_delay)
            
            # Stage 4: Update issue status and notify shipment workflow
            workflow.logger.info(f"Resolution applied successfully for issue {issue_id}")
            self._current_stage = "notifying_shipment"
            
            # Send signal to shipment tracking workflow to resume
            shipment_workflow_id = f"shipment-{shipment_id}"
            
            try:
                shipment_handle = workflow.get_external_workflow_handle(
                    shipment_workflow_id
                )
                
                await shipment_handle.signal("resume_workflow", issue_resolved=True)
                
                workflow.logger.info(
                    f"Sent resume signal to shipment workflow {shipment_workflow_id}"
                )
                
            except Exception as e:
                workflow.logger.error(
                    f"Failed to signal shipment workflow {shipment_workflow_id}: {e}"
                )
                # Continue anyway - issue is resolved even if signal fails
            
            # Mark as completed
            self._current_stage = "completed"
            result["status"] = "resolved"
            result["resolution_notes"] = self._resolution_notes
            
            workflow.logger.info(
                f"Issue resolution workflow completed for issue {issue_id}"
            )
            
            return result
            
        except Exception as e:
            workflow.logger.error(
                f"Error in issue resolution workflow for issue {issue_id}: {str(e)}"
            )
            result["status"] = "failed"
            result["error"] = str(e)
            raise
    
    @workflow.signal
    async def submit_resolution(
        self,
        option_id: str,
        notes: Optional[str] = None
    ) -> None:
        """
        Signal to submit a resolution decision from a human.
        
        Args:
            option_id: The ID of the selected resolution option
            notes: Optional notes about the resolution decision
        """
        workflow.logger.info(
            f"Received resolution submission at stage: {self._current_stage}, "
            f"option: {option_id}"
        )
        
        self._selected_option_id = option_id
        self._resolution_notes = notes
        self._resolution_received = True
    
    @workflow.query
    def get_current_stage(self) -> str:
        """
        Query to get the current stage of the workflow.
        
        Returns:
            The current stage name
        """
        return self._current_stage
    
    @workflow.query
    def is_awaiting_decision(self) -> bool:
        """
        Query to check if the workflow is waiting for a decision.
        
        Returns:
            True if waiting for decision, False otherwise
        """
        return self._current_stage == "awaiting_decision" and not self._resolution_received
    
    @workflow.query
    def get_selected_option(self) -> Optional[str]:
        """
        Query to get the selected resolution option.
        
        Returns:
            The selected option ID or None if not yet selected
        """
        return self._selected_option_id


@workflow.defn
class IssueEscalationWorkflow:
    """
    Workflow that handles escalation when no decision is made within timeout.
    
    This workflow can implement various escalation strategies such as:
    - Notifying supervisors/managers
    - Applying default resolution
    - Creating escalation tickets
    """
    
    def __init__(self) -> None:
        """Initialize escalation workflow state."""
        self._current_stage = "initialized"
    
    @workflow.run
    async def run(self, issue_id: str, shipment_id: str) -> Dict[str, Any]:
        """
        Execute the escalation workflow.
        
        Args:
            issue_id: The issue that needs escalation
            shipment_id: The associated shipment
            
        Returns:
            Escalation results
        """
        workflow.logger.info(
            f"Starting escalation workflow for issue: {issue_id}, "
            f"shipment: {shipment_id}"
        )
        
        result = {
            "issue_id": issue_id,
            "shipment_id": shipment_id,
            "escalation_actions": [],
            "status": "escalated"
        }
        
        try:
            # Stage 1: Log escalation
            self._current_stage = "logging_escalation"
            workflow.logger.warning(
                f"Issue {issue_id} escalated due to timeout waiting for human decision"
            )
            result["escalation_actions"].append({
                "action": "log_escalation",
                "timestamp": workflow.now().isoformat()
            })
            
            # Stage 2: Notify stakeholders (simulated)
            self._current_stage = "notifying_stakeholders"
            workflow.logger.info(f"Notifying stakeholders about escalated issue {issue_id}")
            
            # In a real system, this would send emails/notifications
            # For now, we just log it
            await workflow.sleep(2)
            
            result["escalation_actions"].append({
                "action": "notify_stakeholders",
                "recipients": ["supervisor@example.com", "operations@example.com"],
                "timestamp": workflow.now().isoformat()
            })
            
            # Stage 3: Apply default resolution (standard processing)
            self._current_stage = "applying_default_resolution"
            workflow.logger.info(
                f"Applying default resolution (standard processing) for issue {issue_id}"
            )
            
            # Wait for standard processing time (30 seconds simulated)
            await workflow.sleep(30)
            
            result["escalation_actions"].append({
                "action": "apply_default_resolution",
                "resolution": "standard",
                "timestamp": workflow.now().isoformat()
            })
            
            # Stage 4: Resume shipment workflow
            self._current_stage = "resuming_shipment"
            shipment_workflow_id = f"shipment-{shipment_id}"
            
            try:
                shipment_handle = workflow.get_external_workflow_handle(
                    shipment_workflow_id
                )
                
                await shipment_handle.signal("resume_workflow", issue_resolved=True)
                
                workflow.logger.info(
                    f"Sent resume signal to shipment workflow {shipment_workflow_id} "
                    f"after escalation resolution"
                )
                
                result["escalation_actions"].append({
                    "action": "resume_shipment_workflow",
                    "workflow_id": shipment_workflow_id,
                    "timestamp": workflow.now().isoformat()
                })
                
            except Exception as e:
                workflow.logger.error(
                    f"Failed to signal shipment workflow {shipment_workflow_id}: {e}"
                )
            
            self._current_stage = "completed"
            result["status"] = "resolved_via_escalation"
            
            workflow.logger.info(
                f"Escalation workflow completed for issue {issue_id}"
            )
            
            return result
            
        except Exception as e:
            workflow.logger.error(
                f"Error in escalation workflow for issue {issue_id}: {str(e)}"
            )
            result["status"] = "failed"
            result["error"] = str(e)
            raise
    
    @workflow.query
    def get_current_stage(self) -> str:
        """
        Query to get the current stage of the escalation workflow.
        
        Returns:
            The current stage name
        """
        return self._current_stage
