"use client";

import * as React from "react";
import { MapPin } from "lucide-react";

import { ProfileShell } from "@/components/profiles/profile-shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import {
  adminListServiceAreas,
  adminUpdateServiceArea,
  type ServiceArea,
} from "@/lib/api/locations";

export default function AdminServiceAreasPage() {
  const [areas, setAreas] = React.useState<ServiceArea[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [busy, setBusy] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);

  const loadAreas = React.useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const list = await adminListServiceAreas();
      setAreas(list);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load service areas.");
    } finally {
      setLoading(false);
    }
  }, []);

  React.useEffect(() => {
    void loadAreas();
  }, [loadAreas]);

  return (
    <ProfileShell portal="admin" pageTitle="Service Areas">
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <MapPin className="h-4 w-4" /> Operational Service Areas
          </CardTitle>
          <CardDescription>
            Initially restricted to Indore, Madhya Pradesh, India. All changes are audited.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          {error ? (
            <div className="rounded-md border border-destructive/40 bg-destructive/10 p-3 text-sm text-destructive">
              {error}
            </div>
          ) : null}
          {loading ? (
            <Skeleton className="h-24 w-full" />
          ) : (
            areas.map((a) => (
              <div
                key={a.id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-border p-4"
              >
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    <span className="font-semibold text-foreground">{a.name}</span>
                    <Badge variant={a.is_active ? "default" : "secondary"}>
                      {a.is_active ? "Active" : "Inactive"}
                    </Badge>
                  </div>
                  <p className="text-xs text-muted-foreground">
                    {a.city}, {a.state}, {a.country} · PIN prefix: {a.pin_prefix || "—"} · Radius:{" "}
                    {a.radius_km || "—"} km
                  </p>
                </div>
                <Button
                  size="sm"
                  variant="outline"
                  disabled={busy}
                  onClick={() => {
                    void (async () => {
                      setBusy(true);
                      try {
                        await adminUpdateServiceArea(a.id, {
                          is_active: !a.is_active,
                          reason: !a.is_active
                            ? "Admin activated service area."
                            : "Admin temporarily paused service area.",
                        });
                        await loadAreas();
                      } catch (err) {
                        setError(err instanceof Error ? err.message : "Update failed.");
                      } finally {
                        setBusy(false);
                      }
                    })();
                  }}
                >
                  {a.is_active ? "Pause Area" : "Activate Area"}
                </Button>
              </div>
            ))
          )}
        </CardContent>
      </Card>
    </ProfileShell>
  );
}
