"use client";

import * as React from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { Search, SlidersHorizontal, Users, X } from "lucide-react";

import { PublicLayout } from "@/components/layouts/public-layout";
import { NearbyWriterPanel } from "@/components/writers/nearby-writer-panel";
import { WriterCard } from "@/components/writers/writer-card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Skeleton } from "@/components/ui/skeleton";
import { ApiClientError } from "@/lib/api/client";
import { WORK_PREFERENCE_OPTIONS } from "@/lib/api/profiles";
import {
  buildWriterQueryParams,
  EXPERIENCE_RANGES,
  SORT_OPTIONS,
  writersApi,
  type PublicWritersPage,
  type WriterFilterOptions,
  type WriterSearchQuery,
  type WriterSortOption,
} from "@/lib/api/writers";

function parseQueryFromParams(params: URLSearchParams): WriterSearchQuery {
  return {
    search: params.get("search") || "",
    subject: params.get("subject") || "",
    language: params.get("language") || "",
    work_type: params.get("work_type") || "",
    min_experience: params.get("min_experience") || "",
    max_experience: params.get("max_experience") || "",
    availability: params.get("availability") || "",
    verified: params.get("verified") || "",
    qualification: params.get("qualification") || "",
    degree_course: params.get("degree_course") || "",
    sort: (params.get("sort") as WriterSortOption) || "recent",
    page: Math.max(1, Number(params.get("page") || "1") || 1),
    page_size: 12,
  };
}

