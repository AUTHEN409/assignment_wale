import { Badge } from "@/components/ui/badge";
import type { VendorStatus } from "@/lib/api/profiles";

const statusMeta: Record<
  VendorStatus,
  { label: string; variant: "default" | "lime" | "secondary" | "outline" | "destructive" | "success" | "warning" }
> = {
  DRAFT: { label: "Draft", variant: "secondary" },
  INCOMPLETE: { label: "Incomplete", variant: "outline" },
  SUBMITTED: { label: "Submitted for verification", variant: "warning" },
  UNDER_REVIEW: { label: "Under review", variant: "default" },
  VERIFIED: { label: "Verified", variant: "success" },
  REJECTED: { label: "Rejected", variant: "destructive" },
  SUSPENDED: { label: "Suspended", variant: "destructive" },
};

export function VendorStatusBadge({ status }: { status: VendorStatus }) {
  const meta = statusMeta[status] ?? { label: status, variant: "outline" as const };
  return <Badge variant={meta.variant}>{meta.label}</Badge>;
}
