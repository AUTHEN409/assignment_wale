"use client";

import * as React from "react";
import { Star } from "lucide-react";

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { fetchPublicWriterReviews, type PublicWriterReviewsPage } from "@/lib/api/reviews";

export function WriterReviewsSection({ vendorId }: { vendorId: string }) {
  const [data, setData] = React.useState<PublicWriterReviewsPage | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    let active = true;
    setLoading(true);
    fetchPublicWriterReviews(vendorId, 1, 20)
      .then((res) => {
        if (active) {
          setData(res);
          setError(null);
        }
      })
      .catch(() => {
        if (active) setError("Could not load reviews right now.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [vendorId]);

  return (
    <Card>
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <CardTitle className="text-base">Verified Client Reviews</CardTitle>
            <CardDescription>
              Ratings come exclusively from completed orders on Assignment Wale.
            </CardDescription>
          </div>
          {data && data.review_count > 0 && data.average_rating !== null ? (
            <div className="flex items-center gap-1.5 text-sm font-semibold">
              <Star className="h-4 w-4 fill-amber-400 text-amber-400" />
              <span>{data.average_rating.toFixed(2)}</span>
              <span className="font-normal text-muted-foreground">({data.review_count})</span>
            </div>
          ) : null}
        </div>
      </CardHeader>
      <CardContent className="space-y-4">
        {loading ? (
          <p className="text-sm text-muted-foreground">Loading reviews...</p>
        ) : error ? (
          <p className="text-sm text-destructive">{error}</p>
        ) : !data || data.items.length === 0 ? (
          <p className="text-sm text-muted-foreground">No reviews yet.</p>
        ) : (
          <div className="space-y-3">
            {data.items.map((item) => (
              <div key={item.id} className="rounded-lg border border-border p-4 text-sm">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-semibold text-foreground">{item.reviewer_label}</span>
                  <div className="flex items-center gap-0.5" aria-label={`${item.rating} stars`}>
                    {[1, 2, 3, 4, 5].map((n) => (
                      <Star
                        key={n}
                        className={`h-3.5 w-3.5 ${n <= item.rating ? "fill-amber-400 text-amber-400" : "text-muted-foreground"}`}
                      />
                    ))}
                  </div>
                </div>
                {item.comment ? (
                  <p className="mt-2 whitespace-pre-wrap text-muted-foreground">{item.comment}</p>
                ) : null}
                {item.vendor_reply ? (
                  <div className="mt-3 rounded border border-border bg-muted/40 p-2.5">
                    <p className="text-xs font-semibold text-muted-foreground">Writer reply</p>
                    <p className="mt-0.5 whitespace-pre-wrap text-foreground">
                      {item.vendor_reply}
                    </p>
                  </div>
                ) : null}
              </div>
            ))}
          </div>
        )}
      </CardContent>
    </Card>
  );
}
