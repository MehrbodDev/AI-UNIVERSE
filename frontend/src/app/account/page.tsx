"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { AppShell } from "@/components/AppShell";
import { useAuth } from "@/components/AuthProvider";
import { apiDownload, apiFetch } from "@/lib/api";
import type { SessionInfo } from "@/lib/types";

export default function AccountPage() {
  const router = useRouter();
  const { user, refresh, logout } = useAuth();
  const [displayName, setDisplayName] = useState("");
  const [sessions, setSessions] = useState<SessionInfo[]>([]);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [savingProfile, setSavingProfile] = useState(false);
  const [loadingSessions, setLoadingSessions] = useState(true);
  const [verificationToken, setVerificationToken] = useState<string | null>(
    null,
  );
  const [passwordForm, setPasswordForm] = useState({
    current_password: "",
    new_password: "",
  });
  const [changingPassword, setChangingPassword] = useState(false);
  const [deleteForm, setDeleteForm] = useState({
    password: "",
    confirm: false,
  });
  const [deleting, setDeleting] = useState(false);

  useEffect(() => {
    if (user) {
      setDisplayName(user.display_name ?? "");
    }
  }, [user]);

  async function loadSessions() {
    setLoadingSessions(true);

    try {
      const data = await apiFetch<SessionInfo[]>("/account/sessions");
      setSessions(data);
    } catch (loadError) {
      setError(
        loadError instanceof Error
          ? loadError.message
          : "Unable to load sessions.",
      );
    } finally {
      setLoadingSessions(false);
    }
  }

  useEffect(() => {
    void loadSessions();
  }, []);

  async function saveProfile(event: React.FormEvent) {
    event.preventDefault();
    setSavingProfile(true);
    setError("");
    setNotice("");

    try {
      await apiFetch("/account", {
        method: "PATCH",
        body: JSON.stringify({
          display_name: displayName.trim() || null,
        }),
      });
      await refresh();
      setNotice("Profile updated.");
    } catch (saveError) {
      setError(
        saveError instanceof Error
          ? saveError.message
          : "Unable to update profile.",
      );
    } finally {
      setSavingProfile(false);
    }
  }

  async function resendVerification() {
    setError("");
    setNotice("");

    try {
      const data = await apiFetch<{
        status: string;
        dev_token: string | null;
      }>("/auth/email/resend", {
        method: "POST",
        body: JSON.stringify({ email: user?.email ?? "" }),
      });

      if (data.dev_token) {
        setVerificationToken(data.dev_token);
      } else {
        setNotice("Verification email queued.");
      }
    } catch (resendError) {
      setError(
        resendError instanceof Error
          ? resendError.message
          : "Unable to resend verification.",
      );
    }
  }

  async function changePassword(event: React.FormEvent) {
    event.preventDefault();
    setChangingPassword(true);
    setError("");
    setNotice("");

    try {
      await apiFetch("/account/password", {
        method: "POST",
        body: JSON.stringify(passwordForm),
      });
      setPasswordForm({
        current_password: "",
        new_password: "",
      });
      setNotice("Password changed. Other sessions were revoked.");
      await loadSessions();
    } catch (passwordError) {
      setError(
        passwordError instanceof Error
          ? passwordError.message
          : "Unable to change password.",
      );
    } finally {
      setChangingPassword(false);
    }
  }

  async function revokeSession(sessionId: string) {
    try {
      await apiFetch(`/account/sessions/${sessionId}`, {
        method: "DELETE",
      });
      await loadSessions();
    } catch (revokeError) {
      setError(
        revokeError instanceof Error
          ? revokeError.message
          : "Unable to revoke session.",
      );
    }
  }

  async function revokeOthers() {
    try {
      await apiFetch("/account/sessions/revoke-others", {
        method: "POST",
      });
      await loadSessions();
      setNotice("Other sessions revoked.");
    } catch (revokeError) {
      setError(
        revokeError instanceof Error
          ? revokeError.message
          : "Unable to revoke sessions.",
      );
    }
  }

  async function exportData() {
    setError("");

    try {
      await apiDownload("/account/export", "ai-universe-export.json");
    } catch (exportError) {
      setError(
        exportError instanceof Error
          ? exportError.message
          : "Export failed.",
      );
    }
  }

  async function deleteAccount(event: React.FormEvent) {
    event.preventDefault();
    setDeleting(true);
    setError("");
    setNotice("");

    try {
      await apiFetch("/account", {
        method: "DELETE",
        body: JSON.stringify({
          password: deleteForm.password,
          confirm: deleteForm.confirm,
        }),
      });

      // The account is already deleted and the server cleared the cookies.
      // Logout may return 401 because the session no longer exists.
      await logout().catch(() => undefined);
      router.push("/register");
    } catch (deleteError) {
      setError(
        deleteError instanceof Error
          ? deleteError.message
          : "Unable to delete account.",
      );
    } finally {
      setDeleting(false);
    }
  }

  return (
    <AppShell
      title="Account"
      subtitle="Profile, security, sessions, export, and deletion"
    >
      <div className="grid gap-5 xl:grid-cols-2">
        <div className="space-y-5">
          <section className="rounded-2xl border border-white/[0.07] bg-[#101727] p-5">
            <h2 className="font-semibold">Profile</h2>
            <p className="mt-1 text-xs text-slate-500">
              {user?.email} · {user?.role} ·{" "}
              {user?.email_verified ? "email verified" : "email unverified"}
            </p>

            <form onSubmit={saveProfile} className="mt-4 space-y-3">
              <input
                value={displayName}
                onChange={(event) => setDisplayName(event.target.value)}
                maxLength={120}
                placeholder="Display name"
                className="w-full rounded-xl border border-white/10 bg-[#0b1020] px-3 py-2 text-sm outline-none focus:border-blue-400"
              />
              <button
                type="submit"
                disabled={savingProfile}
                className="rounded-xl bg-blue-600 px-4 py-2 text-xs font-semibold text-white transition hover:bg-blue-500 disabled:opacity-40"
              >
                {savingProfile ? "Saving..." : "Save profile"}
              </button>
            </form>

            {!user?.email_verified && (
              <div className="mt-4 rounded-xl border border-amber-400/20 bg-amber-400/[0.06] p-3 text-xs text-amber-200">
                <p>Email verification is not complete.</p>
                <button
                  type="button"
                  onClick={() => void resendVerification()}
                  className="mt-2 rounded-lg border border-white/10 px-2 py-1 text-[10px] text-slate-200"
                >
                  Resend verification token
                </button>
                {verificationToken && (
                  <code className="mt-2 block break-all rounded-lg bg-black/20 p-2 text-[10px]">
                    {verificationToken}
                  </code>
                )}
              </div>
            )}
          </section>

          <section className="rounded-2xl border border-white/[0.07] bg-[#101727] p-5">
            <h2 className="font-semibold">Change password</h2>
            <form onSubmit={changePassword} className="mt-4 space-y-3">
              <input
                type="password"
                autoComplete="current-password"
                required
                value={passwordForm.current_password}
                onChange={(event) =>
                  setPasswordForm({
                    ...passwordForm,
                    current_password: event.target.value,
                  })
                }
                placeholder="Current password"
                className="w-full rounded-xl border border-white/10 bg-[#0b1020] px-3 py-2 text-sm outline-none focus:border-blue-400"
              />
              <input
                type="password"
                autoComplete="new-password"
                required
                minLength={12}
                value={passwordForm.new_password}
                onChange={(event) =>
                  setPasswordForm({
                    ...passwordForm,
                    new_password: event.target.value,
                  })
                }
                placeholder="New password (12+ characters)"
                className="w-full rounded-xl border border-white/10 bg-[#0b1020] px-3 py-2 text-sm outline-none focus:border-blue-400"
              />
              <button
                type="submit"
                disabled={changingPassword}
                className="rounded-xl bg-blue-600 px-4 py-2 text-xs font-semibold text-white transition hover:bg-blue-500 disabled:opacity-40"
              >
                {changingPassword ? "Changing..." : "Change password"}
              </button>
            </form>
          </section>

          <section className="rounded-2xl border border-white/[0.07] bg-[#101727] p-5">
            <h2 className="font-semibold">Data controls</h2>
            <p className="mt-1 text-xs leading-6 text-slate-500">
              Export your account data as JSON, or permanently delete the
              account and its conversations.
            </p>
            <div className="mt-3 flex flex-wrap gap-2">
              <button
                type="button"
                onClick={() => void exportData()}
                className="rounded-lg border border-white/10 px-3 py-2 text-xs text-slate-200 transition hover:bg-white/5"
              >
                Export my data
              </button>
            </div>

            <form
              onSubmit={deleteAccount}
              className="mt-5 space-y-3 rounded-xl border border-red-400/20 bg-red-500/[0.04] p-3"
            >
              <p className="text-xs font-semibold text-red-300">
                Delete account
              </p>
              <p className="text-[10px] leading-5 text-slate-500">
                This removes your account, conversations, documents, agents,
                and usage records. It cannot be undone.
              </p>
              <input
                type="password"
                required
                value={deleteForm.password}
                onChange={(event) =>
                  setDeleteForm({
                    ...deleteForm,
                    password: event.target.value,
                  })
                }
                placeholder="Confirm with your password"
                className="w-full rounded-lg border border-white/10 bg-[#0b1020] px-3 py-2 text-xs outline-none focus:border-red-400"
              />
              <label className="flex items-start gap-2 text-[10px] text-slate-400">
                <input
                  type="checkbox"
                  checked={deleteForm.confirm}
                  onChange={(event) =>
                    setDeleteForm({
                      ...deleteForm,
                      confirm: event.target.checked,
                    })
                  }
                  className="mt-0.5"
                />
                I understand that deletion is permanent.
              </label>
              <button
                type="submit"
                disabled={deleting || !deleteForm.confirm}
                className="rounded-lg bg-red-600 px-3 py-2 text-xs font-semibold text-white disabled:opacity-40"
              >
                {deleting ? "Deleting..." : "Permanently delete account"}
              </button>
            </form>
          </section>
        </div>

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

          <section className="rounded-2xl border border-white/[0.07] bg-[#101727] p-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="font-semibold">Active sessions</h2>
                <p className="mt-1 text-xs text-slate-500">
                  Revoke sessions that you do not recognize.
                </p>
              </div>
              <button
                type="button"
                onClick={() => void revokeOthers()}
                className="rounded-lg border border-white/10 px-3 py-2 text-xs text-slate-200 transition hover:bg-white/5"
              >
                Revoke others
              </button>
            </div>

            <div className="mt-4 space-y-2">
              {loadingSessions && (
                <p className="text-sm text-slate-500">Loading sessions...</p>
              )}

              {sessions.map((session) => (
                <div
                  key={session.id}
                  className="rounded-xl border border-white/[0.07] bg-white/[0.02] p-3"
                >
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div className="min-w-0 text-xs">
                      <p className="text-slate-200">
                        {session.current ? "Current session" : "Session"}
                      </p>
                      <p className="mt-1 text-[10px] text-slate-500">
                        Created {new Date(session.created_at).toLocaleString()}
                      </p>
                      <p className="text-[10px] text-slate-500">
                        Last seen{" "}
                        {new Date(session.last_seen_at).toLocaleString()}
                      </p>
                      <p className="text-[10px] text-slate-500">
                        Expires {new Date(session.expires_at).toLocaleString()}
                      </p>
                      {session.ip_address && (
                        <p className="text-[10px] text-slate-500">
                          IP {session.ip_address}
                        </p>
                      )}
                    </div>

                    {!session.current && (
                      <button
                        type="button"
                        onClick={() => void revokeSession(session.id)}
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
        </div>
      </div>
    </AppShell>
  );
}
