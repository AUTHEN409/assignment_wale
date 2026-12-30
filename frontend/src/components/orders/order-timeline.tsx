import { Clock } from "lucide-react";

import { formatOrderStatus } from "@/components/orders/order-status-badge";
import type { OrderStatusHistoryItem } from "@/lib/api/orders";

export function OrderTimeline({ history }: { history: OrderStatusHistoryItem[] }) {
  if (history.length === 0) {
    return (
      <p className="text-sm text-muted-foreground">No status transitions recorded yet.</p>
    );
  }

  return (
    <ol className="relative space-y-4 border-l border-border pl-5">
      {history.map((item) => (
        <li key={item.id} className="relative">
          <span className="absolute -left-[25px] top-1 flex h-3 w-3 items-center justify-center rounded-full border border-border bg-primary" />
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="text-sm font-medium text-foreground">
              {item.previous_status === "NONE"
                ? `Created as ${formatOrderStatus(item.new_status)}`
                : `${formatOrderStatus(item.previous_status)} → ${formatOrderStatus(item.new_status)}`}
            </p>
            <span className="inline-flex items-center gap-1 text-xs text-muted-foreground">
              <Clock className="h-3 w-3" />
              {new Date(item.created_at).toLocaleString()}
            </span>
          </div>
          <p className="text-xs text-muted-foreground">
            Actor role: <span className="font-mono">{item.actor_role}</span>
          </p>
          {item.reason ? (
            <p className="mt-1 text-sm text-muted-foreground">{item.reason}</p>
          ) : null}
        </li>
      ))}
    </ol>
  );
}
