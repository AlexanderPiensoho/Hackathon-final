import type { Route } from "./+types/shipment-detail";
import ShipmentDetail from "~/pages/ShipmentDetail";

export function meta({ params }: Route.MetaArgs) {
  return [
    { title: `Shipment ${params.id} - Tracking Details` },
    { name: "description", content: "View detailed shipment tracking information" },
  ];
}

export default ShipmentDetail;
