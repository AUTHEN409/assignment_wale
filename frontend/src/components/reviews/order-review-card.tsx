"use client";

import * as React from "react";
import { Loader2, Star } from "lucide-react";
import { toast } from "sonner";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ApiClientError } from "@/lib/api/client";
import {
  createOrderReview,
  fetchOrderReview,
  replyToVendorReview,
  updateOrderReview,
  type OrderReviewDetail,
} from "@/lib/api/reviews";

interface OrderReviewCardProps {
  orderId: string;
  orderStatus: string;
  viewerRole: "CLIENT" | "VENDOR" | "ADMIN";
}

export function OrderReviewCard({ orderId, orderStatus, viewerRole }: OrderReviewCardProps) {
  const [review, setReview] = React.useState<OrderReviewDetail | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [saving, setSaving] = React.useState(false);
  const [editing, setEditing] = React.useState(false);
  const [rating, setRating] = React.useState(5);
  const [comment, setComment] = React.useState("");
  const [replyText, setReplyText] = React.useState("");
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    let active = true;
    setLoading(true);
    fetchOrderReview(orderId)
      .then((data) => {
        if (!active) return;
        setReview(data);
        if (data) {
          setRating(data.rating);
          setComment(data.comment || "");
        }
        setError(null);
      })
      .catch((err) => {
        if (active) {
          setError(err instanceof ApiClientError ? err.message : "Failed to load review.");
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [orderId]);

  if (orderStatus !== "COMPLETED" && !review) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      const saved = review
        ? await updateOrderReview(orderId, { rating, comment })
        : await createOrderReview(orderId, { rating, comment });
      setReview(saved);
      setEditing(false);
      toast.success(review ? "Review updated" : "Review submitted");
    } catch (err) {
      toast.error(err instanceof ApiClientError ? err.message : "Could not save review.");
    } finally {
      setSaving(false);
    }
  };

  const handleVendorReply = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!review || !replyText.trim()) return;
    setSaving(true);
    try {
      const updated = await replyToVendorReview(review.id, replyText.trim());
      setReview(updated);
      setReplyText("");
      toast.success("Reply posted");
    } catch (err) {
      toast.error(err instanceof ApiClientError ? err.message : "Could not post reply.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <Card>
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <CardTitle className="text-base">Verified Order Review</CardTitle>
            <CardDescription>
              Only the client of a completed order can submit one review (editable within 7 days).
            </CardDescription>
          </div>
          {review?.is_hidden ? <Badge variant="outline">Hidden by Moderation</Badge> : null}
        </div>
      </CardHeader>
      <CardContent className="space-y-4">
        {loading ? (
          <p className="text-sm text-muted-foreground">Loading review...</p>
        ) : error ? (
          <p className="text-sm text-destructive">{error}</p>
        ) : !review && viewerRole === "CLIENT" ? (
          <form onSubmit={(e) => void handleSubmit(e)} className="space-y-3">
            <div className="flex items-center gap-1" role="radiogroup" aria-label="Rating">
              {[1, 2, 3, 4, 5].map((n) => (
                <button
                  key={n}
                  type="button"
                  aria-label={`Rate ${n} star${n > 1 ? "s" : ""}`}
                  onClick={() => setRating(n)}
                  className="rounded p-1 hover:bg-secondary"
                >
                  <Star
                    className={`h-5 w-5 ${n <= rating ? "fill-amber-400 text-amber-400" : "text-muted-foreground"}`}
                  />
                </button>
              ))}
              <span className="ml-2 text-sm font-medium">{rating} / 5</span>
            </div>
            <textarea
              rows={3}
              maxLength={2000}
              placeholder="Share honest feedback about clarity, formatting, and timeliness (optional)."
              value={comment}
              onChange={(e) => setComment(e.target.value)}
              className="flex w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
            />
            <Button type="submit" variant="lime" size="sm" disabled={saving}>
              {saving ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
              Submit Review
            </Button>
          </form>
        ) : !review ? (
          <p className="text-sm text-muted-foreground">No review submitted yet.</p>
        ) : editing && viewerRole === "CLIENT" ? (
          <form onSubmit={(e) => void handleSubmit(e)} className="space-y-3">
            <div className="flex items-center gap-1" role="radiogroup" aria-label="Edit rating">
              {[1, 2, 3, 4, 5].map((n) => (
                <button
                  key={n}
                  type="button"
                  aria-label={`Rate ${n} star${n > 1 ? "s" : ""}`}
                  onClick={() => setRating(n)}
                  className="rounded p-1 hover:bg-secondary"
                >
                  <Star
                    className={`h-5 w-5 ${n <= rating ? "fill-amber-400 text-amber-400" : "text-muted-foreground"}`}
                  />
                </button>
              ))}
            </div>
            <textarea
              rows={3}
              maxLength={2000}
              value={comment}
              onChange={(e) => setComment(e.target.value)}
              className="flex w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
            />
            <div className="flex gap-2">
              <Button type="submit" variant="lime" size="sm" disabled={saving}>
                {saving ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
                Save Changes
              </Button>
              <Button type="button" variant="outline" size="sm" onClick={() => setEditing(false)}>
                Cancel
              </Button>
            </div>
          </form>
        ) : (
          <div className="space-y-3">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-1" aria-label={`Rated ${review.rating} out of 5`}>
                {[1, 2, 3, 4, 5].map((n) => (
                  <Star
                    key={n}
                    className={`h-4 w-4 ${n <= review.rating ? "fill-amber-400 text-amber-400" : "text-muted-foreground"}`}
                  />
                ))}
                <span className="ml-1.5 text-sm font-semibold">{review.rating} / 5</span>
              </div>
              {viewerRole === "CLIENT" && review.can_edit ? (
                <Button type="button" variant="outline" size="sm" onClick={() => setEditing(true)}>
                  Edit Review
                </Button>
              ) : null}
            </div>
            {review.comment ? (
              <p className="whitespace-pre-wrap text-sm text-foreground">{review.comment}</p>
            ) : null}
            {review.vendor_reply ? (
              <div className="rounded-md border border-border bg-muted/40 p-3 text-sm">
                <p className="text-xs font-semibold text-muted-foreground">Writer reply</p>
                <p className="mt-1 whitespace-pre-wrap text-foreground">{review.vendor_reply}</p>
              </div>
            ) : viewerRole === "VENDOR" && !review.is_hidden ? (
              <form onSubmit={(e) => void handleVendorReply(e)} className="space-y-2">
                <textarea
                  rows={2}
                  maxLength={2000}
                  required
                  placeholder="Write a single public reply to this review..."
                  value={replyText}
                  onChange={(e) => setReplyText(e.target.value)}
                  className="flex w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
                />
                <Button type="submit" variant="outline" size="sm" disabled={saving}>
                  Post Reply
                </Button>
              </form>
            ) : null}
          </div>
        )}
      </CardContent>
    </Card>
  );
}
