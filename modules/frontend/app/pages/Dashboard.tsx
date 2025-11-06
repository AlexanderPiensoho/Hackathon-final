import { useState, useEffect, useRef } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { Button } from "../components/ui/button";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "../components/ui/tabs";
import { StatCard } from "../components/StatCard";
import { ShipmentTable } from "../components/ShipmentTable";
import { 
  Package, 
  Truck, 
  AlertTriangle, 
  CheckCircle, 
  Plus 
} from "lucide-react";
import { api } from "../lib/api";
import type { Status, CreateShipmentRequest } from "../types";
import { toast } from "sonner";

type FilterTab = "all" | "in_transit" | "issues" | "delivered";

export default function Dashboard() {
  const [activeFilter, setActiveFilter] = useState<FilterTab>("all");
  const queryClient = useQueryClient();
  const previousPendingIssuesRef = useRef<number | null>(null);

  // Fetch dashboard stats
  const { data: stats, isLoading: statsLoading } = useQuery({
    queryKey: ["dashboard-stats"],
    queryFn: () => api.dashboard.getStats(),
    refetchInterval: 5000, // Refresh every 5 seconds for real-time updates
  });

  // Monitor for new issues and show notifications
  useEffect(() => {
    if (stats?.pending_issues !== undefined) {
      // Only show notification if we have a previous value and the count increased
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
      // Update the previous count
      previousPendingIssuesRef.current = stats.pending_issues;
    }
  }, [stats?.pending_issues]);

  // Fetch shipments based on active filter
  const { data: shipmentsData, isLoading: shipmentsLoading } = useQuery({
    queryKey: ["shipments", activeFilter],
    queryFn: () => {
      const params: {
        status?: Status;
        has_issues?: boolean;
      } = {};

      if (activeFilter === "in_transit") {
        params.status = "in_transit" as Status;
      } else if (activeFilter === "issues") {
        params.has_issues = true;
      } else if (activeFilter === "delivered") {
        params.status = "delivered" as Status;
      }

      return api.shipments.list(params);
    },
    refetchInterval: 3000, // Refresh every 3 seconds for real-time updates
  });

  // Create demo shipment mutation
  const createShipmentMutation = useMutation({
    mutationFn: (data: CreateShipmentRequest) => api.shipments.create(data),
    onSuccess: (newShipment) => {
      // Invalidate and refetch queries
      queryClient.invalidateQueries({ queryKey: ["shipments"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard-stats"] });
      
      toast.success("Demo Shipment Created", {
        description: `Tracking: ${newShipment.tracking_number}`,
      });
    },
    onError: (error) => {
      toast.error("Failed to create shipment", {
        description: error instanceof Error ? error.message : "Unknown error",
      });
    },
  });

  const handleCreateDemoShipment = () => {
    // Generate random demo shipment data
    const randomId = Math.floor(Math.random() * 100000);
    const suppliers = [
      { name: "Tech Supplies Co", location: "Shenzhen, China", contact: "supplier@techsupplies.cn" },
      { name: "Electronics World", location: "Seoul, South Korea", contact: "info@electronicsworld.kr" },
      { name: "Global Components", location: "Tokyo, Japan", contact: "sales@globalcomponents.jp" },
    ];
    const destinations = [
      { country: "USA", city: "New York", address: "123 Business Ave" },
      { country: "Germany", city: "Berlin", address: "456 Tech Street" },
      { country: "UK", city: "London", address: "789 Commerce Road" },
    ];

    const supplier = suppliers[Math.floor(Math.random() * suppliers.length)];
    const destination = destinations[Math.floor(Math.random() * destinations.length)];

    const demoShipment: CreateShipmentRequest = {
      tracking_number: `TRK${randomId}`,
      supplier,
      destination,
      current_location: supplier.location,
      estimated_delivery: new Date(Date.now() + 7 * 24 * 60 * 60 * 1000).toISOString(),
    };

    createShipmentMutation.mutate(demoShipment);
  };

  const shipments = shipmentsData?.shipments || [];

  return (
    <div className="container mx-auto py-8 px-4 space-y-8">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">
            Shipment Tracking Dashboard
          </h1>
          <p className="text-muted-foreground mt-1">
            Monitor and manage your shipments in real-time
          </p>
        </div>
        <Button 
          onClick={handleCreateDemoShipment}
          disabled={createShipmentMutation.isPending}
        >
          <Plus className="h-4 w-4 mr-2" />
          {createShipmentMutation.isPending ? "Creating..." : "Create Demo Shipment"}
        </Button>
      </div>

      {/* Stats Cards */}
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
        <StatCard
          title="Total Shipments"
          value={stats?.total_shipments || 0}
          icon={Package}
          iconColor="text-blue-600"
          description="All shipments tracked"
        />
        <StatCard
          title="In Transit"
          value={stats?.in_transit || 0}
          icon={Truck}
          iconColor="text-orange-600"
          description="Currently being delivered"
        />
        <StatCard
          title="Active Issues"
          value={stats?.pending_issues || 0}
          icon={AlertTriangle}
          iconColor="text-red-600"
          description="Requiring attention"
        />
        <StatCard
          title="Delivered"
          value={stats?.delivered || 0}
          icon={CheckCircle}
          iconColor="text-green-600"
          description="Successfully completed"
        />
      </div>

      {/* Filter Tabs and Shipments Table */}
      <div className="space-y-4">
        <Tabs value={activeFilter} onValueChange={(value) => setActiveFilter(value as FilterTab)}>
          <TabsList>
            <TabsTrigger value="all">All Shipments</TabsTrigger>
            <TabsTrigger value="in_transit">In Transit</TabsTrigger>
            <TabsTrigger value="issues">Issues</TabsTrigger>
            <TabsTrigger value="delivered">Delivered</TabsTrigger>
          </TabsList>

          <TabsContent value={activeFilter} className="mt-4">
            <ShipmentTable 
              shipments={shipments} 
              isLoading={shipmentsLoading || statsLoading}
            />
          </TabsContent>
        </Tabs>
      </div>
    </div>
  );
}
