"""
Temporal workflow for shipment tracking orchestration.
Coordinates the end-to-end shipment lifecycle with pause/resume capabilities.
"""

from datetime import timedelta
from typing import Dict, Any, Optional
from temporalio import workflow
from temporalio.common import RetryPolicy
from temporalio.exceptions import ActivityError

# Import activities with type safety
with workflow.unsafe.imports_passed_through():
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
    from backend.utils.log import get_logger

logger = get_logger(__name__)


@workflow.defn
class ShipmentTrackingWorkflow:
    """
    Workflow that tracks a shipment through its entire lifecycle.
    
    The workflow executes activities sequentially and monitors for issues.
    If an issue is detected during customs processing, the workflow pauses
    and waits for resolution before continuing.
    
    Signals:
    - pause_workflow: Manually pause the workflow execution
    - resume_workflow: Resume a paused workflow after issue resolution
    """
    
    def __init__(self) -> None:
        """Initialize workflow state."""
        self._is_paused = False
        self._issue_resolved = False
        self._workflow_completed = False
        self._current_stage = "initialized"
        self._retry_counts: Dict[str, int] = {}
        
    @workflow.run
    async def run(self, shipment_id: str) -> Dict[str, Any]:
        """
        Execute the shipment tracking workflow.
        
        Args:
            shipment_id: The unique identifier for the shipment
            
        Returns:
            Dictionary containing workflow execution results and final status
        """
        workflow.logger.info(f"Starting shipment tracking workflow for shipment: {shipment_id}")
        
        results = {
            "shipment_id": shipment_id,
            "stages": [],
            "issues": [],
            "status": "in_progress"
        }
        
        # Configure activity options with retry policies
        activity_options = {
            "start_to_close_timeout": timedelta(minutes=5),
            "retry_policy": RetryPolicy(
                initial_interval=timedelta(seconds=1),
                maximum_interval=timedelta(seconds=30),
                maximum_attempts=3,
                backoff_coefficient=2.0,
            ),
        }
        
        # Options for status emission (non-critical, no retries)
        status_options = {
            "start_to_close_timeout": timedelta(seconds=30),
            "retry_policy": RetryPolicy(
                maximum_attempts=1,
            ),
        }
        
        try:
            # Stage 1: Pickup from Supplier
            workflow.logger.info(f"Stage 1: Picking up shipment {shipment_id} from supplier")
            self._current_stage = "pickup_from_supplier"
            
            # Emit workflow status
            await workflow.execute_activity(
                emit_workflow_status,
                args=[shipment_id, "pickup_from_supplier", "running", 0],
                **status_options
            )
            
            pickup_result = await self._execute_activity_with_human_fallback(
                pickup_from_supplier,
                "pickup_from_supplier",
                shipment_id,
                activity_options
            )
            
            if pickup_result is None:
                # Human intervention required
                results["status"] = "pending_human_intervention"
                return results
            
            results["stages"].append(pickup_result)
            workflow.logger.info(f"Pickup completed: {pickup_result.get('message')}")
            
            # Check for pause signal
            await self._check_pause_state()
            
            # Stage 2: Transit to Port
            workflow.logger.info(f"Stage 2: Transporting shipment {shipment_id} to port")
            self._current_stage = "transit_to_port"
            
            await workflow.execute_activity(
                emit_workflow_status,
                args=[shipment_id, "transit_to_port", "running", 0],
                **status_options
            )
            
            transit_result = await self._execute_activity_with_human_fallback(
                transit_to_port,
                "transit_to_port",
                shipment_id,
                activity_options
            )
            
            if transit_result is None:
                results["status"] = "pending_human_intervention"
                return results
            
            results["stages"].append(transit_result)
            workflow.logger.info(f"Transit to port completed: {transit_result.get('message')}")
            
            # Check for pause signal
            await self._check_pause_state()
            
            # Stage 3: Departure from China
            workflow.logger.info(f"Stage 3: Shipment {shipment_id} departing from China")
            self._current_stage = "departure_from_china"
            
            await workflow.execute_activity(
                emit_workflow_status,
                args=[shipment_id, "departure_from_china", "running", 0],
                **status_options
            )
            
            departure_result = await self._execute_activity_with_human_fallback(
                departure_from_china,
                "departure_from_china",
                shipment_id,
                activity_options
            )
            
            if departure_result is None:
                results["status"] = "pending_human_intervention"
                return results
            
            results["stages"].append(departure_result)
            workflow.logger.info(f"Departure completed: {departure_result.get('message')}")
            
            # Check for pause signal
            await self._check_pause_state()
            
            # Stage 4: In Transit to Sweden
            workflow.logger.info(f"Stage 4: Shipment {shipment_id} in transit to Sweden")
            self._current_stage = "in_transit_to_sweden"
            
            await workflow.execute_activity(
                emit_workflow_status,
                args=[shipment_id, "in_transit_to_sweden", "running", 0],
                **status_options
            )
            
            transit_sweden_result = await self._execute_activity_with_human_fallback(
                in_transit_to_sweden,
                "in_transit_to_sweden",
                shipment_id,
                activity_options
            )
            
            if transit_sweden_result is None:
                results["status"] = "pending_human_intervention"
                return results
            
            results["stages"].append(transit_sweden_result)
            workflow.logger.info(f"Transit to Sweden completed: {transit_sweden_result.get('message')}")
            
            # Check for pause signal
            await self._check_pause_state()
            
            # Stage 5: Arrival in Sweden
            workflow.logger.info(f"Stage 5: Shipment {shipment_id} arriving in Sweden")
            self._current_stage = "arrival_in_sweden"
            
            await workflow.execute_activity(
                emit_workflow_status,
                args=[shipment_id, "arrival_in_sweden", "running", 0],
                **status_options
            )
            
            arrival_result = await self._execute_activity_with_human_fallback(
                arrival_in_sweden,
                "arrival_in_sweden",
                shipment_id,
                activity_options
            )
            
            if arrival_result is None:
                results["status"] = "pending_human_intervention"
                return results
            
            results["stages"].append(arrival_result)
            workflow.logger.info(f"Arrival completed: {arrival_result.get('message')}")
            
            # Check for pause signal
            await self._check_pause_state()
            
            # Stage 6: Customs Processing (Critical Stage - May Generate Issues)
            workflow.logger.info(f"Stage 6: Processing shipment {shipment_id} through customs")
            self._current_stage = "customs_processing"
            
            await workflow.execute_activity(
                emit_workflow_status,
                args=[shipment_id, "customs_processing", "running", 0],
                **status_options
            )
            
            # Extended timeout for customs processing
            customs_options = {
                "start_to_close_timeout": timedelta(minutes=10),
                "retry_policy": RetryPolicy(
                    initial_interval=timedelta(seconds=2),
                    maximum_interval=timedelta(minutes=1),
                    maximum_attempts=3,
                    backoff_coefficient=2.0,
                ),
            }
            
            customs_result = await self._execute_activity_with_human_fallback(
                customs_processing,
                "customs_processing",
                shipment_id,
                customs_options
            )
            
            if customs_result is None:
                results["status"] = "pending_human_intervention"
                return results
            results["stages"].append(customs_result)
            workflow.logger.info(f"Customs processing completed: {customs_result.get('message')}")
            
            # Check if an issue was detected during customs processing
            if customs_result.get("has_issue"):
                workflow.logger.warning(
                    f"Issue detected during customs processing for shipment {shipment_id}"
                )
                issue_id = customs_result.get("issue_id")
                results["issues"].append({
                    "issue_id": issue_id,
                    "stage": "customs_processing",
                    "detected_at": customs_result.get("timestamp")
                })
                
                # Pause workflow and wait for issue resolution
                workflow.logger.info(f"Pausing workflow for shipment {shipment_id} until issue is resolved")
                self._is_paused = True
                
                # Wait for the resume signal with timeout
                await workflow.wait_condition(
                    lambda: self._issue_resolved,
                    timeout=timedelta(days=7)  # Maximum wait time for issue resolution
                )
                
                workflow.logger.info(f"Issue resolved for shipment {shipment_id}, resuming workflow")
                self._is_paused = False
            
            # Check for pause signal before final delivery
            await self._check_pause_state()
            
            # Stage 7: Final Delivery
            workflow.logger.info(f"Stage 7: Delivering shipment {shipment_id} to final destination")
            self._current_stage = "final_delivery"
            
            await workflow.execute_activity(
                emit_workflow_status,
                args=[shipment_id, "final_delivery", "running", 0],
                **status_options
            )
            
            delivery_result = await self._execute_activity_with_human_fallback(
                final_delivery,
                "final_delivery",
                shipment_id,
                activity_options
            )
            
            if delivery_result is None:
                results["status"] = "pending_human_intervention"
                return results
            
            results["stages"].append(delivery_result)
            workflow.logger.info(f"Delivery completed: {delivery_result.get('message')}")
            
            # Mark workflow as completed
            self._workflow_completed = True
            self._current_stage = "completed"
            results["status"] = "completed"
            
            await workflow.execute_activity(
                emit_workflow_status,
                args=[shipment_id, "completed", "completed", 0],
                **status_options
            )
            
            workflow.logger.info(f"Shipment tracking workflow completed for shipment: {shipment_id}")
            
            return results
            
        except Exception as e:
            workflow.logger.error(f"Error in shipment tracking workflow for {shipment_id}: {str(e)}")
            results["status"] = "failed"
            results["error"] = str(e)
            
            await workflow.execute_activity(
                emit_workflow_status,
                args=[shipment_id, self._current_stage, "failed", 0],
                **status_options
            )
            raise
    
    async def _execute_activity_with_human_fallback(
        self,
        activity_fn,
        stage_name: str,
        shipment_id: str,
        activity_options: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """
        Execute an activity with automatic fallback to human intervention after 3 retries.
        
        Args:
            activity_fn: The activity function to execute
            stage_name: Name of the workflow stage
            shipment_id: The shipment ID
            activity_options: Options for the activity execution
            
        Returns:
            Activity result or None if human intervention is required
        """
        retry_count = 0
        max_retries = 3
        
        while retry_count < max_retries:
            try:
                # Update status with retry count if retrying
                if retry_count > 0:
                    workflow.logger.info(f"Retry attempt {retry_count} for {stage_name}")
                    await workflow.execute_activity(
                        emit_workflow_status,
                        args=[shipment_id, stage_name, "retrying", retry_count],
                        start_to_close_timeout=timedelta(seconds=30),
                        retry_policy=RetryPolicy(maximum_attempts=1),
                    )
                
                result = await workflow.execute_activity(
                    activity_fn,
                    args=[shipment_id],
                    **activity_options
                )
                
                # Success - emit success status
                await workflow.execute_activity(
                    emit_workflow_status,
                    args=[shipment_id, stage_name, "completed", 0],
                    start_to_close_timeout=timedelta(seconds=30),
                    retry_policy=RetryPolicy(maximum_attempts=1),
                )
                
                return result
                
            except ActivityError as e:
                retry_count += 1
                workflow.logger.warning(
                    f"Activity {stage_name} failed (attempt {retry_count}/{max_retries}): {str(e)}"
                )
                
                if retry_count >= max_retries:
                    # Max retries reached - create human intervention issue
                    workflow.logger.error(
                        f"Max retries reached for {stage_name}, escalating to human intervention"
                    )
                    
                    # Emit failed status
                    await workflow.execute_activity(
                        emit_workflow_status,
                        args=[shipment_id, stage_name, "needs_human_intervention", max_retries],
                        start_to_close_timeout=timedelta(seconds=30),
                        retry_policy=RetryPolicy(maximum_attempts=1),
                    )
                    
                    # Create human intervention issue
                    await workflow.execute_activity(
                        create_human_intervention_issue,
                        args=[shipment_id, stage_name, str(e)],
                        start_to_close_timeout=timedelta(minutes=1),
                        retry_policy=RetryPolicy(maximum_attempts=1),
                    )
                    
                    # Pause workflow and wait for human resolution
                    workflow.logger.info(f"Pausing workflow for human intervention on {stage_name}")
                    self._is_paused = True
                    
                    # Wait for the resume signal with timeout
                    await workflow.wait_condition(
                        lambda: self._issue_resolved,
                        timeout=timedelta(days=7)
                    )
                    
                    workflow.logger.info(f"Human intervention completed for {stage_name}, resuming workflow")
                    self._is_paused = False
                    self._issue_resolved = False  # Reset for next potential issue
                    
                    # Retry the activity one more time after human intervention
                    try:
                        result = await workflow.execute_activity(
                            activity_fn,
                            args=[shipment_id],
                            **activity_options
                        )
                        return result
                    except Exception as retry_error:
                        workflow.logger.error(
                            f"Activity {stage_name} still failed after human intervention: {str(retry_error)}"
                        )
                        return None
                
                # Wait before retry (exponential backoff handled by retry policy)
                await workflow.wait(timedelta(seconds=2 * retry_count))
        
        return None
    
    async def _check_pause_state(self) -> None:
        """
        Check if the workflow should pause and wait for resume signal.
        """
        if self._is_paused:
            workflow.logger.info("Workflow paused, waiting for resume signal")
            await workflow.wait_condition(
                lambda: not self._is_paused,
                timeout=timedelta(days=30)  # Maximum pause duration
            )
            workflow.logger.info("Workflow resumed")
    
    @workflow.signal
    async def pause_workflow(self) -> None:
        """
        Signal to manually pause the workflow execution.
        
        This can be used to pause the workflow at any stage for manual intervention.
        """
        workflow.logger.info(f"Received pause signal at stage: {self._current_stage}")
        self._is_paused = True
    
    @workflow.signal
    async def resume_workflow(self, issue_resolved: bool = False) -> None:
        """
        Signal to resume a paused workflow.
        
        Args:
            issue_resolved: Flag indicating if an issue has been resolved
        """
        workflow.logger.info(
            f"Received resume signal at stage: {self._current_stage}, "
            f"issue_resolved: {issue_resolved}"
        )
        self._is_paused = False
        if issue_resolved:
            self._issue_resolved = True
    
    @workflow.query
    def get_current_stage(self) -> str:
        """
        Query to get the current stage of the workflow.
        
        Returns:
            The current stage name
        """
        return self._current_stage
    
    @workflow.query
    def is_paused(self) -> bool:
        """
        Query to check if the workflow is currently paused.
        
        Returns:
            True if the workflow is paused, False otherwise
        """
        return self._is_paused
    
    @workflow.query
    def is_completed(self) -> bool:
        """
        Query to check if the workflow has completed.
        
        Returns:
            True if the workflow is completed, False otherwise
        """
        return self._workflow_completed
