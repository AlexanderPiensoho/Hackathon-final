/**
 * WorkflowStatusCard Component
 * Displays real-time workflow status including stage progress and retry information
 */

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "~/components/ui/card";
import { Badge } from "~/components/ui/badge";
import { Alert, AlertDescription } from "~/components/ui/alert";
import type { WorkflowStatus } from "~/types";
import {
  CheckCircle2,
  Circle,
  AlertCircle,
  Loader2,
  RefreshCw,
  AlertTriangle,
  Pause
} from "lucide-react";

interface WorkflowStatusCardProps {
  workflowStatus?: WorkflowStatus;
}

const WORKFLOW_STAGES = [
  { id: "pickup_from_supplier", label: "Pickup from Supplier" },
  { id: "transit_to_port", label: "Transit to Port" },
  { id: "departure_from_china", label: "Departure from China" },
  { id: "in_transit_to_sweden", label: "In Transit to Sweden" },
  { id: "arrival_in_sweden", label: "Arrival in Sweden" },
  { id: "customs_processing", label: "Customs Processing" },
  { id: "final_delivery", label: "Final Delivery" },
  { id: "completed", label: "Completed" }
];

const getStatusIcon = (
  stageId: string,
  currentStage: string,
  status: WorkflowStatus["status"]
) => {
  if (stageId === currentStage) {
    switch (status) {
      case "running":
        return <Loader2 className="h-5 w-5 text-blue-500 animate-spin" />;
      case "paused":
        return <Pause className="h-5 w-5 text-yellow-500" />;
      case "retrying":
        return <RefreshCw className="h-5 w-5 text-yellow-500 animate-pulse" />;
      case "completed":
        return <CheckCircle2 className="h-5 w-5 text-green-500" />;
      case "failed":
        return <AlertCircle className="h-5 w-5 text-red-500" />;
      case "needs_human_intervention":
        return <AlertTriangle className="h-5 w-5 text-orange-500 animate-pulse" />;
      default:
        return <Circle className="h-5 w-5 text-gray-300" />;
    }
  }
  
  // Check if this stage is before the current stage (completed)
  const currentIndex = WORKFLOW_STAGES.findIndex(s => s.id === currentStage);
  const stageIndex = WORKFLOW_STAGES.findIndex(s => s.id === stageId);
  
  if (stageIndex < currentIndex) {
    return <CheckCircle2 className="h-5 w-5 text-green-500" />;
  }
  
  return <Circle className="h-5 w-5 text-gray-300" />;
};

const getStatusBadge = (status: WorkflowStatus["status"]) => {
  switch (status) {
    case "running":
      return <Badge variant="default" className="bg-blue-500">Running</Badge>;
    case "paused":
      return <Badge variant="default" className="bg-yellow-500">Paused</Badge>;
    case "retrying":
      return <Badge variant="default" className="bg-yellow-500">Retrying</Badge>;
    case "completed":
      return <Badge variant="default" className="bg-green-500">Completed</Badge>;
    case "failed":
      return <Badge variant="destructive">Failed</Badge>;
    case "needs_human_intervention":
      return <Badge variant="default" className="bg-orange-500">Needs Intervention</Badge>;
    case "not_started":
      return <Badge variant="secondary">Not Started</Badge>;
    default:
      return <Badge variant="secondary">Unknown</Badge>;
  }
};

export function WorkflowStatusCard({ workflowStatus }: WorkflowStatusCardProps) {
  if (!workflowStatus) {
    return (
      <Card>
        <CardHeader>
          <CardTitle>Workflow Status</CardTitle>
          <CardDescription>No active workflow</CardDescription>
        </CardHeader>
        <CardContent>
          <p className="text-sm text-muted-foreground">
            Workflow has not been started or has completed.
          </p>
        </CardContent>
      </Card>
    );
  }

  const { stage, status, retry_count } = workflowStatus;

  return (
    <Card>
      <CardHeader>
        <div className="flex items-center justify-between">
          <div>
            <CardTitle>Workflow Status</CardTitle>
            <CardDescription>Real-time shipment workflow progress</CardDescription>
          </div>
          {getStatusBadge(status)}
        </div>
      </CardHeader>
      <CardContent className="space-y-4">
        {/* Retry Alert */}
        {status === "retrying" && retry_count > 0 && (
          <Alert variant="default" className="border-yellow-500 bg-yellow-50">
            <RefreshCw className="h-4 w-4" />
            <AlertDescription>
              <strong>Retry Attempt {retry_count}/3</strong>
              <br />
              The workflow is attempting to retry the current stage.
            </AlertDescription>
          </Alert>
        )}

        {/* Human Intervention Alert */}
        {status === "needs_human_intervention" && (
          <Alert variant="destructive" className="border-orange-500 bg-orange-50">
            <AlertTriangle className="h-4 w-4" />
            <AlertDescription>
              <strong>Human Intervention Required</strong>
              <br />
              The workflow has failed after 3 retries. Please resolve the issue manually.
            </AlertDescription>
          </Alert>
        )}

        {/* Workflow Stages Progress */}
        <div className="space-y-3">
          {WORKFLOW_STAGES.map((workflowStage, index) => {
            const isCurrentStage = workflowStage.id === stage;
            const isBefore = WORKFLOW_STAGES.findIndex(s => s.id === stage) > index;
            
            return (
              <div 
                key={workflowStage.id} 
                className={`flex items-center gap-3 p-2 rounded-lg transition-colors ${
                  isCurrentStage ? 'bg-blue-50 border border-blue-200' : ''
                }`}
              >
                {getStatusIcon(workflowStage.id, stage, status)}
                <div className="flex-1">
                  <p className={`text-sm font-medium ${
                    isCurrentStage ? 'text-blue-900' : isBefore ? 'text-gray-700' : 'text-gray-500'
                  }`}>
                    {workflowStage.label}
                  </p>
                  {isCurrentStage && status === "retrying" && (
                    <p className="text-xs text-yellow-600">
                      Retry {retry_count} of 3
                    </p>
                  )}
                </div>
                {isCurrentStage && status === "running" && (
                  <span className="text-xs text-blue-600 font-medium">In Progress</span>
                )}
                {isBefore && (
                  <span className="text-xs text-green-600">Completed</span>
                )}
              </div>
            );
          })}
        </div>

        {/* Progress Bar */}
        <div className="pt-2">
          <div className="w-full bg-gray-200 rounded-full h-2">
            <div 
              className="bg-blue-500 h-2 rounded-full transition-all duration-500"
              style={{ 
                width: `${(WORKFLOW_STAGES.findIndex(s => s.id === stage) / (WORKFLOW_STAGES.length - 1)) * 100}%` 
              }}
            />
          </div>
          <p className="text-xs text-gray-500 mt-1 text-center">
            Progress: {Math.round((WORKFLOW_STAGES.findIndex(s => s.id === stage) / (WORKFLOW_STAGES.length - 1)) * 100)}%
          </p>
        </div>
      </CardContent>
    </Card>
  );
}
