"use client";

import * as React from "react";
import { Megaphone, X } from "lucide-react";

import { apiRequest } from "@/lib/api/client";

interface AnnouncementItem {
  id: string;
  title: string;
  body: string;
  target_audience: string;
  is_active: boolean;
  created_at: string;
}

export function AnnouncementsBanner() {
  const [items, setItems] = React.useState<AnnouncementItem[]>([]);
  const [dismissedIds, setDismissedIds] = React.useState<Record<string, boolean>>({});

  React.useEffect(() => {
    let active = true;
    apiRequest<AnnouncementItem[]>("/announcements")
      .then((rows) => {
        if (active && Array.isArray(rows)) {
          setItems(rows);
        }
      })
      .catch(() => {
        // Non-blocking operational banner: never break the workspace if announcements fail.
      });
    return () => {
      active = false;
    };
  }, []);

  const visible = items.filter((a) => !dismissedIds[a.id]);
  if (visible.length === 0) return null;

  return (
    <div className="space-y-2" aria-label="Platform announcements">
      {visible.map((ann) => (
        <div
          key={ann.id}
          role="status"
          className="flex items-start justify-between gap-3 rounded-lg border border-primary/30 bg-primary/5 px-4 py-3 text-sm"
        >
          <div className="flex items-start gap-2.5">
            <Megaphone className="mt-0.5 h-4 w-4 shrink-0 text-primary" aria-hidden="true" />
            <div>
              <p className="font-semibold text-foreground">{ann.title}</p>
              <p className="mt-0.5 whitespace-pre-wrap text-muted-foreground">{ann.body}</p>
            </div>
          </div>
          <button
            type="button"
            aria-label={`Dismiss announcement ${ann.title}`}
            onClick={() => setDismissedIds((prev) => ({ ...prev, [ann.id]: true }))}
            className="rounded p-1 text-muted-foreground hover:bg-secondary hover:text-foreground"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
      ))}
    </div>
  );
}
