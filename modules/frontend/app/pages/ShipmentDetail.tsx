import { useParams, useNavigate } from "react-router";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, useEffect } from "react";
import { ArrowLeft, MapPin, Package } from "lucide-react";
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
import { EventStream } from "../components/EventStream";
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

  // Open dialog when there are pending issues
  useEffect(() => {
    if (issuesData && issuesData.length > 0 && !selectedIssue) {
      setSelectedIssue(issuesData[0]);
      setDialogOpen(true);
    }
  }, [issuesData, selectedIssue]);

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
      in_transit: "bg-blue-100 text-blue-800",
      customs: "bg-orange-100 text-orange-800",
      delivered: "bg-green-100 text-green-800",
      delayed: "bg-red-100 text-red-800",
    };
    return colorMap[status] || "bg-gray-100 text-gray-800";
  };

  if (shipmentLoading) {
    return (
      <div className="min-h-screen bg-gray-50 p-8">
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
      <div className="min-h-screen bg-gray-50 p-8">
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
    <div className="min-h-screen bg-gray-50 p-8">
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
              <h1 className="text-3xl font-bold text-gray-900">
                Shipment Details
              </h1>
              <p className="mt-2 text-lg text-gray-600">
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
                <Badge variant="destructive" className="text-sm px-4 py-1">
                  ⚠️ Has Issues
                </Badge>
              )}
            </div>
          </div>
        </div>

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
              <div className="flex h-12 w-12 items-center justify-center rounded-full bg-blue-100">
                <MapPin className="h-6 w-6 text-blue-600" />
              </div>
              <div className="flex-1">
                <p className="text-sm font-medium text-gray-500">
                  Current Location
                </p>
                <p className="text-xl font-semibold text-gray-900">
                  {shipment.current_location}
                </p>
              </div>
              <div className="text-right">
                <p className="text-sm font-medium text-gray-500">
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
                <p className="text-sm font-medium text-gray-500">Name</p>
                <p className="text-base text-gray-900">{shipment.supplier.name}</p>
              </div>
              <div>
                <p className="text-sm font-medium text-gray-500">Location</p>
                <p className="text-base text-gray-900">
                  {shipment.supplier.location}
                </p>
              </div>
              <div>
                <p className="text-sm font-medium text-gray-500">Contact</p>
                <p className="text-base text-gray-900">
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
                <p className="text-sm font-medium text-gray-500">Country</p>
                <p className="text-base text-gray-900">
                  {shipment.destination.country}
                </p>
              </div>
              <div>
                <p className="text-sm font-medium text-gray-500">City</p>
                <p className="text-base text-gray-900">
                  {shipment.destination.city}
                </p>
              </div>
              <div>
                <p className="text-sm font-medium text-gray-500">Address</p>
                <p className="text-base text-gray-900">
                  {shipment.destination.address}
                </p>
              </div>
              {shipment.estimated_delivery && (
                <div>
                  <p className="text-sm font-medium text-gray-500">
                    Estimated Delivery
                  </p>
                  <p className="text-base text-gray-900">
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

        {/* Event Stream */}
        <EventStream
          shipmentId={id!}
          onNewEvent={(event) => {
            console.log("New event received:", event);
            // Optionally refetch shipment data on certain events
            if (event.event_type === "status_change") {
              refetchShipment();
            }
          }}
        />

        {/* Issue Resolution Dialog */}
        {selectedIssue && (
          <IssueResolutionDialog
            issue={selectedIssue}
            open={dialogOpen}
            onOpenChange={setDialogOpen}
            onResolve={handleResolveIssue}
            escalationTimeMinutes={30}
          />
        )}
      </div>
    </div>
  );
}
