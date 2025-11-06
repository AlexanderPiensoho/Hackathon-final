import { type RouteConfig, index, route } from "@react-router/dev/routes";

export default [
  index("routes/home.tsx"),
  route("shipments/:id", "routes/shipment-detail.tsx"),
] satisfies RouteConfig;
