import Link from "next/link";
import { ArrowRight, CheckCircle2, FileText, GraduationCap, Star } from "lucide-react";

import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardFooter, CardHeader } from "@/components/ui/card";
import { WORK_PREFERENCE_OPTIONS } from "@/lib/api/profiles";
import { resolvePublicMediaUrl, type PublicWriterCard } from "@/lib/api/writers";

const workTypeLabel = (val: string) =>
  WORK_PREFERENCE_OPTIONS.find((o) => o.value === val)?.label ?? val;

export function WriterCard({ writer }: { writer: PublicWriterCard }) {
  const photoSrc = resolvePublicMediaUrl(writer.photo_url);

  return (
    <Card className="flex h-full flex-col justify-between transition-colors hover:border-primary/60">
      <CardHeader className="space-y-3 pb-3">
        <div className="flex items-start gap-3">
          <Avatar className="h-12 w-12 shrink-0">
            {photoSrc ? <AvatarImage src={photoSrc} alt={writer.display_name} /> : null}
            <AvatarFallback>{writer.display_name.slice(0, 2).toUpperCase()}</AvatarFallback>
          </Avatar>
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-1.5">
              <h3 className="truncate text-base font-bold text-foreground">
                {writer.display_name}
              </h3>
              {writer.is_verified ? (
                <Badge variant="success" className="text-[10px]">
                  <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
                  Verified
                </Badge>
              ) : null}
              {(writer.review_count ?? 0) > 0 && writer.average_rating != null ? (
                <Badge variant="outline" className="text-[10px]">
                  <Star className="h-3 w-3 fill-amber-400 text-amber-400" aria-hidden="true" />
                  {writer.average_rating.toFixed(1)} ({writer.review_count})
                </Badge>
              ) : null}
            </div>
            <p className="line-clamp-1 text-xs text-muted-foreground">
              {writer.headline || "Academic specialist"}
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          {writer.availability_label === "CURRENTLY_UNAVAILABLE" ||
          writer.can_accept_new_orders === false ||
          !writer.is_available ? (
            <Badge variant="destructive">Currently Unavailable</Badge>
          ) : writer.availability_label === "LIMITED_AVAILABILITY" ? (
            <Badge variant="secondary">Limited Availability</Badge>
          ) : (
            <Badge variant="lime">Available</Badge>
          )}
          {writer.total_experience_years != null ? (
            <Badge variant="outline" className="font-mono">
              {writer.total_experience_years} yrs exp
            </Badge>
          ) : null}
        </div>
      </CardHeader>

      <CardContent className="space-y-3 text-xs">
        {writer.bio_excerpt ? (
          <p className="line-clamp-3 leading-relaxed text-muted-foreground">{writer.bio_excerpt}</p>
        ) : null}

        {writer.education_summary ? (
          <div className="flex items-start gap-1.5 text-muted-foreground">
            <GraduationCap className="mt-0.5 h-3.5 w-3.5 shrink-0 text-primary" />
            <span className="line-clamp-2">{writer.education_summary}</span>
          </div>
        ) : null}

        {writer.subjects.length ? (
          <div className="flex flex-wrap gap-1">
            {writer.subjects.slice(0, 4).map((s) => (
              <Badge key={s.subject} variant="secondary" className="text-[10px]">
                {s.subject}
              </Badge>
            ))}
            {writer.subjects.length > 4 ? (
              <Badge variant="outline" className="text-[10px]">
                +{writer.subjects.length - 4}
              </Badge>
            ) : null}
          </div>
        ) : null}

        {writer.languages.length ? (
          <p className="text-[11px] text-muted-foreground">
            <span className="font-semibold text-foreground">Languages:</span>{" "}
            {writer.languages.map((l) => `${l.language} (${l.proficiency})`).join(", ")}
          </p>
        ) : null}

        {writer.work_preferences.length ? (
          <div className="flex flex-wrap gap-1">
            {writer.work_preferences.slice(0, 3).map((wp) => (
              <span
                key={wp}
                className="rounded border border-border bg-muted/40 px-1.5 py-0.5 text-[10px] text-muted-foreground"
              >
                {workTypeLabel(wp)}
              </span>
            ))}
          </div>
        ) : null}

        {writer.portfolio_previews.length > 0 || writer.sample_previews.length > 0 ? (
          <div className="flex items-center gap-3 border-t border-border pt-2 text-[11px] text-muted-foreground">
            {writer.portfolio_previews.length > 0 ? (
              <span className="inline-flex items-center gap-1">
                <FileText className="h-3 w-3 text-primary" />
                {writer.portfolio_previews.length} public portfolio
              </span>
            ) : null}
            {writer.sample_previews.length > 0 ? (
              <span className="inline-flex items-center gap-1">
                <FileText className="h-3 w-3 text-accent" />
                {writer.sample_previews.length} public sample
              </span>
            ) : null}
          </div>
        ) : null}
      </CardContent>

      <CardFooter className="pt-2">
        <Button variant="outline" size="sm" className="w-full" asChild>
          <Link href={`/writers/${writer.vendor_id}`}>
            View Profile
            <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        </Button>
      </CardFooter>
    </Card>
  );
}
