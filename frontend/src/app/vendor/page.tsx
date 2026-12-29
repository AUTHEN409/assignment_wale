import { DashboardPlaceholder } from "@/components/shared/dashboard-placeholder";

export default function VendorPortalPage() {
  return (
    <DashboardPlaceholder
      portal="vendor"
      portalLabel="Vendor Portal"
      pageTitle="Vendor Dashboard"
      description="This placeholder verifies the responsive dashboard shell for verified tutors and specialists. Listings, proposals, and payout tracking will be added in future phases."
      plannedModules={["Service Listings", "Client Assignments", "Earnings & Payouts"]}
    />
  );
}
