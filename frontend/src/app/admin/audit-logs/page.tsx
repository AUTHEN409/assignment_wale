"use client";

import * as React from "react";
import { ProfileShell } from "@/components/profiles/profile-shell";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { fetchAdminAuditLogs, type AdminAuditEvent } from "@/lib/api/admin-ops";

export default function AdminAuditLogsPage() {
  const [events, setEvents] = React.useState<AdminAuditEvent[]>([]);
  const [actionFilter, setActionFilter] = React.useState("");
  const [entityFilter, setEntityFilter] = React.useState("");
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    let active = true;
    async function load() {
      try {
        setLoading(true);
        setError(null);
        const rows = await fetchAdminAuditLogs({
          action: actionFilter,
          entity_type: entityFilter,
          limit: 150,
        });
        if (active) setEvents(rows);
      } catch (err) {
        if (active) setError(err instanceof Error ? err.message : "Failed to load audit logs.");
      } finally {
        if (active) setLoading(false);
      }
    }
    void load();
    return () => {
      active = false;
    };
  }, [actionFilter, entityFilter]);

  return (
    <ProfileShell portal="admin" pageTitle="Admin Audit Logs">
      {error ? (
        <div role="alert" className="rounded-lg border border-destructive/40 bg-destructive/10 p-3 text-sm text-destructive">
          {error}
        </div>
      ) : null}

      <div className="flex flex-wrap gap-3">
        <Input
          className="w-56"
          placeholder="Filter action (e.g. USER_SUSPENDED)"
          value={actionFilter}
          onChange={(e) => setActionFilter(e.target.value)}
        />
        <Input
          className="w-48"
          placeholder="Filter entity (e.g. USER)"
          value={entityFilter}
          onChange={(e) => setEntityFilter(e.target.value)}
        />
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Immutable Administrative Audit Trail</CardTitle>
          <CardDescription>Read-only log of all control-center actions and outcomes.</CardDescription>
        </CardHeader>
        <CardContent>
          {loading ? (
            <p className="text-sm text-muted-foreground">Loading audit logs...</p>
          ) : events.length === 0 ? (
            <p className="text-sm text-muted-foreground">No audit events recorded yet.</p>
          ) : (
            <div className="space-y-2 text-xs">
              {events.map((ev) => (
                <div
                  key={ev.id}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-md border p-3"
                >
                  <div className="space-y-0.5">
                    <div className="flex items-center gap-2">
                      <strong>{ev.action}</strong>
                      <Badge variant="outline">{ev.entity_type}</Badge>
                      <Badge variant={ev.outcome === "SUCCESS" ? "default" : "destructive"}>
                        {ev.outcome}
                      </Badge>
                    </div>
                    <p className="text-muted-foreground">{ev.reason ?? "—"}</p>
                  </div>
                  <span className="text-muted-foreground">
                    {new Date(ev.created_at).toLocaleString()}
                  </span>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </ProfileShell>
  );
}
