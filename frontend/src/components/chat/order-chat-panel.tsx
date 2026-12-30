"use client";

import * as React from "react";
import { Download, Lock, MessageSquare, Paperclip, RefreshCw, Send, ShieldAlert, Unlock } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Skeleton } from "@/components/ui/skeleton";
import {
  adminLockConversation,
  adminModerateMessage,
  CHANNEL_LABELS,
  FILE_CATEGORY_LABELS,
  formatBytes,
  getConversationMessages,
  getOrderFileDownloadUrl,
  listConversationFiles,
  listOrderChatAudit,
  listOrderConversations,
  markConversationRead,
  sendConversationMessage,
  uploadConversationFile,
  type ChatAuditEvent,
  type ConversationSummary,
  type OrderFileCategory,
  type OrderFileRecord,
  type OrderMessage,
} from "@/lib/api/chat";

interface OrderChatPanelProps {
  orderId: string;
  role: "CLIENT" | "VENDOR" | "ADMIN";
}

const POLL_INTERVAL_MS = 15000;

export function OrderChatPanel({ orderId, role }: OrderChatPanelProps) {
  const [conversations, setConversations] = React.useState<ConversationSummary[]>([]);
  const [activeId, setActiveId] = React.useState<string | null>(null);
  const [messages, setMessages] = React.useState<OrderMessage[]>([]);
  const [files, setFiles] = React.useState<OrderFileRecord[]>([]);
  const [auditEvents, setAuditEvents] = React.useState<ChatAuditEvent[]>([]);

  const [loading, setLoading] = React.useState(true);
  const [sending, setSending] = React.useState(false);
  const [uploading, setUploading] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const [feedback, setFeedback] = React.useState<string | null>(null);

  const [body, setBody] = React.useState("");
  const [fileCategory, setFileCategory] = React.useState<OrderFileCategory>(
    role === "VENDOR" ? "FINAL_DELIVERY" : "REFERENCE_MATERIAL"
  );
  const [selectedFile, setSelectedFile] = React.useState<File | null>(null);
  const fileInputRef = React.useRef<HTMLInputElement | null>(null);

  const activeConversation = React.useMemo(
    () => conversations.find((c) => c.id === activeId) ?? null,
    [conversations, activeId]
  );

  const loadConversations = React.useCallback(async () => {
    try {
      const list = await listOrderConversations(orderId);
      setConversations(list);
      setActiveId((prev) => prev ?? list[0]?.id ?? null);
      if (role === "ADMIN") {
        const events = await listOrderChatAudit(orderId);
        setAuditEvents(events);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load conversations.");
    } finally {
      setLoading(false);
    }
  }, [orderId, role]);

  const loadActiveThread = React.useCallback(
    async (convId: string, markRead = false) => {
      try {
        const [msgRes, fileRes] = await Promise.all([
          getConversationMessages(convId),
          listConversationFiles(convId),
        ]);
        setMessages(msgRes.items);
        setFiles(fileRes.items);
        setConversations((prev) =>
          prev.map((c) => (c.id === convId ? msgRes.conversation : c))
        );
        const lastMsg = msgRes.items[msgRes.items.length - 1];
        if (markRead && lastMsg && msgRes.conversation.unread_count > 0) {
          const updated = await markConversationRead(convId, lastMsg.id);
          setConversations((prev) =>
            prev.map((c) => (c.id === convId ? updated : c))
          );
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to load messages.");
      }
    },
    []
  );

  React.useEffect(() => {
    void loadConversations();
  }, [loadConversations]);

  React.useEffect(() => {
    if (!activeId) return;
    void loadActiveThread(activeId, true);
  }, [activeId, loadActiveThread]);

  // Authenticated REST polling fallback (pauses when tab is hidden)
  React.useEffect(() => {
    if (!activeId) return;
    const timer = window.setInterval(() => {
      if (document.visibilityState === "visible") {
        void loadActiveThread(activeId, false);
      }
    }, POLL_INTERVAL_MS);
    return () => window.clearInterval(timer);
  }, [activeId, loadActiveThread]);

  async function handleSend() {
    if (!activeId || !body.trim()) return;
    setSending(true);
    setError(null);
    setFeedback(null);
    try {
      await sendConversationMessage(activeId, body.trim());
      setBody("");
      await loadActiveThread(activeId, true);
      if (role === "ADMIN") {
        void loadConversations();
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to send message.");
    } finally {
      setSending(false);
    }
  }

  async function handleUpload() {
    if (!activeId || !selectedFile) return;
    setUploading(true);
    setError(null);
    setFeedback(null);
    try {
      const record = await uploadConversationFile(activeId, {
        file: selectedFile,
        category: fileCategory,
      });
      setSelectedFile(null);
      if (fileInputRef.current) {
        fileInputRef.current.value = "";
      }
      setFeedback(
        record.scan_status === "CLEAN"
          ? `Uploaded ${record.original_filename} (v${record.version_number}).`
          : `Uploaded ${record.original_filename} (v${record.version_number}) — scan status: ${record.scan_status}.`
      );
      await loadActiveThread(activeId, false);
      if (role === "ADMIN") {
        void loadConversations();
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "File upload failed.");
    } finally {
      setUploading(false);
    }
  }

  async function handleModerate(messageId: string) {
    setError(null);
    setFeedback(null);
    try {
      await adminModerateMessage(messageId, "Moderated by administrator for policy compliance.");
      setFeedback("Message moderated; immutable audit record saved.");
      if (activeId) {
        await loadActiveThread(activeId, false);
      }
      await loadConversations();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Moderation failed.");
    }
  }

  async function handleToggleLock() {
    if (!activeConversation) return;
    setError(null);
    setFeedback(null);
    try {
      const nextState = !activeConversation.is_locked;
      const updated = await adminLockConversation(
        activeConversation.id,
        nextState,
        nextState ? "Locked by admin during review." : "Unlocked by admin."
      );
      setConversations((prev) =>
        prev.map((c) => (c.id === updated.id ? updated : c))
      );
      setFeedback(nextState ? "Conversation locked." : "Conversation unlocked.");
      await loadConversations();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Lock toggle failed.");
    }
  }

  return (
    <Card>
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <CardTitle className="flex items-center gap-2 text-base">
              <MessageSquare className="h-4 w-4" /> Order Messages & Private Files
            </CardTitle>
            <CardDescription>
              Updates sync via authenticated polling every 15s (no public file URLs). Admin
              internal notes remain strictly separate.
            </CardDescription>
          </div>
          <Button
            variant="outline"
            size="sm"
            onClick={() => {
              void loadConversations();
              if (activeId) void loadActiveThread(activeId, true);
            }}
          >
            <RefreshCw className="mr-1 h-3.5 w-3.5" /> Refresh
          </Button>
        </div>
      </CardHeader>
      <CardContent className="space-y-4">
        {error ? (
          <div className="rounded-md border border-destructive/40 bg-destructive/10 p-3 text-sm text-destructive">
            {error}
          </div>
        ) : null}
        {feedback ? (
          <div className="rounded-md border border-primary/40 bg-primary/10 p-3 text-sm text-foreground">
            {feedback}
          </div>
        ) : null}

        {loading ? (
          <Skeleton className="h-40 w-full" />
        ) : conversations.length === 0 ? (
          <p className="text-sm text-muted-foreground">No conversations available for this order.</p>
        ) : (
          <>
            {/* Channel Tabs */}
            <div className="flex flex-wrap items-center gap-2">
              {conversations.map((conv) => (
                <Button
                  key={conv.id}
                  size="sm"
                  variant={conv.id === activeId ? "default" : "outline"}
                  onClick={() => setActiveId(conv.id)}
                  className="gap-1.5"
                >
                  {conv.is_locked ? <Lock className="h-3.5 w-3.5" /> : null}
                  <span>{CHANNEL_LABELS[conv.channel]}</span>
                  {conv.unread_count > 0 ? (
                    <Badge variant="destructive" className="ml-1 h-5 px-1.5 text-[10px]">
                      {conv.unread_count}
                    </Badge>
                  ) : null}
                </Button>
              ))}
              {role === "ADMIN" && activeConversation ? (
                <Button
                  size="sm"
                  variant="ghost"
                  className="ml-auto"
                  onClick={() => void handleToggleLock()}
                >
                  {activeConversation.is_locked ? (
                    <>
                      <Unlock className="mr-1 h-3.5 w-3.5" /> Unlock
                    </>
                  ) : (
                    <>
                      <Lock className="mr-1 h-3.5 w-3.5" /> Lock
                    </>
                  )}
                </Button>
              ) : null}
            </div>

            {/* Messages Thread */}
            <div className="max-h-96 space-y-3 overflow-y-auto rounded-md border border-border bg-muted/20 p-3">
              {messages.length === 0 ? (
                <p className="py-6 text-center text-sm text-muted-foreground">
                  No messages in this channel yet. Start the conversation below.
                </p>
              ) : (
                messages.map((msg) => (
                  <div
                    key={msg.id}
                    className="rounded-md border border-border bg-background p-3 text-sm"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <span className="font-medium text-foreground">
                          {msg.sender_display_name || "Participant"}
                        </span>
                        <Badge variant="outline" className="font-mono text-[10px]">
                          {msg.sender_role}
                        </Badge>
                      </div>
                      <div className="flex items-center gap-2">
                        <span className="text-xs text-muted-foreground">
                          {new Date(msg.created_at).toLocaleString()}
                        </span>
                        {role === "ADMIN" && !msg.is_moderated ? (
                          <Button
                            size="sm"
                            variant="ghost"
                            className="h-6 px-2 text-xs text-destructive"
                            onClick={() => void handleModerate(msg.id)}
                          >
                            <ShieldAlert className="mr-1 h-3 w-3" /> Moderate
                          </Button>
                        ) : null}
                      </div>
                    </div>
                    <p
                      className={`mt-1.5 whitespace-pre-wrap ${
                        msg.is_moderated ? "italic text-muted-foreground" : "text-foreground"
                      }`}
                    >
                      {msg.body}
                    </p>
                  </div>
                ))
              )}
            </div>

            {/* Composer */}
            <div className="flex flex-col gap-2 sm:flex-row">
              <Label htmlFor={`chat-input-${orderId}`} className="sr-only">
                Message body
              </Label>
              <Input
                id={`chat-input-${orderId}`}
                value={body}
                onChange={(e) => setBody(e.target.value)}
                maxLength={4000}
                disabled={sending || (activeConversation?.is_locked === true && role !== "ADMIN")}
                placeholder={
                  activeConversation?.is_locked && role !== "ADMIN"
                    ? "Conversation is locked by an administrator."
                    : "Write a message (max 4,000 chars)..."
                }
                onKeyDown={(e) => {
                  if (e.key === "Enter" && !e.shiftKey) {
                    e.preventDefault();
                    void handleSend();
                  }
                }}
              />
              <Button
                disabled={
                  sending ||
                  !body.trim() ||
                  (activeConversation?.is_locked === true && role !== "ADMIN")
                }
                onClick={() => void handleSend()}
              >
                <Send className="mr-1.5 h-4 w-4" /> Send
              </Button>
            </div>

            {/* Private Attachments */}
            <div className="space-y-3 border-t border-border pt-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h4 className="flex items-center gap-1.5 text-sm font-semibold text-foreground">
                  <Paperclip className="h-4 w-4" /> Channel Files ({files.length})
                </h4>
              </div>

              <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
                <select
                  aria-label="File category"
                  value={fileCategory}
                  onChange={(e) => setFileCategory(e.target.value as OrderFileCategory)}
                  className="h-9 rounded-md border border-input bg-background px-3 text-sm text-foreground"
                >
                  {(Object.keys(FILE_CATEGORY_LABELS) as OrderFileCategory[]).map((cat) => (
                    <option key={cat} value={cat}>
                      {FILE_CATEGORY_LABELS[cat]}
                    </option>
                  ))}
                </select>
                <Input
                  ref={fileInputRef}
                  type="file"
                  accept=".pdf,.txt,.docx,.png,.jpg,.jpeg,.webp"
                  onChange={(e) => setSelectedFile(e.target.files?.[0] ?? null)}
                  className="flex-1"
                />
                <Button
                  variant="outline"
                  disabled={
                    uploading ||
                    !selectedFile ||
                    (activeConversation?.is_locked === true && role !== "ADMIN")
                  }
                  onClick={() => void handleUpload()}
                >
                  {uploading ? "Uploading..." : "Upload"}
                </Button>
              </div>

              {files.length === 0 ? (
                <p className="text-xs text-muted-foreground">
                  No files uploaded to this channel yet. Allowed: PDF, DOCX, TXT, PNG, JPG, WEBP.
                </p>
              ) : (
                <ul className="space-y-2">
                  {files.map((f) => (
                    <li
                      key={f.id}
                      className="flex flex-col gap-2 rounded-md border border-border p-2.5 text-xs sm:flex-row sm:items-center sm:justify-between"
                    >
                      <div className="space-y-0.5">
                        <p className="font-medium text-foreground">
                          {f.original_filename}{" "}
                          <span className="font-mono text-muted-foreground">
                            v{f.version_number}
                          </span>
                        </p>
                        <p className="text-muted-foreground">
                          {FILE_CATEGORY_LABELS[f.category]} · {formatBytes(f.size_bytes)} ·{" "}
                          {f.uploader_role} · SHA-256: {f.sha256_checksum.slice(0, 12)}…
                        </p>
                      </div>
                      <div className="flex items-center gap-2">
                        <Badge
                          variant={
                            f.scan_status === "CLEAN"
                              ? "default"
                              : f.scan_status === "INFECTED"
                                ? "destructive"
                                : "outline"
                          }
                        >
                          {f.scan_status}
                        </Badge>
                        {f.download_allowed ? (
                          <Button asChild size="sm" variant="outline">
                            <a
                              href={getOrderFileDownloadUrl(f.id)}
                              target="_blank"
                              rel="noopener noreferrer"
                            >
                              <Download className="mr-1 h-3.5 w-3.5" /> Download
                            </a>
                          </Button>
                        ) : (
                          <span className="text-[11px] text-muted-foreground">
                            Scan required
                          </span>
                        )}
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </div>

            {role === "ADMIN" && auditEvents.length > 0 ? (
              <div className="space-y-2 border-t border-border pt-4">
                <h4 className="text-sm font-semibold text-foreground">
                  Chat & File Audit Trail (Admin Only)
                </h4>
                <ul className="max-h-40 space-y-1 overflow-y-auto text-xs text-muted-foreground">
                  {auditEvents.slice(0, 15).map((ev) => (
                    <li key={ev.id}>
                      <span className="font-mono text-foreground">{ev.action}</span> ·{" "}
                      {ev.actor_role} · {new Date(ev.created_at).toLocaleString()}
                      {ev.detail ? ` — ${ev.detail}` : ""}
                    </li>
                  ))}
                </ul>
              </div>
            ) : null}
          </>
        )}
      </CardContent>
    </Card>
  );
}
