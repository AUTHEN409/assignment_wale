import { Badge } from "@/components/ui/badge";
import type { OrderStatus } from "@/lib/api/orders";

const STATUS_LABELS: Record<OrderStatus, string> = {
  CONFIRMED: "Confirmed",
  AWAITING_MATERIAL: "Awaiting Material",
  MATERIAL_PICKUP_SCHEDULED: "Pickup Scheduled",
  MATERIAL_IN_TRANSIT: "Material In Transit",
  MATERIAL_RECEIVED: "Material Received",
  IN_PROGRESS: "In Progress",
  SUBMITTED: "Submitted",
  REVISION_REQUESTED: "Revision Requested",
  COMPLETED: "Completed",
  CANCEL_REQUESTED: "Cancel Requested",
  CANCELLED: "Cancelled",
  DISPUTED: "Disputed",
};

export function formatOrderStatus(status: string): string {
  return STATUS_LABELS[status as OrderStatus] ?? status.replaceAll("_", " ");
}

export function OrderStatusBadge({
  status,
  isOverdue = false,
}: {
  status: string;
  isOverdue?: boolean;
}) {
  const variant =
    status === "COMPLETED"
      ? "default"
      : status === "DISPUTED" || status === "CANCELLED" || status === "CANCEL_REQUESTED"
        ? "destructive"
        : status === "SUBMITTED" || status === "IN_PROGRESS"
          ? "secondary"
          : "outline";

  return (
    <span className="inline-flex flex-wrap items-center gap-1.5">
      <Badge variant={variant}>{formatOrderStatus(status)}</Badge>
      {isOverdue ? <Badge variant="destructive">Overdue</Badge> : null}
    </span>
  );
}
