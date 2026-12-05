"use client";

import { useEffect, useState } from "react";

import { AppShell } from "@/components/AppShell";
import { useAuth } from "@/components/AuthProvider";
import { apiFetch } from "@/lib/api";
import type {
  AdminInvitation,
  AdminInvitationList,
  AdminUsage,
  AdminUser,
  SystemInfo,
} from "@/lib/types";

export default function AdminPage() {
  const { user } = useAuth();
  const [users, setUsers] = useState<AdminUser[]>([]);
  const [invitations, setInvitations] = useState<AdminInvitation[]>([]);
  const [usage, setUsage] = useState<AdminUsage | null>(null);
  const [system, setSystem] = useState<SystemInfo | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [inviteEmail, setInviteEmail] = useState("");
  const [inviteRole, setInviteRole] = useState("user");
  const [createdToken, setCreatedToken] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);

  async function load() {
    setLoading(true);
    setError("");

    try {
      const [userData, invitationData, usageData, systemData] =
        await Promise.all([
        apiFetch<{ users: AdminUser[]; total: number }>(
          "/admin/users?limit=200",
        ),
        apiFetch<AdminInvitationList>(
          "/admin/invitations?limit=200",
        ),
        apiFetch<AdminUsage>("/admin/usage"),
        apiFetch<SystemInfo>("/system/info"),
      ]);
      setUsers(userData.users);
      setInvitations(invitationData.invitations);
      setUsage(usageData);
      setSystem(systemData);
    } catch (loadError) {
      setError(
        loadError instanceof Error
          ? loadError.message
          : "Unable to load administration data.",
      );
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    if (user?.role === "admin") {
      void load();
    } else if (user) {
      setLoading(false);
    }
  }, [user]);

  async function createInvitation(event: React.FormEvent) {
    event.preventDefault();
    setCreating(true);
    setError("");
    setNotice("");
    setCreatedToken(null);

    try {
      const data = await apiFetch<AdminInvitation>("/admin/invitations", {
        method: "POST",
        body: JSON.stringify({
          email: inviteEmail,
          role: inviteRole,
        }),
      });
      setCreatedToken(data.dev_token ?? null);
      setInviteEmail("");
      setNotice(
        "Invitation created. In production the token is sent by email.",
      );
      await load();
    } catch (createError) {
      setError(
        createError instanceof Error
          ? createError.message
          : "Unable to create invitation.",
      );
    } finally {
      setCreating(false);
    }
  }

  async function revokeInvitation(invitationId: string) {
    try {
      await apiFetch(`/admin/invitations/${invitationId}`, {
        method: "DELETE",
      });
      await load();
    } catch (revokeError) {
      setError(
        revokeError instanceof Error
          ? revokeError.message
          : "Unable to revoke invitation.",
      );
    }
  }

  async function updateUser(
    adminUser: AdminUser,
    changes: Record<string, unknown>,
  ) {
    try {
      await apiFetch(`/admin/users/${adminUser.id}`, {
        method: "PATCH",
        body: JSON.stringify(changes),
      });
      await load();
    } catch (updateError) {
      setError(
        updateError instanceof Error
          ? updateError.message
          : "Unable to update user.",
      );
    }
  }

  if (user && user.role !== "admin") {
    return (
      <AppShell title="Administration" subtitle="Restricted access">
        <div className="rounded-2xl border border-red-500/20 bg-red-500/[0.07] p-6 text-sm text-red-300">
          Administrator access is required.
        </div>
      </AppShell>
    );
  }

  return (
    <AppShell
      title="Administration"
      subtitle="Controlled-beta invitations, accounts, and usage"
    >
      <div className="space-y-5">
        {error && (
          <div
            role="alert"
            className="rounded-xl border border-red-500/20 bg-red-500/[0.07] p-3 text-sm text-red-300"
          >
            {error}
          </div>
        )}

        {notice && (
          <div className="rounded-xl border border-emerald-400/20 bg-emerald-400/10 p-3 text-sm text-emerald-300">
            {notice}
          </div>
        )}

        {usage && (
          <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <div className="rounded-2xl border border-white/[0.07] bg-[#101727] p-4">
              <p className="text-xs text-slate-500">Users</p>
              <p className="mt-2 text-2xl font-bold">{usage.users}</p>
            </div>
            <div className="rounded-2xl border border-white/[0.07] bg-[#101727] p-4">
              <p className="text-xs text-slate-500">Requests today</p>
              <p className="mt-2 text-2xl font-bold">{usage.requests_today}</p>
            </div>
            <div className="rounded-2xl border border-white/[0.07] bg-[#101727] p-4">
              <p className="text-xs text-slate-500">Requests total</p>
              <p className="mt-2 text-2xl font-bold">{usage.requests_total}</p>
            </div>
            <div className="rounded-2xl border border-white/[0.07] bg-[#101727] p-4">
              <p className="text-xs text-slate-500">Cost</p>
              <p className="mt-2 text-2xl font-bold">
                {usage.cost_available && usage.cost_usd_total !== null
                  ? `$${usage.cost_usd_total.toFixed(4)}`
                  : "Unknown"}
              </p>
            </div>
          </section>
        )}

        <div className="grid gap-5 xl:grid-cols-2">
          <section className="rounded-2xl border border-white/[0.07] bg-[#101727] p-5">
            <h2 className="font-semibold">Invite a beta user</h2>
            <p className="mt-1 text-xs text-slate-500">
              {system?.registration_enabled
                ? "Public registration is enabled; invitations can still pre-approve users."
                : "Public registration is disabled; invitations are the controlled access path."}
            </p>

            <form onSubmit={createInvitation} className="mt-4 space-y-3">
              <input
                type="email"
                required
                value={inviteEmail}
                onChange={(event) => setInviteEmail(event.target.value)}
                placeholder="Invitee email"
                className="w-full rounded-xl border border-white/10 bg-[#0b1020] px-3 py-2 text-sm outline-none focus:border-blue-400"
              />
              <select
                value={inviteRole}
                onChange={(event) => setInviteRole(event.target.value)}
                className="w-full rounded-xl border border-white/10 bg-[#0b1020] px-3 py-2 text-xs text-slate-200"
              >
                <option value="user">Standard user</option>
                <option value="admin">Administrator</option>
              </select>
              <button
                type="submit"
                disabled={creating}
                className="rounded-xl bg-blue-600 px-4 py-2 text-xs font-semibold text-white disabled:opacity-40"
              >
                {creating ? "Creating..." : "Create invitation"}
              </button>
            </form>

            {createdToken && (
              <code className="mt-3 block break-all rounded-xl border border-white/10 bg-[#0b1020] p-3 text-xs text-amber-200">
                {createdToken}
              </code>
            )}

            <div className="mt-5 space-y-2">
              {invitations.map((invitation) => (
                <div
                  key={invitation.id}
                  className="rounded-xl border border-white/[0.07] bg-white/[0.02] p-3 text-xs"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="min-w-0">
                      <p className="truncate text-slate-200">
                        {invitation.email}
                      </p>
                      <p className="mt-1 text-[10px] text-slate-500">
                        {invitation.role} ·{" "}
                        {invitation.used_at
                          ? "used"
                          : invitation.revoked_at
                            ? "revoked"
                            : `expires ${new Date(invitation.expires_at).toLocaleString()}`}
                      </p>
                    </div>
                    {!invitation.used_at && !invitation.revoked_at && (
                      <button
                        type="button"
                        onClick={() => void revokeInvitation(invitation.id)}
                        className="rounded-lg border border-red-400/20 px-2 py-1 text-[10px] text-red-300"
                      >
                        Revoke
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </section>

          <section className="rounded-2xl border border-white/[0.07] bg-[#101727] p-5">
            <h2 className="font-semibold">Users</h2>
            <div className="mt-3 space-y-2">
              {loading && (
                <p className="text-xs text-slate-500">Loading...</p>
              )}
              {users.map((adminUser) => (
                <div
                  key={adminUser.id}
                  className="rounded-xl border border-white/[0.07] bg-white/[0.02] p-3 text-xs"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="min-w-0">
                      <p className="truncate text-slate-200">
                        {adminUser.email}
                      </p>
                      <p className="mt-1 text-[10px] text-slate-500">
                        {adminUser.role} ·{" "}
                        {adminUser.is_active ? "active" : "disabled"} ·{" "}
                        {adminUser.email_verified ? "verified" : "unverified"}
                      </p>
                    </div>
                    <div className="flex gap-2">
                      <button
                        type="button"
                        disabled={adminUser.email === user?.email}
                        title={
                          adminUser.email === user?.email
                            ? "You cannot disable your own account."
                            : undefined
                        }
                        onClick={() =>
                          void updateUser(adminUser, {
                            is_active: !adminUser.is_active,
                          })
                        }
                        className="rounded-lg border border-white/10 px-2 py-1 text-[10px] text-slate-300 disabled:cursor-not-allowed disabled:opacity-40"
                      >
                        {adminUser.is_active ? "Disable" : "Enable"}
                      </button>
                      <button
                        type="button"
                        disabled={adminUser.email === user?.email}
                        title={
                          adminUser.email === user?.email
                            ? "You cannot remove your own administrator access."
                            : undefined
                        }
                        onClick={() =>
                          void updateUser(adminUser, {
                            role:
                              adminUser.role === "admin" ? "user" : "admin",
                          })
                        }
                        className="rounded-lg border border-white/10 px-2 py-1 text-[10px] text-slate-300 disabled:cursor-not-allowed disabled:opacity-40"
                      >
                        {adminUser.role === "admin" ? "Demote" : "Promote"}
                      </button>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </section>
        </div>
      </div>
    </AppShell>
  );
}
