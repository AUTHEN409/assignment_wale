"use client";

import Link from "next/link";
import { CheckCircle2, Circle } from "lucide-react";

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import type { ProfileCompletion } from "@/lib/api/profiles";

export function CompletionCard({ completion }: { completion: ProfileCompletion }) {
  return (
    <Card>
      <CardHeader className="pb-3">
        <div className="flex items-center justify-between gap-4">
          <div>
            <CardTitle className="text-base">Profile Completion</CardTitle>
            <CardDescription>
              Calculated securely by the backend. Completion does not equal verification.
            </CardDescription>
          </div>
          <span className="font-mono text-2xl font-extrabold text-primary">
            {completion.percentage}%
          </span>
        </div>
      </CardHeader>
      <CardContent className="space-y-4">
        <div
          className="h-2.5 w-full overflow-hidden rounded-full bg-muted"
          role="progressbar"
          aria-valuenow={completion.percentage}
          aria-valuemin={0}
          aria-valuemax={100}
        >
          <div
            className="h-full rounded-full bg-accent transition-all"
            style={{ width: `${completion.percentage}%` }}
          />
        </div>

        <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
          {completion.sections.map((section) => (
            <Link
              key={section.key}
              href={section.href}
              className="flex items-center gap-2 rounded-md border border-border px-3 py-2 text-xs transition-colors hover:bg-secondary"
            >
              {section.completed ? (
                <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-500" aria-hidden="true" />
              ) : (
                <Circle className="h-4 w-4 shrink-0 text-muted-foreground" aria-hidden="true" />
              )}
              <span className={section.completed ? "text-foreground" : "text-muted-foreground"}>
                {section.label}
              </span>
            </Link>
          ))}
        </div>
      </CardContent>
    </Card>
  );
}
