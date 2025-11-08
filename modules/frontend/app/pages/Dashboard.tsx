import { useState, useEffect, useRef } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { Button } from "../components/ui/button";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "../components/ui/tabs";
import { StatCard } from "../components/StatCard";
import { ShipmentTable } from "../components/ShipmentTable";
import { Badge } from "../components/ui/badge";
import { 
  Package, 
  Truck, 
  AlertTriangle, 
  CheckCircle, 
  Plus,
  Zap,
  ExternalLink
} from "lucide-react";
import { api } from "../lib/api";
import type { Status, CreateShipmentRequest } from "../types";
import { toast } from "sonner";

type FilterTab = "all" | "in_transit" | "issues" | "delivered";

export default function Dashboard() {
  const [activeFilter, setActiveFilter] = useState<FilterTab>("all");
  const [fastForwardMode, setFastForwardMode] = useState(false);
  const queryClient = useQueryClient();
  const previousPendingIssuesRef = useRef<number | null>(null);
  const previousDeliveredRef = useRef<number | null>(null);

  // Handle keyboard shortcuts
  useEffect(() => {
    const handleKeyPress = (e: KeyboardEvent) => {
      // Only trigger if not in input field
      if (e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement) {
        return;
      }

      switch (e.key.toLowerCase()) {
        case '1':
          setActiveFilter("all");
          break;
        case '2':
          setActiveFilter("in_transit");
          break;
        case '3':
          setActiveFilter("issues");
          break;
        case '4':
          setActiveFilter("delivered");
          break;
        case 'n':
          if (e.ctrlKey || e.metaKey) {
            e.preventDefault();
            handleCreateDemoShipment();
          }
          break;
        case 'f':
          if (e.ctrlKey || e.metaKey) {
            e.preventDefault();
            setFastForwardMode(!fastForwardMode);
            toast.info(`Fast Forward Mode ${!fastForwardMode ? "Enabled" : "Disabled"}`);
          }
          break;
        case 't':
          if (e.ctrlKey || e.metaKey) {
            e.preventDefault();
            window.open('http://localhost:8233', '_blank');
          }
          break;
        case '?':
          showKeyboardShortcuts();
          break;
      }
    };

    window.addEventListener('keydown', handleKeyPress);
    return () => window.removeEventListener('keydown', handleKeyPress);
  }, [fastForwardMode]);

  const showKeyboardShortcuts = () => {
    toast.info("Keyboard Shortcuts", {
      description: (
        <div className="text-sm space-y-1 mt-2">
          <div><kbd className="px-2 py-1 bg-gray-100 dark:bg-gray-700 rounded text-xs">1-4</kbd> Switch tabs</div>
          <div><kbd className="px-2 py-1 bg-gray-100 dark:bg-gray-700 rounded text-xs">Cmd/Ctrl+N</kbd> New shipment</div>
          <div><kbd className="px-2 py-1 bg-gray-100 dark:bg-gray-700 rounded text-xs">Cmd/Ctrl+F</kbd> Toggle fast-forward</div>
          <div><kbd className="px-2 py-1 bg-gray-100 dark:bg-gray-700 rounded text-xs">Cmd/Ctrl+T</kbd> Open Temporal UI</div>
          <div><kbd className="px-2 py-1 bg-gray-100 dark:bg-gray-700 rounded text-xs">?</kbd> Show shortcuts</div>
        </div>
      ),
      duration: 10000,
    });
  };

  // Fetch dashboard stats
  const { data: stats, isLoading: statsLoading } = useQuery({
    queryKey: ["dashboard-stats"],
    queryFn: () => api.dashboard.getStats(),
    refetchInterval: 5000, // Refresh every 5 seconds for real-time updates
  });

  // Monitor for new deliveries and show notification
  useEffect(() => {
    if (stats?.delivered !== undefined) {
      if (
        previousDeliveredRef.current !== null &&
        stats.delivered > previousDeliveredRef.current
      ) {
        toast.success("🎉 Shipment Delivered!", {
          description: "A shipment has been successfully delivered!",
          icon: <CheckCircle className="h-5 w-5" />,
          duration: 5000,
        });
      }
      previousDeliveredRef.current = stats.delivered;
    }
  }, [stats?.delivered]);

  // Monitor for new issues and show notifications with sound/visual alerts
  useEffect(() => {
    if (stats?.pending_issues !== undefined) {
      // Only show notification if we have a previous value and the count increased
      if (
        previousPendingIssuesRef.current !== null &&
        stats.pending_issues > previousPendingIssuesRef.current
      ) {
        const newIssuesCount = stats.pending_issues - previousPendingIssuesRef.current;
        
        // Play alert sound (browser beep)
        if (typeof window !== 'undefined' && window.AudioContext) {
          const audioContext = new AudioContext();
          const oscillator = audioContext.createOscillator();
          const gainNode = audioContext.createGain();
          
          oscillator.connect(gainNode);
          gainNode.connect(audioContext.destination);
          
          oscillator.frequency.value = 800;
          oscillator.type = 'sine';
          
          gainNode.gain.setValueAtTime(0.3, audioContext.currentTime);
          gainNode.gain.exponentialRampToValueAtTime(0.01, audioContext.currentTime + 0.5);
          
          oscillator.start(audioContext.currentTime);
          oscillator.stop(audioContext.currentTime + 0.5);
        }
        
        toast.error("⚠️ New Issue Detected!", {
          description: `${newIssuesCount} ${newIssuesCount === 1 ? "issue" : "issues"} requiring attention`,
          icon: <AlertTriangle className="h-5 w-5 animate-pulse" />,
          action: {
            label: "View Issues",
            onClick: () => setActiveFilter("issues"),
          },
          duration: 8000,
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
        description: (
          <div className="space-y-1">
            <div>Tracking: <strong>{newShipment.tracking_number}</strong></div>
            <div className="text-xs text-muted-foreground">
              Workflow ID: {newShipment.workflow_id || 'N/A'}
            </div>
          </div>
        ),
        duration: 5000,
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
        <div className="flex gap-2">
          <Button
            variant={fastForwardMode ? "default" : "outline"}
            size="sm"
            onClick={() => {
              setFastForwardMode(!fastForwardMode);
              toast.info(`Fast Forward Mode ${!fastForwardMode ? "Enabled ⚡" : "Disabled"}`, {
                description: !fastForwardMode ? "Activities will complete faster for demo" : "Activities will run at normal speed",
              });
            }}
            title="Toggle Fast Forward Mode (Ctrl/Cmd+F)"
          >
            <Zap className={`h-4 w-4 mr-2 ${fastForwardMode ? 'animate-pulse' : ''}`} />
            {fastForwardMode ? "Fast Forward ON" : "Fast Forward OFF"}
          </Button>
          <Button
            variant="outline"
            size="sm"
            onClick={() => window.open('http://localhost:8233', '_blank')}
            title="Open Temporal UI (Ctrl/Cmd+T)"
          >
            <ExternalLink className="h-4 w-4 mr-2" />
            Temporal UI
          </Button>
          <Button 
            onClick={handleCreateDemoShipment}
            disabled={createShipmentMutation.isPending}
            title="Create Demo Shipment (Ctrl/Cmd+N)"
          >
            <Plus className="h-4 w-4 mr-2" />
            {createShipmentMutation.isPending ? "Creating..." : "Create Demo Shipment"}
          </Button>
          <Button
            variant="ghost"
            size="sm"
            onClick={showKeyboardShortcuts}
            title="Show Keyboard Shortcuts"
          >
            <span className="text-lg">?</span>
          </Button>
        </div>
      </div>

      {/* Fast Forward Mode Banner */}
      {fastForwardMode && (
        <div className="bg-yellow-50 dark:bg-yellow-900/20 border border-yellow-200 dark:border-yellow-800 rounded-lg p-4">
          <div className="flex items-center gap-2">
            <Zap className="h-5 w-5 text-yellow-600 dark:text-yellow-400 animate-pulse" />
            <div className="flex-1">
              <p className="text-sm font-medium text-yellow-900 dark:text-yellow-200">
                Fast Forward Mode Active
              </p>
              <p className="text-xs text-yellow-700 dark:text-yellow-300 mt-1">
                New shipments will complete activities in ~10% of normal time for quick demo testing
              </p>
            </div>
            <Badge variant="outline" className="bg-yellow-100 dark:bg-yellow-800/30 text-yellow-800 dark:text-yellow-200 border-yellow-300 dark:border-yellow-700">
              Demo Mode
            </Badge>
          </div>
        </div>
      )}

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
            <TabsTrigger value="all">
              All Shipments
              <kbd className="ml-2 hidden md:inline-block px-1.5 py-0.5 text-xs bg-gray-100 dark:bg-gray-700 rounded">1</kbd>
            </TabsTrigger>
            <TabsTrigger value="in_transit">
              In Transit
              <kbd className="ml-2 hidden md:inline-block px-1.5 py-0.5 text-xs bg-gray-100 dark:bg-gray-700 rounded">2</kbd>
            </TabsTrigger>
            <TabsTrigger value="issues">
              Issues
              <kbd className="ml-2 hidden md:inline-block px-1.5 py-0.5 text-xs bg-gray-100 dark:bg-gray-700 rounded">3</kbd>
            </TabsTrigger>
            <TabsTrigger value="delivered">
              Delivered
              <kbd className="ml-2 hidden md:inline-block px-1.5 py-0.5 text-xs bg-gray-100 dark:bg-gray-700 rounded">4</kbd>
            </TabsTrigger>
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