function WritersMarketplaceContent() {
  const router = useRouter();
  const searchParams = useSearchParams();

  const [query, setQuery] = React.useState<WriterSearchQuery>(() =>
    parseQueryFromParams(searchParams)
  );
  const [searchInput, setSearchInput] = React.useState(query.search || "");
  const [filtersMeta, setFiltersMeta] = React.useState<WriterFilterOptions>({
    subjects: [],
    languages: [],
    work_types: WORK_PREFERENCE_OPTIONS.map((o) => o.value),
    qualifications: [],
    degrees: [],
  });
  const [data, setData] = React.useState<PublicWritersPage | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);
  const [mobileFiltersOpen, setMobileFiltersOpen] = React.useState(false);

  React.useEffect(() => {
    writersApi
      .filters()
      .then(setFiltersMeta)
      .catch(() => {
        /* Fallback defaults remain usable */
      });
  }, []);

  const applyQuery = React.useCallback(
    (patch: Partial<WriterSearchQuery>, resetPage = true) => {
      setQuery((prev) => {
        const next: WriterSearchQuery = {
          ...prev,
          ...patch,
          page: resetPage ? 1 : (patch.page ?? prev.page ?? 1),
        };
        const qs = buildWriterQueryParams(next);
        router.replace(`/writers${qs ? `?${qs}` : ""}`, { scroll: false });
        return next;
      });
    },
    [router]
  );

  React.useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);
    writersApi
      .list(query)
      .then((res) => {
        if (!cancelled) setData(res);
      })
      .catch((err) => {
        if (!cancelled) {
          setError(
            err instanceof ApiClientError ? err.message : "Unable to load writers right now."
          );
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [query]);

  const clearAllFilters = () => {
    setSearchInput("");
    applyQuery({
      search: "",
      subject: "",
      language: "",
      work_type: "",
      min_experience: "",
      max_experience: "",
      availability: "",
      verified: "",
      qualification: "",
      degree_course: "",
      sort: "recent",
      page: 1,
    });
  };

  const activeChips: { label: string; onClear: () => void }[] = [];
  if (query.search)
    activeChips.push({
      label: `Search: "${query.search}"`,
      onClear: () => {
        setSearchInput("");
        applyQuery({ search: "" });
      },
    });
  if (query.subject)
    activeChips.push({ label: `Subject: ${query.subject}`, onClear: () => applyQuery({ subject: "" }) });
  if (query.language)
    activeChips.push({ label: `Language: ${query.language}`, onClear: () => applyQuery({ language: "" }) });
  if (query.work_type) {
    const label = WORK_PREFERENCE_OPTIONS.find((o) => o.value === query.work_type)?.label ?? query.work_type;
    activeChips.push({ label: `Work: ${label}`, onClear: () => applyQuery({ work_type: "" }) });
  }
  if (query.availability)
    activeChips.push({
      label: `Availability: ${query.availability}`,
      onClear: () => applyQuery({ availability: "" }),
    });
  if (query.verified === "true")
    activeChips.push({ label: "Verified only", onClear: () => applyQuery({ verified: "" }) });
  if (query.min_experience || query.max_experience)
    activeChips.push({
      label: `Experience: ${query.min_experience || "0"}–${query.max_experience || "+"} yrs`,
      onClear: () => applyQuery({ min_experience: "", max_experience: "" }),
    });
  if (query.qualification)
    activeChips.push({
      label: `Qualification: ${query.qualification}`,
      onClear: () => applyQuery({ qualification: "" }),
    });
  if (query.degree_course)
    activeChips.push({
      label: `Degree: ${query.degree_course}`,
      onClear: () => applyQuery({ degree_course: "" }),
    });

  const filterControls = (
    <div className="space-y-4">
      <div className="space-y-1.5">
        <Label htmlFor="f-subject">Subject</Label>
        <select
          id="f-subject"
          className="h-9 w-full rounded-md border border-input bg-background px-2.5 text-sm"
          value={query.subject || ""}
          onChange={(e) => applyQuery({ subject: e.target.value })}
        >
          <option value="">All subjects</option>
          {filtersMeta.subjects.map((s) => (
            <option key={s} value={s}>
              {s}
            </option>
          ))}
        </select>
      </div>

      <div className="space-y-1.5">
        <Label htmlFor="f-language">Language</Label>
        <select
          id="f-language"
          className="h-9 w-full rounded-md border border-input bg-background px-2.5 text-sm"
          value={query.language || ""}
          onChange={(e) => applyQuery({ language: e.target.value })}
        >
          <option value="">All languages</option>
          {filtersMeta.languages.map((l) => (
            <option key={l} value={l}>
              {l}
            </option>
          ))}
        </select>
      </div>

      <div className="space-y-1.5">
        <Label htmlFor="f-work-type">Work Type</Label>
        <select
          id="f-work-type"
          className="h-9 w-full rounded-md border border-input bg-background px-2.5 text-sm"
          value={query.work_type || ""}
          onChange={(e) => applyQuery({ work_type: e.target.value })}
        >
          <option value="">All work types</option>
          {WORK_PREFERENCE_OPTIONS.map((opt) => (
            <option key={opt.value} value={opt.value}>
              {opt.label}
            </option>
          ))}
        </select>
      </div>

      <div className="space-y-1.5">
        <Label htmlFor="f-exp">Experience</Label>
        <select
          id="f-exp"
          className="h-9 w-full rounded-md border border-input bg-background px-2.5 text-sm"
          value={`${query.min_experience || ""}-${query.max_experience || ""}`}
          onChange={(e) => {
            const [min = "", max = ""] = e.target.value.split("-");
            applyQuery({ min_experience: min, max_experience: max });
          }}
        >
          {EXPERIENCE_RANGES.map((r) => (
            <option key={r.label} value={`${r.min}-${r.max}`}>
              {r.label}
            </option>
          ))}
        </select>
      </div>

      <div className="space-y-1.5">
        <Label htmlFor="f-avail">Availability</Label>
        <select
          id="f-avail"
          className="h-9 w-full rounded-md border border-input bg-background px-2.5 text-sm"
          value={query.availability || ""}
          onChange={(e) => applyQuery({ availability: e.target.value })}
        >
          <option value="">Any availability</option>
          <option value="AVAILABLE">Available</option>
          <option value="UNAVAILABLE">Unavailable</option>
        </select>
      </div>

      <div className="space-y-1.5">
        <Label htmlFor="f-qual">Qualification</Label>
        <select
          id="f-qual"
          className="h-9 w-full rounded-md border border-input bg-background px-2.5 text-sm"
          value={query.qualification || ""}
          onChange={(e) => applyQuery({ qualification: e.target.value })}
        >
          <option value="">Any qualification</option>
          {filtersMeta.qualifications.map((q) => (
            <option key={q} value={q}>
              {q}
            </option>
          ))}
        </select>
      </div>

      <div className="space-y-1.5">
        <Label htmlFor="f-deg">Degree / Course</Label>
        <select
          id="f-deg"
          className="h-9 w-full rounded-md border border-input bg-background px-2.5 text-sm"
          value={query.degree_course || ""}
          onChange={(e) => applyQuery({ degree_course: e.target.value })}
        >
          <option value="">Any degree</option>
          {filtersMeta.degrees.map((d) => (
            <option key={d} value={d}>
              {d}
            </option>
          ))}
        </select>
      </div>

      <label className="flex items-center gap-2 pt-1 text-sm">
        <input
          type="checkbox"
          checked={query.verified === "true"}
          onChange={(e) => applyQuery({ verified: e.target.checked ? "true" : "" })}
        />
        Verified writers only
      </label>

      {activeChips.length > 0 ? (
        <Button variant="outline" size="sm" className="w-full" onClick={clearAllFilters}>
          Clear all filters
        </Button>
      ) : null}
    </div>
  );

  return (
    <div className="container space-y-6 py-10">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div className="space-y-1">
          <Badge variant="lime">Writer Discovery</Badge>
          <h1 className="text-3xl font-extrabold tracking-tight">Find Academic Writers</h1>
          <p className="text-sm text-muted-foreground">
            Browse publicly visible writer profiles by subject, language, work type, and experience.
          </p>
        </div>
        {data ? (
          <p className="font-mono text-xs text-muted-foreground">
            {data.total} {data.total === 1 ? "writer" : "writers"} found
          </p>
        ) : null}
      </div>

      <NearbyWriterPanel />

      {/* Search + Sort Bar */}
      <div className="flex flex-col gap-3 sm:flex-row">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            applyQuery({ search: searchInput });
          }}
          className="relative flex flex-1 gap-2"
        >
          <div className="relative flex-1">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
            <Input
              aria-label="Search writers"
              placeholder="Search by name, headline, subject, language, or education..."
              value={searchInput}
              onChange={(e) => setSearchInput(e.target.value)}
              className="pl-9"
            />
          </div>
          <Button type="submit" variant="default">
            Search
          </Button>
        </form>

        <div className="flex gap-2">
          <Button
            type="button"
            variant="outline"
            className="lg:hidden"
            onClick={() => setMobileFiltersOpen((prev) => !prev)}
          >
            <SlidersHorizontal className="h-4 w-4" />
            Filters
          </Button>
          <select
            aria-label="Sort writers"
            className="h-10 rounded-md border border-input bg-background px-3 text-sm"
            value={query.sort || "recent"}
            onChange={(e) => applyQuery({ sort: e.target.value as WriterSortOption })}
          >
            {SORT_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* Active Filter Chips */}
      {activeChips.length > 0 ? (
        <div className="flex flex-wrap items-center gap-2">
          {activeChips.map((chip) => (
            <button
              key={chip.label}
              type="button"
              onClick={chip.onClear}
              className="inline-flex items-center gap-1 rounded-full border border-border bg-secondary px-2.5 py-1 text-xs font-medium hover:bg-muted"
            >
              {chip.label}
              <X className="h-3 w-3" />
            </button>
          ))}
        </div>
      ) : null}

      {/* Mobile Filter Drawer */}
      {mobileFiltersOpen ? (
        <Card className="lg:hidden">
          <CardHeader className="flex flex-row items-center justify-between pb-3">
            <CardTitle className="text-base">Filters</CardTitle>
            <Button variant="ghost" size="icon" onClick={() => setMobileFiltersOpen(false)}>
              <X className="h-4 w-4" />
            </Button>
          </CardHeader>
          <CardContent>{filterControls}</CardContent>
        </Card>
      ) : null}

      {/* Main Content: Sidebar + Grid */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <aside className="hidden lg:col-span-3 lg:block">
          <Card className="sticky top-20">
            <CardHeader className="pb-3">
              <CardTitle className="text-base">Filters</CardTitle>
            </CardHeader>
            <CardContent>{filterControls}</CardContent>
          </Card>
        </aside>

        <div className="space-y-6 lg:col-span-9">
          {loading ? (
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
              {Array.from({ length: 6 }).map((_, idx) => (
                <Skeleton key={idx} className="h-64 w-full" />
              ))}
            </div>
          ) : null}

          {!loading && error ? (
            <Card className="border-destructive/40">
              <CardHeader>
                <CardTitle className="text-base">Unable to load writers</CardTitle>
                <p className="text-sm text-muted-foreground">{error}</p>
              </CardHeader>
            </Card>
          ) : null}

          {!loading && !error && data && data.items.length === 0 ? (
            <EmptyState
              icon={Users}
              title="No matching writers found"
              description="Try adjusting your search keywords or clearing one or more filters."
              action={
                <Button variant="outline" onClick={clearAllFilters}>
                  Clear filters
                </Button>
              }
            />
          ) : null}

          {!loading && !error && data && data.items.length > 0 ? (
            <>
              <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
                {data.items.map((writer) => (
                  <WriterCard key={writer.vendor_id} writer={writer} />
                ))}
              </div>

              {data.total_pages > 1 ? (
                <div className="flex items-center justify-between border-t border-border pt-4">
                  <p className="text-xs text-muted-foreground">
                    Page {data.page} of {data.total_pages}
                  </p>
                  <div className="flex gap-2">
                    <Button
                      variant="outline"
                      size="sm"
                      disabled={data.page <= 1}
                      onClick={() => applyQuery({ page: data.page - 1 }, false)}
                    >
                      Previous
                    </Button>
                    <Button
                      variant="outline"
                      size="sm"
                      disabled={data.page >= data.total_pages}
                      onClick={() => applyQuery({ page: data.page + 1 }, false)}
                    >
                      Next
                    </Button>
                  </div>
                </div>
              ) : null}
            </>
          ) : null}
        </div>
      </div>
    </div>
  );
}

export default function WritersMarketplacePage() {
  return (
    <PublicLayout>
      <React.Suspense fallback={<div className="container py-12"><Skeleton className="h-96 w-full" /></div>}>
        <WritersMarketplaceContent />
      </React.Suspense>
    </PublicLayout>
  );
}
