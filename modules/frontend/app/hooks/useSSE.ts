import { useEffect, useState, useRef, useCallback } from "react";
import type { Event, SSEShipmentEvent, SSEUpdateEvent } from "../types";

export type ConnectionStatus = "connecting" | "connected" | "disconnected" | "error";

export interface UseSSEOptions {
  /**
   * Callback fired when a new event is received
   */
  onEvent?: (event: Event) => void;
  
  /**
   * Callback fired when initial shipment data is received
   */
  onShipmentData?: (data: SSEShipmentEvent) => void;
  
  /**
   * Callback fired when connection status changes
   */
  onStatusChange?: (status: ConnectionStatus) => void;
  
  /**
   * Callback fired when an error occurs
   */
  onError?: (error: Error) => void;
  
  /**
   * Whether to automatically reconnect on disconnect
   * @default true
   */
  autoReconnect?: boolean;
  
  /**
   * Maximum number of reconnection attempts
   * @default 5
   */
  maxReconnectAttempts?: number;
  
  /**
   * Delay between reconnection attempts in milliseconds
   * @default 3000
   */
  reconnectDelay?: number;
}

export interface UseSSEReturn {
  /**
   * Array of received events in reverse chronological order
   */
  events: Event[];
  
  /**
   * Current connection status
   */
  status: ConnectionStatus;
  
  /**
   * Whether the connection is currently active
   */
  isConnected: boolean;
  
  /**
   * Last error that occurred, if any
   */
  error: Error | null;
  
  /**
   * Manually reconnect to the SSE endpoint
   */
  reconnect: () => void;
  
  /**
   * Manually disconnect from the SSE endpoint
   */
  disconnect: () => void;
  
  /**
   * Clear all received events
   */
  clearEvents: () => void;
}

/**
 * Custom React hook for establishing and managing Server-Sent Events (SSE) connections
 * 
 * @param shipmentId - The ID of the shipment to connect to
 * @param options - Configuration options for the SSE connection
 * @returns Object containing events, connection status, and control methods
 * 
 * @example
 * ```tsx
 * const { events, isConnected, status } = useSSE(shipmentId, {
 *   onEvent: (event) => console.log('New event:', event),
 *   autoReconnect: true,
 * });
 * ```
 */
