"use client";

import * as React from "react";
import Link from "next/link";
import { Briefcase, Calendar, Edit3, FileText, GraduationCap, ShieldCheck, User } from "lucide-react";

import { CompletionCard } from "@/components/profiles/completion-card";
import { ProfileShell } from "@/components/profiles/profile-shell";
import { VendorStatusBadge } from "@/components/profiles/status-badge";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Skeleton } from "@/components/ui/skeleton";
import { ApiClientError } from "@/lib/api/client";
import {
  getMediaContentUrl,
  vendorProfileApi,
  WORK_PREFERENCE_OPTIONS,
  type ProfileCompletion,
  type VendorProfile,
} from "@/lib/api/profiles";

export default function VendorProfilePage() {
  const [profile, setProfile] = React.useState<VendorProfile | null>(null);
  const [completion, setCompletion] = React.useState<ProfileCompletion | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [notFound, setNotFound] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    let cancelled = false;
    async function load() {
      try {
        const [p, c] = await Promise.all([
          vendorProfileApi.get(),
          vendorProfileApi.completion(),
        ]);
        if (!cancelled) {
          setProfile(p);
          setCompletion(c);
        }
      } catch (err) {
        if (cancelled) return;
        if (err instanceof ApiClientError && err.status === 404) {
          setNotFound(true);
        } else {
          setError(err instanceof ApiClientError ? err.message : "Failed to load vendor profile.");
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    void load();
    return () => {
      cancelled = true;
    };
  }, []);

  const prefLabel = (val: string) =>
    WORK_PREFERENCE_OPTIONS.find((o) => o.value === val)?.label ?? val;

  return (
    <ProfileShell portal="vendor" pageTitle="Vendor Profile">
      {loading ? (
        <div className="space-y-4">
          <Skeleton className="h-36 w-full" />
          <Skeleton className="h-56 w-full" />
        </div>
      ) : null}

      {!loading && error ? (
        <Card className="border-destructive/40">
          <CardHeader>
            <CardTitle className="text-base">Unable to load profile</CardTitle>
            <CardDescription>{error}</CardDescription>
          </CardHeader>
        </Card>
      ) : null}

      {!loading && notFound ? (
        <EmptyState
          icon={User}
          title="No vendor profile yet"
          description="Create your professional vendor profile to add education, subjects, samples, and submit for verification."
          action={
            <Button variant="lime" asChild>
              <Link href="/vendor/profile/edit">Create Vendor Profile</Link>
            </Button>
          }
        />
      ) : null}

      {!loading && profile ? (
        <>
          {/* 1, 2, 12: Header, Photo, Headline, Verification Status */}
          <Card>
            <CardHeader className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
              <div className="flex items-start gap-4">
                <Avatar className="h-16 w-16">
                  {profile.photo_media_id ? (
                    <AvatarImage
                      src={getMediaContentUrl(profile.photo_media_id)}
                      alt={profile.display_name}
                    />
                  ) : null}
                  <AvatarFallback className="text-lg">
                    {profile.display_name.slice(0, 2).toUpperCase()}
                  </AvatarFallback>
                </Avatar>
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <CardTitle className="text-xl">{profile.display_name}</CardTitle>
                    <VendorStatusBadge status={profile.status} />
                  </div>
                  <CardDescription>{profile.headline || "No headline added yet"}</CardDescription>
                  <p className="text-xs text-muted-foreground">
                    {[profile.city, profile.state, profile.country].filter(Boolean).join(", ") ||
                      "Location not set"}
                  </p>
                </div>
              </div>
              <div className="flex flex-wrap gap-2">
                <Button variant="outline" size="sm" asChild>
                  <Link href="/vendor/profile/edit">
                    <Edit3 className="h-4 w-4" />
                    Edit Details
                  </Link>
                </Button>
                <Button variant="lime" size="sm" asChild>
                  <Link href="/vendor/profile/verification">
                    <ShieldCheck className="h-4 w-4" />
                    Verification
                  </Link>
                </Button>
              </div>
            </CardHeader>
            <CardContent className="space-y-4">
              {/* 3: About */}
              <div>
                <h3 className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                  About
                </h3>
                <p className="mt-1 text-sm leading-relaxed text-foreground">
                  {profile.bio || "Add a professional bio to introduce your academic strengths."}
                </p>
              </div>

              {/* 5: Experience */}
              <div className="border-t border-border pt-4">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                  Experience
                </h3>
                <p className="mt-1 text-sm text-foreground">
                  {profile.total_experience_years != null
                    ? `${profile.total_experience_years} years total`
                    : "Experience years not specified"}
                </p>
                {profile.experience_description ? (
                  <p className="mt-1 text-sm text-muted-foreground">
                    {profile.experience_description}
                  </p>
                ) : null}
                {profile.work_history ? (
                  <p className="mt-2 whitespace-pre-line text-xs text-muted-foreground">
                    {profile.work_history}
                  </p>
                ) : null}
              </div>

              {/* 6, 7, 8: Subjects, Languages, Work Preferences */}
              <div className="grid grid-cols-1 gap-4 border-t border-border pt-4 md:grid-cols-3">
                <div className="space-y-2">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                    Subject Expertise
                  </h3>
                  <div className="flex flex-wrap gap-1.5">
                    {profile.subjects.length ? (
                      profile.subjects.map((s) => (
                        <Badge key={s.id} variant="secondary">
                          {s.subject}
                        </Badge>
                      ))
                    ) : (
                      <span className="text-xs text-muted-foreground">None added</span>
                    )}
                  </div>
                </div>
                <div className="space-y-2">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                    Languages
                  </h3>
                  <div className="flex flex-wrap gap-1.5">
                    {profile.languages.length ? (
                      profile.languages.map((l) => (
                        <Badge key={l.id} variant="outline">
                          {l.language} · {l.proficiency}
                        </Badge>
                      ))
                    ) : (
                      <span className="text-xs text-muted-foreground">None added</span>
                    )}
                  </div>
                </div>
                <div className="space-y-2">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                    Work Preferences
                  </h3>
                  <div className="flex flex-wrap gap-1.5">
                    {profile.work_preferences.length ? (
                      profile.work_preferences.map((w) => (
                        <Badge key={w} variant="lime">
                          {prefLabel(w)}
                        </Badge>
                      ))
                    ) : (
                      <span className="text-xs text-muted-foreground">None selected</span>
                    )}
                  </div>
                </div>
              </div>
            </CardContent>
          </Card>

          {/* 13: Profile Completion */}
          {completion ? <CompletionCard completion={completion} /> : null}

          {/* 4, 9, 10, 11: Quick Section Cards */}
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            <Card>
              <CardHeader className="flex flex-row items-center justify-between pb-2">
                <div className="flex items-center gap-2">
                  <GraduationCap className="h-4 w-4 text-primary" />
                  <CardTitle className="text-base">Education ({profile.educations.length})</CardTitle>
                </div>
                <Button variant="ghost" size="sm" asChild>
                  <Link href="/vendor/profile/education">Manage</Link>
                </Button>
              </CardHeader>
              <CardContent className="space-y-2 text-sm">
                {profile.educations.length ? (
                  profile.educations.map((e) => (
                    <div key={e.id} className="rounded-md border border-border p-2.5">
                      <p className="font-semibold">
                        {e.qualification} — {e.degree_course}
                      </p>
                      <p className="text-xs text-muted-foreground">
                        {e.institution} · {e.start_year} –{" "}
                        {e.currently_studying ? "Present" : e.completion_year || "N/A"}
                      </p>
                    </div>
                  ))
                ) : (
                  <p className="text-xs text-muted-foreground">No education records yet.</p>
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="flex flex-row items-center justify-between pb-2">
                <div className="flex items-center gap-2">
                  <Calendar className="h-4 w-4 text-accent" />
                  <CardTitle className="text-base">Availability</CardTitle>
                </div>
                <Button variant="ghost" size="sm" asChild>
                  <Link href="/vendor/profile/availability">Manage</Link>
                </Button>
              </CardHeader>
              <CardContent className="space-y-1.5 text-sm">
                <Badge variant={profile.is_available ? "success" : "warning"}>
                  {profile.is_available ? "Available" : "Unavailable"}
                </Badge>
                <p className="text-xs text-muted-foreground">
                  {profile.preferred_working_hours || "Working hours not set"}
                  {profile.timezone ? ` · ${profile.timezone}` : ""}
                </p>
                {profile.max_workload_preference ? (
                  <p className="text-xs text-muted-foreground">
                    Max workload: {profile.max_workload_preference} concurrent tasks
                  </p>
                ) : null}
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="flex flex-row items-center justify-between pb-2">
                <div className="flex items-center gap-2">
                  <Briefcase className="h-4 w-4 text-primary" />
                  <CardTitle className="text-base">
                    Portfolio ({profile.portfolio_items.length})
                  </CardTitle>
                </div>
                <Button variant="ghost" size="sm" asChild>
                  <Link href="/vendor/profile/portfolio">Manage</Link>
                </Button>
              </CardHeader>
              <CardContent className="space-y-2 text-sm">
                {profile.portfolio_items.length ? (
                  profile.portfolio_items.map((item) => (
                    <div key={item.id} className="rounded-md border border-border p-2.5">
                      <p className="font-semibold">{item.title}</p>
                      <p className="text-xs text-muted-foreground">
                        {item.category || "General"} · {item.visibility}
                      </p>
                    </div>
                  ))
                ) : (
                  <p className="text-xs text-muted-foreground">No portfolio items yet.</p>
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="flex flex-row items-center justify-between pb-2">
                <div className="flex items-center gap-2">
                  <FileText className="h-4 w-4 text-primary" />
                  <CardTitle className="text-base">Work Samples ({profile.samples.length})</CardTitle>
                </div>
                <Button variant="ghost" size="sm" asChild>
                  <Link href="/vendor/profile/samples">Manage</Link>
                </Button>
              </CardHeader>
              <CardContent className="space-y-2 text-sm">
                {profile.samples.length ? (
                  profile.samples.map((s) => (
                    <div key={s.id} className="rounded-md border border-border p-2.5">
                      <p className="font-semibold">{s.title}</p>
                      <p className="text-xs text-muted-foreground">
                        {s.sample_type} · {s.subject || "General"} · {s.visibility}
                      </p>
                    </div>
                  ))
                ) : (
                  <p className="text-xs text-muted-foreground">No work samples yet.</p>
                )}
              </CardContent>
            </Card>
          </div>
        </>
      ) : null}
    </ProfileShell>
  );
}
