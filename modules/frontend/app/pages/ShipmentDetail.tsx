import { useParams, useNavigate } from "react-router";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, useEffect } from "react";
import { ArrowLeft, MapPin, Package, AlertCircle } from "lucide-react";
import { api } from "../lib/api";
import { useSSE } from "../hooks/useSSE";
import type { Shipment, Issue, Event, WorkflowStatus } from "../types";
import { toast } from "sonner";
import { Button } from "../components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "../components/ui/card";
import { Badge } from "../components/ui/badge";
import { Skeleton } from "../components/ui/skeleton";
import { Alert, AlertDescription, AlertTitle } from "../components/ui/alert";
import { ShipmentTimeline } from "../components/ShipmentTimeline";
import { IssueResolutionDialog } from "../components/IssueResolutionDialog";
import { WorkflowStatusCard } from "../components/WorkflowStatusCard";
import { cn } from "../lib/utils";

export default function ShipmentDetail() {
  const { id } = useParams();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [selectedIssue, setSelectedIssue] = useState<Issue | null>(null);
  const [dialogOpen, setDialogOpen] = useState(false);
  const [workflowStatus, setWorkflowStatus] = useState<WorkflowStatus | undefined>(undefined);
  const [hasShownDialog, setHasShownDialog] = useState(false);

  // Fetch shipment data
  const {
    data: shipment,
    isLoading: shipmentLoading,
    error: shipmentError,
    refetch: refetchShipment,
  } = useQuery<Shipment>({
    queryKey: ["shipment", id],
    queryFn: () => api.shipments.get(id!),
    enabled: !!id,
  });

  // Use SSE hook for real-time event stream
  const { events, isConnected, status, error: sseError } = useSSE(id!, {
    onEvent: (event: Event) => {
      console.log("New SSE event received:", event);
      
      // Handle different event types
      if (event.event_type === "workflow_status") {
        // Update workflow status from metadata
        if (event.metadata) {
          setWorkflowStatus({
            stage: event.metadata.stage as string,
            status: event.metadata.status as WorkflowStatus["status"],
            retry_count: event.metadata.retry_count as number,
            workflow_type: event.metadata.workflow_type as string,
          });
        }
        toast.info("Workflow Update", {
          description: event.description,
        });
      } else if (event.event_type === "workflow_escalated") {
        // Handle workflow escalation to human intervention
        toast.error("Human Intervention Required", {
          description: event.description,
          duration: 10000,
        });
        refetchIssues();
        refetchShipment();
      } else if (event.event_type === "status_change") {
        // Refetch shipment data when status changes to update timeline
        refetchShipment();
        toast.info("Status Updated", {
          description: event.description,
        });
      } else if (event.event_type === "issue_created") {
        // Refetch issues when new issue is created
        refetchIssues();
        toast.error("New Issue Detected", {
          description: event.description,
        });
      } else if (event.event_type === "location_update") {
        // Refetch shipment for location changes
        refetchShipment();
        toast.info("Location Updated", {
          description: event.description,
        });
      }
    },
    onShipmentData: (data) => {
      console.log("Received initial shipment data via SSE:", data);
      // Update the query cache with the SSE data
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

  // Fetch issues if shipment has issues
  const {
    data: issuesData,
    isLoading: issuesLoading,
    refetch: refetchIssues,
  } = useQuery({
    queryKey: ["issues", id],
    queryFn: async () => {
      const response = await api.issues.list();
      // Filter issues for this shipment
      return response.issues.filter(
        (issue) => issue.shipment_id === id && issue.status === "pending"
      );
    },
    enabled: !!id && !!shipment?.has_issues,
  });

  // Open dialog immediately when there are pending issues (only once)
  useEffect(() => {
    if (issuesData && issuesData.length > 0 && !hasShownDialog) {
      setSelectedIssue(issuesData[0]);
      setDialogOpen(true);
      setHasShownDialog(true);
    }
  }, [issuesData, hasShownDialog]);

  // Handle manual issue resolution button click
  const handleOpenIssueDialog = () => {
    if (issuesData && issuesData.length > 0) {
      setSelectedIssue(issuesData[0]);
      setDialogOpen(true);
    }
  };

  const handleResolveIssue = async (selectedOption: string) => {
    if (!selectedIssue) return;

    try {
      await api.issues.resolve(selectedIssue.id, {
        selected_option: selectedOption,
      });

      // Refetch data
      await Promise.all([refetchShipment(), refetchIssues()]);

      setSelectedIssue(null);
      setDialogOpen(false);
    } catch (error) {
      console.error("Failed to resolve issue:", error);
      throw error;
    }
  };

  // Get current stage for timeline
  const getCurrentStage = (status: string) => {
    const statusMap: Record<string, string> = {
      in_transit: "In Transit",
      customs: "Customs",
      delivered: "Delivered",
      delayed: "In Transit",
    };
    return statusMap[status] || "In Transit";
  };

  const getStatusBadgeColor = (status: string) => {
    const colorMap: Record<string, string> = {
      in_transit: "bg-blue-100 text-blue-800 dark:bg-blue-900 dark:text-blue-200",
      customs: "bg-orange-100 text-orange-800 dark:bg-orange-900 dark:text-orange-200",
      delivered: "bg-green-100 text-green-800 dark:bg-green-900 dark:text-green-200",
      delayed: "bg-red-100 text-red-800 dark:bg-red-900 dark:text-red-200",
    };
    return colorMap[status] || "bg-gray-100 text-gray-800 dark:bg-gray-800 dark:text-gray-200";
  };

  if (shipmentLoading) {
    return (
      <div className="min-h-screen bg-gray-50 dark:bg-gray-900 p-8">
        <div className="mx-auto max-w-7xl space-y-6">
          <Skeleton className="h-10 w-64" />
          <Skeleton className="h-96 w-full" />
          <Skeleton className="h-64 w-full" />
        </div>
      </div>
    );
  }

  if (shipmentError || !shipment) {
    return (
      <div className="min-h-screen bg-gray-50 dark:bg-gray-900 p-8">
        <div className="mx-auto max-w-7xl">
          <Alert variant="destructive">
            <AlertTitle>Error</AlertTitle>
            <AlertDescription>
              {shipmentError
                ? `Failed to load shipment: ${shipmentError.message}`
                : "Shipment not found"}
            </AlertDescription>
          </Alert>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gray-50 dark:bg-gray-900 p-8">
      <div className="mx-auto max-w-7xl space-y-6">
        {/* Header with Back Button */}
        <div>
          <Button
            variant="ghost"
            size="sm"
            onClick={() => navigate("/")}
            className="mb-4"
          >
            <ArrowLeft className="mr-2 h-4 w-4" />
            Back to Dashboard
          </Button>

          <div className="flex items-start justify-between">
            <div>
              <h1 className="text-3xl font-bold text-gray-900 dark:text-gray-100">
                Shipment Details
              </h1>
              <p className="mt-2 text-lg text-gray-600 dark:text-gray-400">
                Tracking: <span className="font-medium">{shipment.tracking_number}</span>
              </p>
            </div>
            <div className="flex flex-col items-end gap-2">
              <Badge
                className={cn(
                  "text-sm px-4 py-1",
                  getStatusBadgeColor(shipment.status)
                )}
              >
                {shipment.status.split("_").map(word => 
                  word.charAt(0).toUpperCase() + word.slice(1)
                ).join(" ")}
              </Badge>
              {shipment.has_issues && (
                <div className="flex flex-col gap-2">
                  <Badge variant="destructive" className="text-sm px-4 py-1">
                    ⚠️ Has Issues
                  </Badge>
                  {issuesData && issuesData.length > 0 && (
                    <Button
                      onClick={handleOpenIssueDialog}
                      variant="destructive"
                      size="sm"
                      className="flex items-center gap-1"
                    >
                      <AlertCircle className="h-4 w-4" />
                      Resolve Issue
                    </Button>
                  )}
                </div>
              )}
            </div>
          </div>
        </div>

        {/* Alert for pending issues with resolve button */}
        {issuesData && issuesData.length > 0 && !dialogOpen && (
          <Alert variant="destructive" className="border-red-200 bg-red-50">
            <AlertCircle className="h-4 w-4" />
            <AlertTitle>Urgent: Issue Requires Resolution</AlertTitle>
            <AlertDescription className="mt-2 flex items-center justify-between">
              <span>There are {issuesData.length} pending issue(s) that require immediate attention.</span>
              <Button
                onClick={handleOpenIssueDialog}
                variant="destructive"
                size="sm"
                className="ml-4"
              >
                Resolve Now
              </Button>
            </AlertDescription>
          </Alert>
        )}

        {/* Workflow Status - Show if there's an active workflow */}
        {workflowStatus && (
          <WorkflowStatusCard workflowStatus={workflowStatus} />
        )}

        {/* Shipment Timeline */}
        <Card>
          <CardHeader>
            <CardTitle>Shipment Journey</CardTitle>
            <CardDescription>
              Track your shipment through all stages of delivery
            </CardDescription>
          </CardHeader>
          <CardContent>
            <ShipmentTimeline
              timeline={shipment.timeline}
              currentStage={getCurrentStage(shipment.status)}
            />
          </CardContent>
        </Card>

        {/* Current Location Display */}
        <Card>
          <CardContent className="pt-6">
            <div className="flex items-center gap-4">
              <div className="flex h-12 w-12 items-center justify-center rounded-full bg-blue-100 dark:bg-blue-900">
                <MapPin className="h-6 w-6 text-blue-600 dark:text-blue-400" />
              </div>
              <div className="flex-1">
                <p className="text-sm font-medium text-gray-500 dark:text-gray-400">
                  Current Location
                </p>
                <p className="text-xl font-semibold text-gray-900 dark:text-gray-100">
                  {shipment.current_location}
                </p>
              </div>
              <div className="text-right">
                <p className="text-sm font-medium text-gray-500 dark:text-gray-400">
                  Customs Status
                </p>
                <Badge variant="outline" className="mt-1">
                  {shipment.customs_status.split("_").map(word => 
                    word.charAt(0).toUpperCase() + word.slice(1)
                  ).join(" ")}
                </Badge>
              </div>
            </div>
          </CardContent>
        </Card>

        {/* Supplier & Destination Info */}
        <div className="grid gap-6 md:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Package className="h-5 w-5" />
                Supplier Information
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              <div>
                <p className="text-sm font-medium text-gray-500 dark:text-gray-400">Name</p>
                <p className="text-base text-gray-900 dark:text-gray-100">{shipment.supplier.name}</p>
              </div>
              <div>
                <p className="text-sm font-medium text-gray-500 dark:text-gray-400">Location</p>
                <p className="text-base text-gray-900 dark:text-gray-100">
                  {shipment.supplier.location}
                </p>
              </div>
              <div>
                <p className="text-sm font-medium text-gray-500 dark:text-gray-400">Contact</p>
                <p className="text-base text-gray-900 dark:text-gray-100">
                  {shipment.supplier.contact}
                </p>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <MapPin className="h-5 w-5" />
                Destination Information
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              <div>
                <p className="text-sm font-medium text-gray-500 dark:text-gray-400">Country</p>
                <p className="text-base text-gray-900 dark:text-gray-100">
                  {shipment.destination.country}
                </p>
              </div>
              <div>
                <p className="text-sm font-medium text-gray-500 dark:text-gray-400">City</p>
                <p className="text-base text-gray-900 dark:text-gray-100">
                  {shipment.destination.city}
                </p>
              </div>
              <div>
                <p className="text-sm font-medium text-gray-500 dark:text-gray-400">Address</p>
                <p className="text-base text-gray-900 dark:text-gray-100">
                  {shipment.destination.address}
                </p>
              </div>
              {shipment.estimated_delivery && (
                <div>
                  <p className="text-sm font-medium text-gray-500 dark:text-gray-400">
                    Estimated Delivery
                  </p>
                  <p className="text-base text-gray-900 dark:text-gray-100">
                    {new Date(shipment.estimated_delivery).toLocaleDateString(
                      "en-US",
                      {
                        weekday: "long",
                        year: "numeric",
                        month: "long",
                        day: "numeric",
                      }
                    )}
                  </p>
                </div>
              )}
            </CardContent>
          </Card>
        </div>

        {/* Issue Resolution Dialog */}
        {selectedIssue && (
          <IssueResolutionDialog
            issue={selectedIssue}
            open={dialogOpen}
            onOpenChange={setDialogOpen}
            onResolve={handleResolveIssue}
            escalationTimeMinutes={1}  // 1 minute timeout for tech demo
          />
        )}
      </div>
    </div>
  );
}
