"use client";

import * as React from "react";
import { ProfileShell } from "@/components/profiles/profile-shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import {
  fetchAdminClients,
  fetchAdminUsers,
  updateAdminUserStatus,
  type AdminClientItem,
  type AdminUserItem,
} from "@/lib/api/admin-ops";

export default function AdminUsersPage() {
  const [users, setUsers] = React.useState<AdminUserItem[]>([]);
  const [clients, setClients] = React.useState<AdminClientItem[]>([]);
  const [total, setTotal] = React.useState(0);
  const [search, setSearch] = React.useState("");
  const [roleFilter, setRoleFilter] = React.useState("");
  const [loading, setLoading] = React.useState(true);
  const [busyId, setBusyId] = React.useState<string | null>(null);
  const [error, setError] = React.useState<string | null>(null);
  const [notice, setNotice] = React.useState<string | null>(null);

  const load = React.useCallback(async () => {
    setLoading(true);
    setError(null);
    const [uRes, cRes] = await Promise.allSettled([
      fetchAdminUsers({ search, role: roleFilter, page: 1, page_size: 50 }),
      fetchAdminClients(search),
    ]);
    if (uRes.status === "fulfilled") {
      setUsers(uRes.value.items);
      setTotal(uRes.value.total);
    } else {
      setError(uRes.reason instanceof Error ? uRes.reason.message : "Failed to load users.");
    }
    if (cRes.status === "fulfilled") {
      setClients(cRes.value);
    }
    setLoading(false);
  }, [search, roleFilter]);

  React.useEffect(() => {
    void load();
  }, [load]);

  async function toggleStatus(user: AdminUserItem) {
    const nextActive = !user.is_active;
    const actionLabel = nextActive ? "activate" : "suspend";
    const confirmed = window.confirm(`Are you sure you want to ${actionLabel} ${user.email}?`);
    if (!confirmed) return;

    const reason = window.prompt(`Enter reason to ${actionLabel} this account (min 5 chars):`);
    if (!reason || reason.trim().length < 5) {
      setError("A reason of at least 5 characters is required.");
      return;
    }

    try {
      setBusyId(user.id);
      setError(null);
      setNotice(null);
      await updateAdminUserStatus(user.id, nextActive, reason.trim());
      setNotice(`Account ${user.email} ${nextActive ? "activated" : "suspended"}.`);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update account status.");
    } finally {
      setBusyId(null);
    }
  }

  return (
    <ProfileShell portal="admin" pageTitle="Users & Client Directory">
      {error ? (
        <div role="alert" className="rounded-lg border border-destructive/40 bg-destructive/10 p-3 text-sm text-destructive">
          {error}
        </div>
      ) : null}
      {notice ? (
        <div className="rounded-lg border border-emerald-500/40 bg-emerald-500/10 p-3 text-sm text-emerald-700 dark:text-emerald-300">
          {notice}
        </div>
      ) : null}

      <div className="flex flex-wrap items-center gap-3">
        <Input
          className="w-64"
          placeholder="Search name or email..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
        <select
          value={roleFilter}
          onChange={(e) => setRoleFilter(e.target.value)}
          className="h-10 rounded-md border border-input bg-background px-3 text-sm"
        >
          <option value="">All Roles</option>
          <option value="CLIENT">CLIENT</option>
          <option value="VENDOR">VENDOR</option>
          <option value="ADMIN">ADMIN</option>
        </select>
        <span className="text-xs text-muted-foreground">Total matched: {total}</span>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Registered Users</CardTitle>
          <CardDescription>Activate or suspend user accounts with mandatory audit reasons.</CardDescription>
        </CardHeader>
        <CardContent>
          {loading ? (
            <p className="text-sm text-muted-foreground">Loading users...</p>
          ) : users.length === 0 ? (
            <p className="text-sm text-muted-foreground">No matching users found.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b text-left text-muted-foreground">
                    <th className="py-2 pr-4">User</th>
                    <th className="py-2 pr-4">Roles</th>
                    <th className="py-2 pr-4">Status</th>
                    <th className="py-2 text-right">Action</th>
                  </tr>
                </thead>
                <tbody>
                  {users.map((u) => (
                    <tr key={u.id} className="border-b last:border-0">
                      <td className="py-2 pr-4">
                        <p className="font-medium">{u.full_name}</p>
                        <p className="text-xs text-muted-foreground">{u.email}</p>
                      </td>
                      <td className="py-2 pr-4">
                        <div className="flex flex-wrap gap-1">
                          {u.roles.map((r) => (
                            <Badge key={r} variant="outline">{r}</Badge>
                          ))}
                        </div>
                      </td>
                      <td className="py-2 pr-4">
                        <Badge variant={u.is_active ? "default" : "destructive"}>
                          {u.is_active ? "Active" : "Suspended"}
                        </Badge>
                      </td>
                      <td className="py-2 text-right">
                        <Button
                          size="sm"
                          variant={u.is_active ? "outline" : "default"}
                          disabled={busyId === u.id}
                          onClick={() => void toggleStatus(u)}
                        >
                          {u.is_active ? "Suspend" : "Activate"}
                        </Button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Client Directory</CardTitle>
          <CardDescription>Client locations, profile completion, and order totals.</CardDescription>
        </CardHeader>
        <CardContent>
          {clients.length === 0 ? (
            <p className="text-sm text-muted-foreground">No client profiles found.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b text-left text-muted-foreground">
                    <th className="py-2 pr-4">Client</th>
                    <th className="py-2 pr-4">Location</th>
                    <th className="py-2 pr-4">Profile</th>
                    <th className="py-2">Orders</th>
                  </tr>
                </thead>
                <tbody>
                  {clients.map((c) => (
                    <tr key={c.user_id} className="border-b last:border-0">
                      <td className="py-2 pr-4">
                        <p className="font-medium">{c.full_name}</p>
                        <p className="text-xs text-muted-foreground">{c.email}</p>
                      </td>
                      <td className="py-2 pr-4 text-xs text-muted-foreground">
                        {[c.city, c.state].filter(Boolean).join(", ") || "—"}
                      </td>
                      <td className="py-2 pr-4">{c.completion_percentage}%</td>
                      <td className="py-2 font-medium">{c.order_count}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardContent>
      </Card>
    </ProfileShell>
  );
}
