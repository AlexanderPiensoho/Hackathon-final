import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "./ui/table";
import { Badge } from "./ui/badge";
import { Button } from "./ui/button";
import { AlertCircle, Eye } from "lucide-react";
import { useNavigate } from "react-router";
import type { Shipment, Status } from "../types";

interface ShipmentTableProps {
  shipments: Shipment[];
  isLoading?: boolean;
}

const statusConfig: Record<Status, { label: string; variant: "default" | "secondary" | "destructive" | "outline" }> = {
  in_transit: { label: "In Transit", variant: "default" },
  customs: { label: "Customs", variant: "secondary" },
  delivered: { label: "Delivered", variant: "outline" },
  delayed: { label: "Delayed", variant: "destructive" },
};

export function ShipmentTable({ shipments, isLoading = false }: ShipmentTableProps) {
  const navigate = useNavigate();

  if (isLoading) {
    return (
      <div className="rounded-md border">
        <div className="p-8 text-center text-muted-foreground">
          Loading shipments...
        </div>
      </div>
    );
  }

  if (shipments.length === 0) {
    return (
      <div className="rounded-md border">
        <div className="p-8 text-center text-muted-foreground">
          No shipments found. Create a demo shipment to get started.
        </div>
      </div>
    );
  }

  return (
    <div className="rounded-md border">
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>Tracking Number</TableHead>
            <TableHead>Supplier Location</TableHead>
            <TableHead>Destination</TableHead>
            <TableHead>Current Location</TableHead>
            <TableHead>Status</TableHead>
            <TableHead className="text-center">Issues</TableHead>
            <TableHead className="text-right">Actions</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {shipments.map((shipment) => {
            const statusInfo = statusConfig[shipment.status];
            return (
              <TableRow key={shipment.id}>
                <TableCell className="font-medium">
                  {shipment.tracking_number}
                </TableCell>
                <TableCell>{shipment.supplier.location}</TableCell>
                <TableCell>
                  {shipment.destination.city}, {shipment.destination.country}
                </TableCell>
                <TableCell>{shipment.current_location}</TableCell>
                <TableCell>
                  <Badge variant={statusInfo.variant}>
                    {statusInfo.label}
                  </Badge>
                </TableCell>
                <TableCell className="text-center">
                  {shipment.has_issues && (
                    <AlertCircle className="h-5 w-5 text-red-500 inline-block" />
                  )}
                </TableCell>
                <TableCell className="text-right">
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => navigate(`/shipments/${shipment.id}`)}
                  >
                    <Eye className="h-4 w-4 mr-2" />
                    View Details
                  </Button>
                </TableCell>
              </TableRow>
            );
          })}
        </TableBody>
      </Table>
    </div>
  );
}
