import { useEffect, useRef } from "react";
import { Activity, AlertCircle, CheckCircle, Info } from "lucide-react";
import { cn } from "../lib/utils";
import { Card } from "./ui/card";
import { ScrollArea } from "./ui/scroll-area";
import { useSSE } from "../hooks/useSSE";
import type { Event } from "../types";

interface EventStreamProps {
  shipmentId: string;
  onNewEvent?: (event: Event) => void;
}

export function EventStream({ shipmentId, onNewEvent }: EventStreamProps) {
  const scrollAreaRef = useRef<HTMLDivElement>(null);

  // Use the custom SSE hook for real-time events
  const { events, isConnected, status, error: sseError } = useSSE(shipmentId, {
    onEvent: onNewEvent,
    autoReconnect: true,
  });

  // Auto-scroll to top when new events arrive
  useEffect(() => {
    if (scrollAreaRef.current) {
      scrollAreaRef.current.scrollTop = 0;
    }
  }, [events]);

  const error = sseError ? sseError.message : null;

  const getEventIcon = (eventType: string) => {
    switch (eventType) {
      case "status_change":
        return <CheckCircle className="h-4 w-4 text-green-600" />;
      case "location_update":
        return <Activity className="h-4 w-4 text-blue-600" />;
      case "issue_created":
      case "issue_escalated":
        return <AlertCircle className="h-4 w-4 text-red-600" />;
      case "issue_resolved":
        return <CheckCircle className="h-4 w-4 text-green-600" />;
      default:
        return <Info className="h-4 w-4 text-gray-600" />;
    }
  };

  const formatTimestamp = (timestamp: string) => {
    const date = new Date(timestamp);
    const now = new Date();
    const diff = now.getTime() - date.getTime();
    const seconds = Math.floor(diff / 1000);
    const minutes = Math.floor(seconds / 60);
    const hours = Math.floor(minutes / 60);

    if (seconds < 60) {
      return "just now";
    } else if (minutes < 60) {
      return `${minutes}m ago`;
    } else if (hours < 24) {
      return `${hours}h ago`;
    } else {
      return date.toLocaleDateString("en-US", {
        month: "short",
        day: "numeric",
        hour: "2-digit",
        minute: "2-digit",
      });
    }
  };

  return (
    <Card className="p-6">
      <div className="mb-4 flex items-center justify-between">
        <h3 className="text-lg font-semibold">Live Event Stream</h3>
        <div className="flex items-center gap-2">
          <div
            className={cn(
              "h-2 w-2 rounded-full",
              isConnected ? "bg-green-500" : "bg-red-500"
            )}
          />
          <span className="text-sm text-gray-500">
            {isConnected ? "Connected" : "Disconnected"}
          </span>
        </div>
      </div>

      {error && (
        <div className="mb-4 rounded-md bg-red-50 p-3 text-sm text-red-800">
          {error}
        </div>
      )}

      <ScrollArea className="h-96" ref={scrollAreaRef}>
        {events.length === 0 ? (
          <div className="flex h-full items-center justify-center text-gray-500">
            <p className="text-sm">Waiting for events...</p>
          </div>
        ) : (
          <div className="space-y-3">
            {events.map((event, index) => (
              <div
                key={event.id || `event-${index}`}
                className={cn(
                  "rounded-lg border p-4 transition-all duration-300",
                  index === 0 && "border-blue-200 bg-blue-50"
                )}
              >
                <div className="flex items-start gap-3">
                  <div className="mt-0.5">{getEventIcon(event.event_type)}</div>
                  <div className="flex-1">
                    <div className="flex items-start justify-between gap-2">
                      <p className="font-medium text-gray-900">
                        {event.event_type
                          .split("_")
                          .map(
                            (word) =>
                              word.charAt(0).toUpperCase() + word.slice(1)
                          )
                          .join(" ")}
                      </p>
                      <span className="text-xs text-gray-500">
                        {formatTimestamp(event.timestamp)}
                      </span>
                    </div>
                    <p className="mt-1 text-sm text-gray-600">
                      {event.description}
                    </p>
                    {event.metadata && Object.keys(event.metadata).length > 0 && (
                      <div className="mt-2 rounded bg-gray-50 p-2 text-xs text-gray-600">
                        <pre className="overflow-x-auto">
                          {JSON.stringify(event.metadata, null, 2)}
                        </pre>
                      </div>
                    )}
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </ScrollArea>
    </Card>
  );
}
