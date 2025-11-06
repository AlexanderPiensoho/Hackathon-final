import { Check, Clock, MapPin } from "lucide-react";
import { cn } from "../lib/utils";
import type { TimelineEvent } from "../types";

interface ShipmentTimelineProps {
  timeline: TimelineEvent[];
  currentStage: string;
}

// Define the 7 stages of shipment journey
const SHIPMENT_STAGES = [
  "Order Placed",
  "Picked Up",
  "In Transit",
  "Customs",
  "Out for Delivery",
  "Delivered",
  "Completed"
];

export function ShipmentTimeline({ timeline, currentStage }: ShipmentTimelineProps) {
  // Create a map of stage to timeline event for easy lookup
  const timelineMap = new Map(
    timeline.map((event) => [event.stage, event])
  );

  // Find the index of the current stage
  const currentStageIndex = SHIPMENT_STAGES.findIndex(
    (stage) => stage.toLowerCase() === currentStage.toLowerCase()
  );

  return (
    <div className="w-full py-8">
      <div className="relative">
        {/* Progress line */}
        <div className="absolute top-5 left-0 right-0 h-0.5 bg-gray-200">
          <div
            className="absolute top-0 left-0 h-full bg-blue-600 transition-all duration-500"
            style={{
              width: `${(currentStageIndex / (SHIPMENT_STAGES.length - 1)) * 100}%`,
            }}
          />
        </div>

        {/* Timeline stages */}
        <div className="relative flex justify-between">
          {SHIPMENT_STAGES.map((stage, index) => {
            const event = timelineMap.get(stage);
            const isCompleted = index <= currentStageIndex;
            const isCurrent = index === currentStageIndex;
            const isFuture = index > currentStageIndex;

            return (
              <div
                key={stage}
                className="flex flex-col items-center"
                style={{ width: `${100 / SHIPMENT_STAGES.length}%` }}
              >
                {/* Stage icon */}
                <div
                  className={cn(
                    "flex h-10 w-10 items-center justify-center rounded-full border-2 bg-white transition-all duration-300",
                    isCompleted && !isCurrent && "border-blue-600 bg-blue-600 text-white",
                    isCurrent && "border-blue-600 bg-white text-blue-600 ring-4 ring-blue-100",
                    isFuture && "border-gray-300 text-gray-400"
                  )}
                >
                  {isCompleted && !isCurrent ? (
                    <Check className="h-5 w-5" />
                  ) : isCurrent ? (
                    <MapPin className="h-5 w-5" />
                  ) : (
                    <Clock className="h-5 w-5" />
                  )}
                </div>

                {/* Stage label */}
                <div className="mt-3 text-center">
                  <p
                    className={cn(
                      "text-sm font-medium transition-colors",
                      isCompleted && "text-gray-900",
                      isFuture && "text-gray-400"
                    )}
                  >
                    {stage}
                  </p>

                  {/* Timestamp and location */}
                  {event && (
                    <div className="mt-1 space-y-0.5">
                      <p className="text-xs text-gray-500">
                        {new Date(event.timestamp).toLocaleDateString("en-US", {
                          month: "short",
                          day: "numeric",
                          hour: "2-digit",
                          minute: "2-digit",
                        })}
                      </p>
                      {event.location && (
                        <p className="text-xs text-gray-400">{event.location}</p>
                      )}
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
