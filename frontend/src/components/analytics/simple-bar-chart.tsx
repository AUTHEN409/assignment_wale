"use client";

interface BarChartItem {
  label: string;
  value: number;
  valueLabel?: string;
}

export function SimpleBarChart({
  title,
  items,
  emptyLabel = "No data for the selected range.",
}: {
  title: string;
  items: BarChartItem[];
  emptyLabel?: string;
}) {
  const maxVal = items.reduce((m, it) => Math.max(m, it.value), 0);

  return (
    <div className="space-y-2.5" role="img" aria-label={title}>
      {items.length === 0 || maxVal <= 0 ? (
        <p className="text-xs text-muted-foreground">{emptyLabel}</p>
      ) : (
        items.map((it) => {
          const pct = Math.max(4, Math.round((it.value / maxVal) * 100));
          return (
            <div key={it.label} className="space-y-1">
              <div className="flex items-center justify-between text-xs">
                <span className="font-medium truncate pr-2">{it.label}</span>
                <span className="font-mono text-muted-foreground shrink-0">
                  {it.valueLabel ?? it.value}
                </span>
              </div>
              <div className="h-2.5 w-full overflow-hidden rounded-full bg-muted">
                <div
                  className="h-full rounded-full bg-primary transition-all"
                  style={{ width: `${pct}%` }}
                />
              </div>
            </div>
          );
        })
      )}
    </div>
  );
}
