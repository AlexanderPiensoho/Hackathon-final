import type { Route } from "./+types/home";
import Dashboard from "~/pages/Dashboard";

export function meta({}: Route.MetaArgs) {
  return [
    { title: "Shipment Tracking Dashboard" },
    { name: "description", content: "Monitor and manage your shipments in real-time" },
  ];
}

export default function Home() {
  return <Dashboard />;
}
