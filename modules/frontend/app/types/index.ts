/**
 * TypeScript types matching backend models
 */

// Enums
export enum Status {
  IN_TRANSIT = "in_transit",
  CUSTOMS = "customs",
  DELIVERED = "delivered",
  DELAYED = "delayed",
}

export enum CustomsStatus {
  PENDING = "pending",
  CLEARED = "cleared",
  HOLD = "hold",
}

export enum IssueType {
  CUSTOMS_HOLD = "customs_hold",
  SHIPMENT_DELAY = "shipment_delay",
  DOCUMENTATION_ISSUE = "documentation_issue",
}

export enum IssueStatus {
  PENDING = "pending",
  RESOLVED = "resolved",
  ESCALATED = "escalated",
  AUTO_RESOLVED = "auto_resolved",
}

// Nested models
export interface SupplierInfo {
  name: string;
  location: string;
  contact: string;
}

export interface DestinationInfo {
  country: string;
  city: string;
  address: string;
}

export interface TimelineEvent {
  stage: string;
  timestamp: string;
  location: string;
}

export interface ResolutionOption {
  id: string;
  title: string;
  description: string;
  cost?: number;
  estimated_time?: string;
}

// Main models
export interface Shipment {
  id: string;
  tracking_number: string;
  supplier: SupplierInfo;
  destination: DestinationInfo;
  status: Status;
  customs_status: CustomsStatus;
  current_location: string;
  timeline: TimelineEvent[];
  has_issues: boolean;
  created_at: string;
  estimated_delivery?: string;
  workflow_id?: string;
}

export interface Issue {
  id: string;
  shipment_id: string;
  type: IssueType;
  description: string;
  status: IssueStatus;
  resolution_options: ResolutionOption[];
  selected_option?: string;
  created_at: string;
  resolved_at?: string;
}

export interface Event {
  id: string;
  shipment_id: string;
  event_type: string;
  description: string;
  timestamp: string;
  metadata?: Record<string, any>;
}

// Response models
export interface DashboardStats {
  total_shipments: number;
  in_transit: number;
  delivered: number;
  issues_count: number;
  pending_issues: number;
  resolved_issues: number;
  customs_pending: number;
  customs_cleared: number;
}

export interface ShipmentsListResponse {
  shipments: Shipment[];
  total: number;
}

export interface IssuesListResponse {
  issues: Issue[];
  total: number;
}

// Request models
export interface CreateShipmentRequest {
  tracking_number: string;
  supplier: SupplierInfo;
  destination: DestinationInfo;
  current_location: string;
  estimated_delivery?: string;
}

export interface ResolveIssueRequest {
  selected_option: string;
}

export interface ResolveIssueResponse {
  id: string;
  status: IssueStatus;
  selected_option: string;
  resolved_at: string;
  message: string;
}

// SSE Event types
export interface SSEShipmentEvent {
  id: string;
  tracking_number: string;
  status: Status;
  customs_status: CustomsStatus;
  current_location: string;
  has_issues: boolean;
  timeline: TimelineEvent[];
  estimated_delivery?: string;
}

export interface SSEUpdateEvent {
  id: string;
  shipment_id: string;
  event_type: string;
  description: string;
  timestamp: string;
  metadata?: Record<string, any>;
}

// Workflow Status types
export interface WorkflowStatus {
  stage: string;
  status: "running" | "paused" | "retrying" | "completed" | "failed" | "needs_human_intervention" | "not_started";
  retry_count: number;
  workflow_type: string;
}
