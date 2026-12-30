"use client";

import * as React from "react";
import Link from "next/link";
import { MapPin, Navigation } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import {
  discoverNearbyWriters,
  type NearbyWriterItem,
} from "@/lib/api/locations";

export function NearbyWriterPanel() {
  const [area, setArea] = React.useState("");
  const [pinCode, setPinCode] = React.useState("");
  const [items, setItems] = React.useState<NearbyWriterItem[] | null>(null);
  const [radiusUsed, setRadiusUsed] = React.useState<number | null>(null);
  const [activeCities, setActiveCities] = React.useState<string[]>(["Indore"]);
  const [busy, setBusy] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);

  async function runSearch(params: { lat?: number; lng?: number; area?: string; pin_code?: string }) {
    setBusy(true);
    setError(null);
    try {
      const res = await discoverNearbyWriters(params);
      setItems(res.items);
      setRadiusUsed(res.radius_km_used);
      setActiveCities(res.active_cities);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Nearby search failed.");
    } finally {
      setBusy(false);
    }
  }

  function handleUseMyLocation() {
    if (typeof navigator === "undefined" || !navigator.geolocation) {
      setError("Browser geolocation is unavailable. Enter your Indore area or PIN code below.");
      return;
    }
    setBusy(true);
    setError(null);
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        // Coordinates are sent transiently for distance ranking only and never persisted.
        void runSearch({ lat: pos.coords.latitude, lng: pos.coords.longitude });
      },
      () => {
        setBusy(false);
        setError(
          "Location permission was denied or timed out. Use manual area or PIN code search below."
        );
      },
      { enableHighAccuracy: false, timeout: 8000, maximumAge: 60000 }
    );
  }

  return (
    <Card className="mb-6">
      <CardHeader className="pb-3">
        <CardTitle className="flex items-center gap-2 text-base">
          <MapPin className="h-4 w-4 text-primary" /> Nearby Writers ({activeCities.join(", ")})
        </CardTitle>
        <CardDescription>
          Optionally share your location transiently to find the nearest eligible writers (5 → 10 →
          15 km inside active Indore zones). Coordinates are never saved.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-3">
        <div className="flex flex-col gap-2 sm:flex-row">
          <Button type="button" variant="outline" disabled={busy} onClick={handleUseMyLocation}>
            <Navigation className="mr-1.5 h-4 w-4" /> Use My Location
          </Button>
          <Input
            value={area}
            onChange={(e) => setArea(e.target.value)}
            placeholder="Area / locality (e.g. Vijay Nagar)"
            className="flex-1"
          />
          <Input
            value={pinCode}
            onChange={(e) => setPinCode(e.target.value)}
            placeholder="PIN (e.g. 452010)"
            maxLength={6}
            className="sm:w-36"
          />
          <Button
            type="button"
            disabled={busy}
            onClick={() => void runSearch({ area, pin_code: pinCode })}
          >
            Search
          </Button>
        </div>

        {error ? (
          <div className="rounded-md border border-destructive/40 bg-destructive/10 p-2.5 text-xs text-destructive">
            {error}
          </div>
        ) : null}

        {items !== null ? (
          items.length === 0 ? (
            <p className="text-xs text-muted-foreground">
              No eligible nearby writers found inside {activeCities.join(", ")}
              {radiusUsed ? ` within ${radiusUsed} km` : ""}. Try another area or browse all writers
              below.
            </p>
          ) : (
            <div className="space-y-2">
              {radiusUsed ? (
                <p className="text-xs text-muted-foreground">
                  Showing {items.length} writer(s) within {radiusUsed} km (availability & capacity
                  ranked ahead of distance).
                </p>
              ) : null}
              <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3">
                {items.map((w) => (
                  <Link
                    key={w.vendor_id}
                    href={`/writers/${w.vendor_id}`}
                    className="rounded-md border border-border p-3 text-xs transition-colors hover:border-primary/60"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="truncate font-semibold text-foreground">
                        {w.display_name}
                      </span>
                      <Badge
                        variant={
                          w.availability_label === "AVAILABLE"
                            ? "default"
                            : w.availability_label === "LIMITED_AVAILABILITY"
                              ? "secondary"
                              : "destructive"
                        }
                      >
                        {w.availability_label === "AVAILABLE"
                          ? "Available"
                          : w.availability_label === "LIMITED_AVAILABILITY"
                            ? "Limited"
                            : "Unavailable"}
                      </Badge>
                    </div>
                    <p className="mt-1 text-muted-foreground">
                      {w.service_city || "Indore"}
                      {w.approx_distance_km !== null ? ` · ~${w.approx_distance_km} km` : ""}
                    </p>
                  </Link>
                ))}
              </div>
            </div>
          )
        ) : null}
      </CardContent>
    </Card>
  );
}
