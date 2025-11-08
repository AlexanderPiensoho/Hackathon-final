import { Check, Clock, MapPin, Package, Truck, Building, CheckCircle, AlertCircle } from "lucide-react";
import { cn } from "../lib/utils";
import type { TimelineEvent } from "../types";

interface ShipmentTimelineProps {
  timeline: TimelineEvent[];
  currentStage: string;
}

// Define the shipment journey stages with icons and descriptions
const SHIPMENT_STAGES = [
  { 
    name: "Order Placed", 
    icon: Package, 
    description: "Order confirmed",
    color: "blue"
  },
  { 
    name: "Picked Up", 
    icon: Truck, 
    description: "Package collected",
    color: "blue"
  },
  { 
    name: "In Transit", 
    icon: Truck, 
    description: "On the way",
    color: "blue"
  },
  { 
    name: "Customs", 
    icon: Building, 
    description: "Customs processing",
    color: "orange"
  },
  { 
    name: "Delivered", 
    icon: MapPin, 
    description: "At destination",
    color: "green"
  },
  { 
    name: "Completed", 
    icon: CheckCircle, 
    description: "Journey complete",
    color: "green"
  }
];

export function ShipmentTimeline({ timeline, currentStage }: ShipmentTimelineProps) {
  // Create a map of stage to timeline event for easy lookup
  const timelineMap = new Map(
    timeline.map((event) => [event.stage, event])
  );

  // Find the index of the current stage - handle different status mappings
  const getCurrentStageIndex = () => {
    // Map status to stages
    const statusToStageMap: Record<string, string> = {
      'order_placed': 'Order Placed',
      'picked_up': 'Picked Up',
      'in_transit': 'In Transit',
      'customs': 'Customs',
      'delivered': 'Delivered',
      'completed': 'Completed',
      'delayed': 'In Transit', // Delayed is still in transit
      'customs_hold': 'Customs', // Customs hold is in customs stage
    };

    // Normalize the current stage
    const normalizedStage = currentStage.toLowerCase().replace(/ /g, '_');
    const mappedStage = statusToStageMap[normalizedStage] || currentStage;
    
    // Find the stage index
    const index = SHIPMENT_STAGES.findIndex(
      (stage) => stage.name.toLowerCase() === mappedStage.toLowerCase()
    );
    
    // If not found, determine based on timeline events
    if (index === -1) {
      // Check timeline for the latest completed stage
      let latestIndex = 0;
      timeline.forEach(event => {
        const eventIndex = SHIPMENT_STAGES.findIndex(
          stage => stage.name.toLowerCase() === event.stage.toLowerCase()
        );
        if (eventIndex > latestIndex) {
          latestIndex = eventIndex;
        }
      });
      return latestIndex;
    }
    
    return index;
  };

  const currentStageIndex = getCurrentStageIndex();
  const isDelayed = currentStage.toLowerCase() === 'delayed';

  return (
    <div className="w-full py-8 px-4">
      <div className="relative">
        {/* Background line */}
        <div className="absolute top-8 left-8 right-8 h-1 bg-gray-200 rounded-full overflow-hidden">
          {/* Progress line with animation */}
          <div
            className={cn(
              "absolute top-0 left-0 h-full rounded-full transition-all duration-700 ease-out",
              isDelayed 
                ? "bg-gradient-to-r from-red-400 to-red-500" 
                : "bg-gradient-to-r from-blue-400 to-blue-600"
            )}
            style={{
              width: `${Math.max(0, (currentStageIndex / (SHIPMENT_STAGES.length - 1)) * 100)}%`,
            }}
          >
            {/* Animated shine effect */}
            <div className="absolute inset-0 bg-gradient-to-r from-transparent via-white/30 to-transparent animate-shine" />
          </div>
        </div>

        {/* Timeline stages */}
        <div className="relative flex justify-between">
          {SHIPMENT_STAGES.map((stage, index) => {
            const event = timelineMap.get(stage.name);
            const isCompleted = index < currentStageIndex;
            const isCurrent = index === currentStageIndex;
            const isFuture = index > currentStageIndex;
            const Icon = stage.icon;

            // Determine colors based on state
            const getIconClasses = () => {
              if (isCompleted) {
                return "border-blue-600 bg-blue-600 text-white shadow-lg";
              }
              if (isCurrent) {
                if (isDelayed) {
                  return "border-red-500 bg-white text-red-500 ring-4 ring-red-100 shadow-xl";
                }
                return "border-blue-600 bg-white text-blue-600 ring-4 ring-blue-100 shadow-xl";
              }
              return "border-gray-300 bg-white text-gray-400";
            };

            return (
              <div
                key={stage.name}
                className="flex flex-col items-center relative"
                style={{ width: `${100 / SHIPMENT_STAGES.length}%` }}
              >
                {/* Pulse animation for current stage */}
                {isCurrent && (
                  <div className="absolute -inset-2">
                    <div className={cn(
                      "absolute inset-0 rounded-full opacity-20 animate-ping",
                      isDelayed ? "bg-red-400" : "bg-blue-400"
                    )} />
                  </div>
                )}

                {/* Stage icon container */}
                <div
                  className={cn(
                    "relative z-10 flex h-16 w-16 items-center justify-center rounded-full border-4 transition-all duration-500",
                    getIconClasses()
                  )}
                >
                  {/* Show different icon based on state */}
                  {isCompleted ? (
                    <Check className="h-6 w-6" />
                  ) : isCurrent && isDelayed ? (
                    <AlertCircle className="h-6 w-6" />
                  ) : (
                    <Icon className="h-6 w-6" />
                  )}
                </div>

                {/* Stage label and info */}
                <div className="mt-3 text-center w-full">
                  <p
                    className={cn(
                      "text-sm font-semibold transition-colors",
                      isCompleted && "text-blue-700",
                      isCurrent && isDelayed && "text-red-600",
                      isCurrent && !isDelayed && "text-blue-600",
                      isFuture && "text-gray-400"
                    )}
                  >
                    {stage.name}
                  </p>
                  
                  {/* Stage description */}
                  <p className={cn(
                    "text-xs mt-1 transition-colors",
                    isCurrent ? "text-gray-700 font-medium" : "text-gray-500"
                  )}>
                    {isCurrent && isDelayed ? "Delayed" : stage.description}
                  </p>

                  {/* Timestamp and location from timeline */}
                  {event && (
                    <div className="mt-2 space-y-0.5">
                      <p className="text-xs text-gray-600 font-medium">
                        {new Date(event.timestamp).toLocaleDateString("en-US", {
                          month: "short",
                          day: "numeric",
                          hour: "2-digit",
                          minute: "2-digit",
                        })}
                      </p>
                      {event.location && (
                        <p className="text-xs text-gray-500 truncate px-2">
                          {event.location}
                        </p>
                      )}
                    </div>
                  )}
                  
                  {/* Show "Current" badge for current stage */}
                  {isCurrent && (
                    <div className="mt-2">
                      <span className={cn(
                        "inline-block px-2 py-1 text-xs font-bold rounded-full",
                        isDelayed 
                          ? "bg-red-100 text-red-700"
                          : "bg-blue-100 text-blue-700"
                      )}>
                        {isDelayed ? "DELAYED" : "CURRENT"}
                      </span>
                    </div>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}
