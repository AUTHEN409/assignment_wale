import { DashboardPlaceholder } from "@/components/shared/dashboard-placeholder";

export default function AdminPortalPage() {
  return (
    <DashboardPlaceholder
      portal="admin"
      portalLabel="Admin Portal"
      pageTitle="Admin Dashboard"
      description="This placeholder verifies the responsive dashboard shell for platform operations. Vendor verification, dispute resolution, and audit logs will be added in future phases."
      plannedModules={["Vendor Verification", "Dispute Resolution", "Audit & Monitoring"]}
    />
  );
}
