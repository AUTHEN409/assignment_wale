import { DashboardPlaceholder } from "@/components/shared/dashboard-placeholder";

export default function ClientPortalPage() {
  return (
    <DashboardPlaceholder
      portal="client"
      portalLabel="Client Portal"
      pageTitle="Client Dashboard"
      description="This placeholder verifies the responsive dashboard shell for students and academic clients. Booking requests, file uploads, and messaging will be added in future phases."
      plannedModules={["Service Discovery", "Active Requests", "Deliverables & Reviews"]}
    />
  );
}