export function useSSE(
  shipmentId: string,
  options: UseSSEOptions = {}
): UseSSEReturn {
  const {
    onEvent,
    onShipmentData,
    onStatusChange,
    onError,
    autoReconnect = true,
    maxReconnectAttempts = 5,
    reconnectDelay = 3000,
  } = options;

  const [events, setEvents] = useState<Event[]>([]);
  const [status, setStatus] = useState<ConnectionStatus>("disconnected");
  const [error, setError] = useState<Error | null>(null);
  
  const eventSourceRef = useRef<EventSource | null>(null);
  const reconnectAttemptsRef = useRef<number>(0);
  const reconnectTimeoutRef = useRef<NodeJS.Timeout | null>(null);
  const isManualDisconnectRef = useRef<boolean>(false);

  // Update status and notify callback
  const updateStatus = useCallback((newStatus: ConnectionStatus) => {
    setStatus(newStatus);
    onStatusChange?.(newStatus);
  }, [onStatusChange]);

  // Handle connection errors
  const handleError = useCallback((err: Error) => {
    setError(err);
    onError?.(err);
    updateStatus("error");
  }, [onError, updateStatus]);

  // Add a new event to the events array
  const addEvent = useCallback((event: Event) => {
    setEvents((prevEvents) => {
      // Add at the beginning for reverse chronological order
      const updatedEvents = [event, ...prevEvents];
      // Limit to last 100 events to prevent memory issues
      return updatedEvents.slice(0, 100);
    });
    onEvent?.(event);
  }, [onEvent]);

  // Clear all events
  const clearEvents = useCallback(() => {
    setEvents([]);
  }, []);

  // Connect to SSE endpoint
  const connect = useCallback(() => {
    // Don't connect if already connected
    if (eventSourceRef.current) {
      return;
    }

    updateStatus("connecting");
    isManualDisconnectRef.current = false;

    const API_BASE_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";
    const url = `${API_BASE_URL}/shipments/${shipmentId}/events`;

    try {
      const eventSource = new EventSource(url);
      eventSourceRef.current = eventSource;

      // Connection opened
      eventSource.onopen = () => {
        console.log(`[useSSE] Connected to shipment ${shipmentId}`);
        updateStatus("connected");
        setError(null);
        reconnectAttemptsRef.current = 0; // Reset reconnect attempts on successful connection
      };

      // Handle initial shipment data
      eventSource.addEventListener("shipment", (event) => {
        try {
          const data = JSON.parse(event.data) as SSEShipmentEvent;
          console.log("[useSSE] Received shipment data:", data);
          onShipmentData?.(data);
        } catch (err) {
          console.error("[useSSE] Failed to parse shipment event:", err);
          handleError(new Error("Failed to parse shipment data"));
        }
      });

      // Handle update events
      eventSource.addEventListener("update", (event) => {
        try {
          const eventData = JSON.parse(event.data) as SSEUpdateEvent;
          console.log("[useSSE] Received update event:", eventData);
          
          // Convert to Event type and add to array
          const newEvent: Event = {
            id: eventData.id,
            shipment_id: eventData.shipment_id,
            event_type: eventData.event_type,
            description: eventData.description,
            timestamp: eventData.timestamp,
            metadata: eventData.metadata,
          };
          
          addEvent(newEvent);
        } catch (err) {
          console.error("[useSSE] Failed to parse update event:", err);
          handleError(new Error("Failed to parse update event"));
        }
      });

      // Handle status change events
      eventSource.addEventListener("status_change", (event) => {
        try {
          const data = JSON.parse(event.data);
          console.log("[useSSE] Status change:", data);
          
          // Create an event from status change
          const statusEvent: Event = {
            id: `status-${Date.now()}`,
            shipment_id: shipmentId,
            event_type: "status_change",
            description: `Status changed to ${data.status}`,
            timestamp: new Date().toISOString(),
            metadata: data,
          };
          
          addEvent(statusEvent);
        } catch (err) {
          console.error("[useSSE] Failed to parse status_change event:", err);
          handleError(new Error("Failed to parse status change event"));
        }
      });

      // Handle errors
      eventSource.onerror = (err) => {
        console.error("[useSSE] Connection error:", err);
        updateStatus("error");
        
        // Close the connection
        eventSource.close();
        eventSourceRef.current = null;

        // Attempt reconnection if enabled and not manually disconnected
        if (autoReconnect && !isManualDisconnectRef.current) {
          if (reconnectAttemptsRef.current < maxReconnectAttempts) {
            reconnectAttemptsRef.current += 1;
            console.log(
              `[useSSE] Attempting to reconnect (${reconnectAttemptsRef.current}/${maxReconnectAttempts})...`
            );
            
            reconnectTimeoutRef.current = setTimeout(() => {
              updateStatus("connecting");
              connect();
            }, reconnectDelay);
          } else {
            console.error("[useSSE] Max reconnection attempts reached");
            handleError(
              new Error(`Failed to reconnect after ${maxReconnectAttempts} attempts`)
            );
            updateStatus("disconnected");
          }
        } else {
          updateStatus("disconnected");
        }
      };
    } catch (err) {
      console.error("[useSSE] Failed to create EventSource:", err);
      handleError(
        err instanceof Error ? err : new Error("Failed to establish SSE connection")
      );
    }
  }, [
    shipmentId,
    updateStatus,
    onShipmentData,
    addEvent,
    handleError,
    autoReconnect,
    maxReconnectAttempts,
    reconnectDelay,
  ]);

  // Disconnect from SSE endpoint
  const disconnect = useCallback(() => {
    console.log("[useSSE] Disconnecting...");
    isManualDisconnectRef.current = true;
    
    // Clear any pending reconnection timeout
    if (reconnectTimeoutRef.current) {
      clearTimeout(reconnectTimeoutRef.current);
      reconnectTimeoutRef.current = null;
    }
    
    // Close the EventSource connection
    if (eventSourceRef.current) {
      eventSourceRef.current.close();
      eventSourceRef.current = null;
    }
    
    updateStatus("disconnected");
    reconnectAttemptsRef.current = 0;
  }, [updateStatus]);

  // Manually trigger reconnection
  const reconnect = useCallback(() => {
    console.log("[useSSE] Manual reconnect triggered");
    disconnect();
    reconnectAttemptsRef.current = 0;
    isManualDisconnectRef.current = false;
    connect();
  }, [connect, disconnect]);

  // Connect on mount and when shipmentId changes
  useEffect(() => {
    if (shipmentId) {
      connect();
    }

    // Cleanup on unmount or when shipmentId changes
    return () => {
      disconnect();
    };
  }, [shipmentId]); // Only depend on shipmentId, not connect/disconnect

  return {
    events,
    status,
    isConnected: status === "connected",
    error,
    reconnect,
    disconnect,
    clearEvents,
  };
}
