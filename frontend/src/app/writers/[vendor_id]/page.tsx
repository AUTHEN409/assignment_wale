"use client";

import * as React from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import {
  ArrowLeft,
  Briefcase,
  Calendar,
  CheckCircle2,
  ExternalLink,
  FileText,
  GraduationCap,
  MapPin,
  UserX,
} from "lucide-react";

import { PublicLayout } from "@/components/layouts/public-layout";
import { WriterReviewsSection } from "@/components/reviews/writer-reviews-section";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Skeleton } from "@/components/ui/skeleton";
import { ApiClientError } from "@/lib/api/client";
import { WORK_PREFERENCE_OPTIONS } from "@/lib/api/profiles";
import {
  resolvePublicMediaUrl,
  writersApi,
  type PublicWriterDetail,
} from "@/lib/api/writers";

const workTypeLabel = (val: string) =>
  WORK_PREFERENCE_OPTIONS.find((o) => o.value === val)?.label ?? val;

export default function PublicWriterDetailPage() {
  const params = useParams<{ vendor_id: string }>();
  const vendorId = params?.vendor_id || "";

  const [writer, setWriter] = React.useState<PublicWriterDetail | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [notFound, setNotFound] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    if (!vendorId) return;
    let cancelled = false;
    writersApi
      .detail(vendorId)
      .then((res) => {
        if (!cancelled) setWriter(res);
      })
      .catch((err) => {
        if (cancelled) return;
        if (err instanceof ApiClientError && err.status === 404) {
          setNotFound(true);
        } else {
          setError(err instanceof ApiClientError ? err.message : "Failed to load writer profile.");
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [vendorId]);

  const sec = writer?.visible_sections ?? {};
  const photoSrc = writer ? resolvePublicMediaUrl(writer.photo_url) : null;

  return (
    <PublicLayout>
      <div className="container max-w-5xl space-y-6 py-10">
        <Button variant="ghost" size="sm" asChild>
          <Link href="/writers">
            <ArrowLeft className="h-4 w-4" />
            Back to writers
          </Link>
        </Button>

        {loading ? (
          <div className="space-y-4">
            <Skeleton className="h-40 w-full" />
            <Skeleton className="h-64 w-full" />
          </div>
        ) : null}

        {!loading && notFound ? (
          <EmptyState
            icon={UserX}
            title="Writer profile unavailable"
            description="This profile may be private, suspended, or does not exist."
            action={
              <Button variant="outline" asChild>
                <Link href="/writers">Browse all writers</Link>
              </Button>
            }
          />
        ) : null}

        {!loading && error ? (
          <Card className="border-destructive/40">
            <CardHeader>
              <CardTitle className="text-base">Unable to load profile</CardTitle>
              <CardDescription>{error}</CardDescription>
            </CardHeader>
          </Card>
        ) : null}

        {!loading && writer ? (
          <>
            {/* Header */}
            <Card>
              <CardHeader className="flex flex-col gap-4 sm:flex-row sm:items-start">
                <Avatar className="h-20 w-20">
                  {photoSrc ? <AvatarImage src={photoSrc} alt={writer.display_name} /> : null}
                  <AvatarFallback className="text-xl">
                    {writer.display_name.slice(0, 2).toUpperCase()}
                  </AvatarFallback>
                </Avatar>
                <div className="space-y-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <h1 className="text-2xl font-extrabold tracking-tight">{writer.display_name}</h1>
                    {writer.is_verified ? (
                      <Badge variant="success">
                        <CheckCircle2 className="h-3.5 w-3.5" />
                        Verified
                      </Badge>
                    ) : (
                      <Badge variant="outline">Unverified</Badge>
                    )}
                  </div>
                  <p className="text-sm text-muted-foreground">
                    {writer.headline || "Academic services specialist"}
                  </p>
                  <div className="flex flex-wrap items-center gap-3 text-xs text-muted-foreground">
                    {[writer.city, writer.state, writer.country].filter(Boolean).length > 0 ? (
                      <span className="inline-flex items-center gap-1">
                        <MapPin className="h-3.5 w-3.5" />
                        {[writer.city, writer.state, writer.country].filter(Boolean).join(", ")}
                      </span>
                    ) : null}
                    {sec.experience && writer.total_experience_years != null ? (
                      <Badge variant="secondary" className="font-mono">
                        {writer.total_experience_years} yrs experience
                      </Badge>
                    ) : null}
                  </div>
                  <div className="pt-1">
                    <Button variant="lime" size="sm" asChild>
                      <Link href={`/client/quotations/new?vendor_id=${writer.vendor_id}`}>
                        Request Quotation
                      </Link>
                    </Button>
                  </div>
                </div>
              </CardHeader>
              {sec.about && writer.bio ? (
                <CardContent className="border-t border-border pt-4">
                  <h2 className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                    About
                  </h2>
                  <p className="mt-1.5 whitespace-pre-line text-sm leading-relaxed">{writer.bio}</p>
                </CardContent>
              ) : null}
            </Card>

            {/* Subjects, Languages, Work Preferences */}
            {sec.subjects || sec.languages || sec.work_preferences ? (
              <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
                {sec.subjects ? (
                  <Card>
                    <CardHeader className="pb-2">
                      <CardTitle className="text-sm">Subjects</CardTitle>
                    </CardHeader>
                    <CardContent className="flex flex-wrap gap-1.5">
                      {writer.subjects.length ? (
                        writer.subjects.map((s) => (
                          <Badge key={s.subject} variant="secondary">
                            {s.subject}
                          </Badge>
                        ))
                      ) : (
                        <span className="text-xs text-muted-foreground">Not listed</span>
                      )}
                    </CardContent>
                  </Card>
                ) : null}

                {sec.languages ? (
                  <Card>
                    <CardHeader className="pb-2">
                      <CardTitle className="text-sm">Languages</CardTitle>
                    </CardHeader>
                    <CardContent className="flex flex-wrap gap-1.5">
                      {writer.languages.length ? (
                        writer.languages.map((l) => (
                          <Badge key={l.language} variant="outline">
                            {l.language} · {l.proficiency}
                          </Badge>
                        ))
                      ) : (
                        <span className="text-xs text-muted-foreground">Not listed</span>
                      )}
                    </CardContent>
                  </Card>
                ) : null}

                {sec.work_preferences ? (
                  <Card>
                    <CardHeader className="pb-2">
                      <CardTitle className="text-sm">Work Preferences</CardTitle>
                    </CardHeader>
                    <CardContent className="flex flex-wrap gap-1.5">
                      {writer.work_preferences.length ? (
                        writer.work_preferences.map((w) => (
                          <Badge key={w} variant="lime">
                            {workTypeLabel(w)}
                          </Badge>
                        ))
                      ) : (
                        <span className="text-xs text-muted-foreground">Not listed</span>
                      )}
                    </CardContent>
                  </Card>
                ) : null}
              </div>
            ) : null}

            {/* Education & Experience */}
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              {sec.education ? (
                <Card>
                  <CardHeader className="pb-2">
                    <div className="flex items-center gap-2">
                      <GraduationCap className="h-4 w-4 text-primary" />
                      <CardTitle className="text-base">Education</CardTitle>
                    </div>
                  </CardHeader>
                  <CardContent className="space-y-2 text-sm">
                    {writer.educations.length ? (
                      writer.educations.map((edu, idx) => (
                        <div key={idx} className="rounded-md border border-border p-3">
                          <p className="font-semibold">
                            {edu.qualification} — {edu.degree_course}
                          </p>
                          <p className="text-xs text-muted-foreground">
                            {edu.institution} · {edu.field_of_study} ({edu.start_year} –{" "}
                            {edu.currently_studying ? "Present" : edu.completion_year || "N/A"})
                          </p>
                        </div>
                      ))
                    ) : (
                      <p className="text-xs text-muted-foreground">No public education listed.</p>
                    )}
                  </CardContent>
                </Card>
              ) : null}

              {sec.experience ? (
                <Card>
                  <CardHeader className="pb-2">
                    <CardTitle className="text-base">Experience</CardTitle>
                  </CardHeader>
                  <CardContent className="space-y-2 text-sm">
                    <p className="font-medium">
                      {writer.total_experience_years != null
                        ? `${writer.total_experience_years} years total experience`
                        : "Experience years not specified"}
                    </p>
                    {writer.experience_description ? (
                      <p className="text-xs text-muted-foreground">{writer.experience_description}</p>
                    ) : null}
                    {writer.work_history ? (
                      <p className="whitespace-pre-line text-xs text-muted-foreground">
                        {writer.work_history}
                      </p>
                    ) : null}
                  </CardContent>
                </Card>
              ) : null}
            </div>

            {/* Public Portfolio */}
            {sec.portfolio ? (
              <Card>
                <CardHeader className="pb-2">
                  <div className="flex items-center gap-2">
                    <Briefcase className="h-4 w-4 text-primary" />
                    <CardTitle className="text-base">Public Portfolio</CardTitle>
                  </div>
                </CardHeader>
                <CardContent>
                  {writer.portfolio_items.length ? (
                    <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                      {writer.portfolio_items.map((item) => {
                        const url = resolvePublicMediaUrl(item.media_url);
                        return (
                          <div key={item.id} className="space-y-1.5 rounded-md border border-border p-3">
                            <p className="font-semibold text-sm">{item.title}</p>
                            <p className="text-xs text-muted-foreground">
                              {item.category || "General"}
                            </p>
                            {item.description ? <p className="text-xs">{item.description}</p> : null}
                            {url ? (
                              <a
                                href={url}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="inline-flex items-center gap-1 text-xs font-medium text-primary hover:underline"
                              >
                                View attachment
                                <ExternalLink className="h-3 w-3" />
                              </a>
                            ) : null}
                          </div>
                        );
                      })}
                    </div>
                  ) : (
                    <p className="text-xs text-muted-foreground">No public portfolio items.</p>
                  )}
                </CardContent>
              </Card>
            ) : null}

            {/* Handwriting & Digital Samples */}
            {sec.samples ? (
              <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                <Card>
                  <CardHeader className="pb-2">
                    <div className="flex items-center gap-2">
                      <FileText className="h-4 w-4 text-accent" />
                      <CardTitle className="text-base">Handwriting Samples</CardTitle>
                    </div>
                  </CardHeader>
                  <CardContent className="space-y-2">
                    {writer.handwriting_samples.length ? (
                      writer.handwriting_samples.map((s) => {
                        const url = resolvePublicMediaUrl(s.media_url);
                        return (
                          <div key={s.id} className="rounded-md border border-border p-3 text-xs">
                            <p className="font-semibold text-sm">{s.title}</p>
                            <p className="text-muted-foreground">
                              {[s.subject, s.language].filter(Boolean).join(" · ") || "General"}
                            </p>
                            {url ? (
                              <a
                                href={url}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="mt-1 inline-flex items-center gap-1 font-medium text-primary hover:underline"
                              >
                                Preview sample
                                <ExternalLink className="h-3 w-3" />
                              </a>
                            ) : null}
                          </div>
                        );
                      })
                    ) : (
                      <p className="text-xs text-muted-foreground">No public handwriting samples.</p>
                    )}
                  </CardContent>
                </Card>

                <Card>
                  <CardHeader className="pb-2">
                    <div className="flex items-center gap-2">
                      <FileText className="h-4 w-4 text-primary" />
                      <CardTitle className="text-base">Digital Samples</CardTitle>
                    </div>
                  </CardHeader>
                  <CardContent className="space-y-2">
                    {writer.digital_samples.length ? (
                      writer.digital_samples.map((s) => {
                        const url = resolvePublicMediaUrl(s.media_url);
                        return (
                          <div key={s.id} className="rounded-md border border-border p-3 text-xs">
                            <p className="font-semibold text-sm">{s.title}</p>
                            <p className="text-muted-foreground">
                              {[s.subject, s.language].filter(Boolean).join(" · ") || "General"}
                            </p>
                            {url ? (
                              <a
                                href={url}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="mt-1 inline-flex items-center gap-1 font-medium text-primary hover:underline"
                              >
                                Preview sample
                                <ExternalLink className="h-3 w-3" />
                              </a>
                            ) : null}
                          </div>
                        );
                      })
                    ) : (
                      <p className="text-xs text-muted-foreground">No public digital samples.</p>
                    )}
                  </CardContent>
                </Card>
              </div>
            ) : null}

            {/* Availability */}
            {sec.availability && writer.availability ? (
              <Card>
                <CardHeader className="pb-2">
                  <div className="flex items-center gap-2">
                    <Calendar className="h-4 w-4 text-accent" />
                    <CardTitle className="text-base">Availability</CardTitle>
                  </div>
                </CardHeader>
                <CardContent className="space-y-2 text-sm">
                  <Badge variant={writer.availability.is_available ? "success" : "warning"}>
                    {writer.availability.is_available ? "Available" : "Unavailable"}
                  </Badge>
                  <p className="text-xs text-muted-foreground">
                    {writer.availability.preferred_working_hours || "Working hours not specified"}
                    {writer.availability.timezone ? ` · ${writer.availability.timezone}` : ""}
                  </p>
                  {writer.availability.max_workload_preference ? (
                    <p className="text-xs text-muted-foreground">
                      Max workload: {writer.availability.max_workload_preference} concurrent tasks
                    </p>
                  ) : null}
                </CardContent>
              </Card>
            ) : null}

            <WriterReviewsSection vendorId={writer.vendor_id} />
          </>
        ) : null}
      </div>
    </PublicLayout>
  );
}
