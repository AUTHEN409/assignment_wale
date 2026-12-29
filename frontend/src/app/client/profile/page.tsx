"use client";

import * as React from "react";
import Link from "next/link";
import { Edit3, Globe, MapPin, Phone, User } from "lucide-react";

import { CompletionCard } from "@/components/profiles/completion-card";
import { ProfileShell } from "@/components/profiles/profile-shell";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Skeleton } from "@/components/ui/skeleton";
import { ApiClientError } from "@/lib/api/client";
import {
  clientProfileApi,
  getMediaContentUrl,
  type ClientProfile,
  type ProfileCompletion,
} from "@/lib/api/profiles";

export default function ClientProfilePage() {
  const [profile, setProfile] = React.useState<ClientProfile | null>(null);
  const [completion, setCompletion] = React.useState<ProfileCompletion | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [notFound, setNotFound] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    let cancelled = false;
    async function load() {
      try {
        const [p, c] = await Promise.all([
          clientProfileApi.get(),
          clientProfileApi.completion(),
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
          setError(err instanceof ApiClientError ? err.message : "Failed to load client profile.");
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

  return (
    <ProfileShell portal="client" pageTitle="My Client Profile">
      {loading ? (
        <div className="space-y-4">
          <Skeleton className="h-32 w-full" />
          <Skeleton className="h-44 w-full" />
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
          title="No client profile yet"
          description="Set up your personal details, preferred language, and location."
          action={
            <Button variant="lime" asChild>
              <Link href="/client/profile/edit">Create Profile</Link>
            </Button>
          }
        />
      ) : null}

      {!loading && profile ? (
        <>
          <Card>
            <CardHeader className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
              <div className="flex items-center gap-4">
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
                <div>
                  <CardTitle className="text-xl">{profile.display_name}</CardTitle>
                  <CardDescription className="mt-1">
                    Private contact details are only visible to you.
                  </CardDescription>
                </div>
              </div>
              <Button variant="outline" asChild>
                <Link href="/client/profile/edit">
                  <Edit3 className="h-4 w-4" />
                  Edit Profile
                </Link>
              </Button>
            </CardHeader>
            <CardContent className="space-y-4">
              {profile.bio ? (
                <p className="text-sm leading-relaxed text-foreground">{profile.bio}</p>
              ) : (
                <p className="text-sm italic text-muted-foreground">No bio added yet.</p>
              )}

              <div className="grid grid-cols-1 gap-3 border-t border-border pt-4 text-sm sm:grid-cols-3">
                <div className="flex items-center gap-2 text-muted-foreground">
                  <Phone className="h-4 w-4 shrink-0" />
                  <span>{profile.phone_number || "No phone added (private)"}</span>
                </div>
                <div className="flex items-center gap-2 text-muted-foreground">
                  <MapPin className="h-4 w-4 shrink-0" />
                  <span>
                    {[profile.city, profile.state, profile.country].filter(Boolean).join(", ") ||
                      "Location not set"}
                  </span>
                </div>
                <div className="flex items-center gap-2 text-muted-foreground">
                  <Globe className="h-4 w-4 shrink-0" />
                  <span>
                    {profile.preferred_language || "Language not set"}
                    {profile.timezone ? ` · ${profile.timezone}` : ""}
                  </span>
                </div>
              </div>
            </CardContent>
          </Card>

          {completion ? <CompletionCard completion={completion} /> : null}
        </>
      ) : null}
    </ProfileShell>
  );
}
