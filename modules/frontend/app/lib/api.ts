/**
 * API client for communicating with the backend
 */

import type {
  Shipment,
  Issue,
  DashboardStats,
  ShipmentsListResponse,
  IssuesListResponse,
  CreateShipmentRequest,
  ResolveIssueRequest,
  ResolveIssueResponse,
  SSEShipmentEvent,
  SSEUpdateEvent,
} from "../types";
import { Status, CustomsStatus } from "../types";

// API Configuration
const API_BASE_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

/**
 * Generic fetch wrapper with error handling
 */
async function apiFetch<T>(
  endpoint: string,
  options?: RequestInit
): Promise<T> {
  const url = `${API_BASE_URL}${endpoint}`;
  
  const config: RequestInit = {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...options?.headers,
    },
  };

  const response = await fetch(url, config);

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(
      errorData.detail || `API Error: ${response.status} ${response.statusText}`
    );
  }

  return response.json();
}

/**
 * Dashboard API
 */
export const dashboardApi = {
  /**
   * Get dashboard statistics
   */
  getStats: async (): Promise<DashboardStats> => {
    return apiFetch<DashboardStats>("/dashboard/stats");
  },
};

/**
 * Shipments API
 */
export const shipmentsApi = {
  /**
   * List all shipments with optional filters
   */
  list: async (params?: {
    status?: Status;
    customs_status?: CustomsStatus;
    has_issues?: boolean;
    tracking_number?: string;
  }): Promise<ShipmentsListResponse> => {
    const searchParams = new URLSearchParams();
    if (params?.status) searchParams.append("status", params.status);
    if (params?.customs_status)
      searchParams.append("customs_status", params.customs_status);
    if (params?.has_issues !== undefined)
      searchParams.append("has_issues", params.has_issues.toString());
    if (params?.tracking_number)
      searchParams.append("tracking_number", params.tracking_number);

    const query = searchParams.toString();
    const endpoint = `/shipments${query ? `?${query}` : ""}`;
    return apiFetch<ShipmentsListResponse>(endpoint);
  },

  /**
   * Get a single shipment by ID
   */
  get: async (shipmentId: string): Promise<Shipment> => {
    return apiFetch<Shipment>(`/shipments/${shipmentId}`);
  },

  /**
   * Create a new shipment
   */
  create: async (data: CreateShipmentRequest): Promise<Shipment> => {
    return apiFetch<Shipment>("/shipments", {
      method: "POST",
      body: JSON.stringify(data),
    });
  },
};

/**
 * Issues API
 */
export const issuesApi = {
  /**
   * List all issues
   */
  list: async (): Promise<IssuesListResponse> => {
    return apiFetch<IssuesListResponse>("/issues");
  },

  /**
   * Get a single issue by ID
   */
  get: async (issueId: string): Promise<Issue> => {
    return apiFetch<Issue>(`/issues/${issueId}`);
  },

  /**
   * Resolve an issue with a selected resolution option
   */
  resolve: async (
    issueId: string,
    data: ResolveIssueRequest
  ): Promise<ResolveIssueResponse> => {
    return apiFetch<ResolveIssueResponse>(`/issues/${issueId}/resolve`, {
      method: "POST",
      body: JSON.stringify(data),
    });
  },
};

/**
 * SSE (Server-Sent Events) Connection Helper
 */
export type SSEEventHandler<T = any> = (data: T) => void;

export interface SSEConnectionOptions {
  onShipment?: SSEEventHandler<SSEShipmentEvent>;
  onUpdate?: SSEEventHandler<SSEUpdateEvent>;
  onStatusChange?: SSEEventHandler<any>;
  onError?: (error: Event) => void;
  onOpen?: () => void;
  onClose?: () => void;
}

export class SSEConnection {
  private eventSource: EventSource | null = null;
  private shipmentId: string;
  private options: SSEConnectionOptions;

  constructor(shipmentId: string, options: SSEConnectionOptions = {}) {
    this.shipmentId = shipmentId;
    this.options = options;
  }

  /**
   * Connect to the SSE endpoint
   */
  connect(): void {
    if (this.eventSource) {
      console.warn("SSE connection already exists");
      return;
    }

    const url = `${API_BASE_URL}/shipments/${this.shipmentId}/events`;
    this.eventSource = new EventSource(url);

    // Handle initial shipment data
    this.eventSource.addEventListener("shipment", (event) => {
      try {
        const data = JSON.parse(event.data) as SSEShipmentEvent;
        this.options.onShipment?.(data);
      } catch (error) {
        console.error("Failed to parse shipment event:", error);
      }
    });

    // Handle update events
    this.eventSource.addEventListener("update", (event) => {
      try {
        const data = JSON.parse(event.data) as SSEUpdateEvent;
        this.options.onUpdate?.(data);
      } catch (error) {
        console.error("Failed to parse update event:", error);
      }
    });

    // Handle status change events
    this.eventSource.addEventListener("status_change", (event) => {
      try {
        const data = JSON.parse(event.data);
        this.options.onStatusChange?.(data);
      } catch (error) {
        console.error("Failed to parse status_change event:", error);
      }
    });

    // Handle errors
    this.eventSource.onerror = (error) => {
      console.error("SSE Error:", error);
      this.options.onError?.(error);
    };

    // Handle connection open
    this.eventSource.onopen = () => {
      console.log("SSE connection established");
      this.options.onOpen?.();
    };
  }

  /**
   * Disconnect from the SSE endpoint
   */
  disconnect(): void {
    if (this.eventSource) {
      this.eventSource.close();
      this.eventSource = null;
      this.options.onClose?.();
      console.log("SSE connection closed");
    }
  }

  /**
   * Check if the connection is active
   */
  isConnected(): boolean {
    return (
      this.eventSource !== null &&
      this.eventSource.readyState === EventSource.OPEN
    );
  }

  /**
   * Get the current connection state
   */
  getState(): number {
    return this.eventSource?.readyState ?? EventSource.CLOSED;
  }
}

/**
 * Create an SSE connection for a shipment
 */
export function createSSEConnection(
  shipmentId: string,
  options: SSEConnectionOptions = {}
): SSEConnection {
  return new SSEConnection(shipmentId, options);
}

/**
 * Hook-style SSE connection helper for React
 * Returns a function to start listening and a cleanup function
 */
export function useSSEConnection(
  shipmentId: string,
  options: SSEConnectionOptions = {}
): { connect: () => void; disconnect: () => void } {
  let connection: SSEConnection | null = null;

  const connect = () => {
    if (!connection) {
      connection = new SSEConnection(shipmentId, options);
      connection.connect();
    }
  };

  const disconnect = () => {
    if (connection) {
      connection.disconnect();
      connection = null;
    }
  };

  return { connect, disconnect };
}

/**
 * Workflow API
 */
export const workflowApi = {
  /**
   * Get workflow status for a shipment
   */
  getStatus: async (shipmentId: string): Promise<WorkflowStatus> => {
    return apiFetch<WorkflowStatus>(`/shipments/${shipmentId}/workflow/status`);
  },
};

/**
 * Export all API endpoints
 */
export const api = {
  dashboard: dashboardApi,
  shipments: shipmentsApi,
  issues: issuesApi,
  workflow: workflowApi,
};

export default api;
