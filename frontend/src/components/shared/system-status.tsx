"use client";

import * as React from "react";
import { Activity, AlertTriangle, CheckCircle2, RefreshCw, WifiOff } from "lucide-react";

import { ApiClientError } from "@/lib/api/client";
import { fetchBackendHealth, type HealthResponse } from "@/lib/api/health";
import { env } from "@/lib/env";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";

type StatusState =
  | { kind: "loading" }
  | { kind: "success"; data: HealthResponse }
  | { kind: "unavailable"; message: string; code: string }
  | { kind: "error"; message: string; code: string };

export function SystemStatusCard() {
  const [state, setState] = React.useState<StatusState>({ kind: "loading" });

  const checkHealth = React.useCallback(async () => {
    setState({ kind: "loading" });
    try {
      const data = await fetchBackendHealth();
      setState({ kind: "success", data });
    } catch (error) {
      if (error instanceof ApiClientError) {
        if (error.kind === "network" || error.kind === "timeout") {
          setState({ kind: "unavailable", message: error.message, code: error.code });
        } else {
          setState({ kind: "error", message: error.message, code: error.code });
        }
        return;
      }
      setState({
        kind: "error",
        code: "UNKNOWN_ERROR",
        message: "An unexpected error occurred while checking backend health.",
      });
    }
  }, []);

  React.useEffect(() => {
    void checkHealth();
  }, [checkHealth]);

  return (
    <Card className="border-border/80">
      <CardHeader className="flex flex-row items-start justify-between gap-4 space-y-0">
        <div className="space-y-1">
          <div className="flex items-center gap-2">
            <Activity className="h-4 w-4 text-primary" aria-hidden="true" />
            <CardTitle className="text-base">Backend Health Integration</CardTitle>
          </div>
          <CardDescription className="font-mono text-xs">
            GET {env.apiBaseUrl}/health
          </CardDescription>
        </div>

        <Button
          variant="outline"
          size="sm"
          onClick={() => void checkHealth()}
          disabled={state.kind === "loading"}
        >
          <RefreshCw
            className={state.kind === "loading" ? "h-3.5 w-3.5 animate-spin" : "h-3.5 w-3.5"}
          />
          Retry
        </Button>
      </CardHeader>

      <CardContent>
        {state.kind === "loading" ? (
          <div className="space-y-3" aria-busy="true" aria-label="Checking backend health">
            <Skeleton className="h-6 w-32" />
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              <Skeleton className="h-14 w-full" />
              <Skeleton className="h-14 w-full" />
              <Skeleton className="h-14 w-full" />
            </div>
          </div>
        ) : null}

        {state.kind === "success" ? (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant="success">
                <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                Connected
              </Badge>
              <Badge variant="secondary" className="font-mono">
                v{state.data.version}
              </Badge>
              <Badge variant="outline" className="font-mono">
                {state.data.environment}
              </Badge>
            </div>

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              <div className="rounded-md border border-border bg-muted/40 p-3">
                <p className="text-xs font-medium text-muted-foreground">Service</p>
                <p className="mt-1 text-sm font-semibold">{state.data.service}</p>
              </div>
              <div className="rounded-md border border-border bg-muted/40 p-3">
                <p className="text-xs font-medium text-muted-foreground">Database Config</p>
                <p className="mt-1 font-mono text-xs font-semibold">
                  {state.data.database_status}
                </p>
              </div>
              <div className="rounded-md border border-border bg-muted/40 p-3">
                <p className="text-xs font-medium text-muted-foreground">Last Checked (UTC)</p>
                <p className="mt-1 font-mono text-xs font-semibold">
                  {new Date(state.data.timestamp).toISOString().replace("T", " ").slice(0, 19)}
                </p>
              </div>
            </div>
          </div>
        ) : null}

        {state.kind === "unavailable" ? (
          <div className="rounded-md border border-amber-500/30 bg-amber-500/10 p-4">
            <div className="flex items-start gap-3">
              <WifiOff className="mt-0.5 h-5 w-5 shrink-0 text-amber-600 dark:text-amber-400" />
              <div className="space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <p className="text-sm font-semibold text-foreground">Backend Unavailable</p>
                  <Badge variant="warning" className="font-mono">
                    {state.code}
                  </Badge>
                </div>
                <p className="text-xs text-muted-foreground">{state.message}</p>
              </div>
            </div>
          </div>
        ) : null}

        {state.kind === "error" ? (
          <div className="rounded-md border border-destructive/30 bg-destructive/10 p-4">
            <div className="flex items-start gap-3">
              <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-destructive" />
              <div className="space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <p className="text-sm font-semibold text-foreground">API Error</p>
                  <Badge variant="destructive" className="font-mono">
                    {state.code}
                  </Badge>
                </div>
                <p className="text-xs text-muted-foreground">{state.message}</p>
              </div>
            </div>
          </div>
        ) : null}
      </CardContent>
    </Card>
  );
}
