"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { Icon } from "@/components/Icon";
import { apiFetch } from "@/lib/api";

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [devToken, setDevToken] = useState<string | null>(null);
  const [token, setToken] = useState("");
  const [password, setPassword] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [requesting, setRequesting] = useState(false);
  const [resetting, setResetting] = useState(false);

  useEffect(() => {
    const hash = window.location.hash;

    if (hash.startsWith("#token=")) {
      setToken(decodeURIComponent(hash.slice("#token=".length)));
    }
  }, []);

  async function requestReset(event: React.FormEvent) {
    event.preventDefault();
    setRequesting(true);
    setError("");
    setMessage("");

    try {
      const data = await apiFetch<{
        status: string;
        dev_token: string | null;
      }>("/auth/password/forgot", {
        method: "POST",
        body: JSON.stringify({ email }),
      });
      setDevToken(data.dev_token);
      setMessage(
        data.dev_token
          ? "Reset token generated for this development environment."
          : "If the account exists, a reset token has been queued.",
      );
    } catch (requestError) {
      setError(
        requestError instanceof Error
          ? requestError.message
          : "Unable to request a reset.",
      );
    } finally {
      setRequesting(false);
    }
  }

  async function resetPassword(event: React.FormEvent) {
    event.preventDefault();
    setResetting(true);
    setError("");
    setMessage("");

    try {
      await apiFetch("/auth/password/reset", {
        method: "POST",
        body: JSON.stringify({
          token,
          new_password: password,
        }),
      });
      setMessage("Password reset. You can now sign in.");
      setPassword("");
      setToken("");
    } catch (resetError) {
      setError(
        resetError instanceof Error
          ? resetError.message
          : "Unable to reset the password.",
      );
    } finally {
      setResetting(false);
    }
  }

  return (
    <main className="flex min-h-screen items-center justify-center bg-[#080b14] px-4 py-10 text-white">
      <div className="w-full max-w-md rounded-2xl border border-white/[0.08] bg-[#101727] p-6 sm:p-8">
        <Link href="/login" className="flex items-center gap-2 text-xs text-slate-400 hover:text-white">
          <Icon name="arrow" size={14} />
          Back to sign in
        </Link>
        <h1 className="mt-5 text-xl font-semibold">Reset password</h1>
        <p className="mt-2 text-sm text-slate-400">
          Email delivery may not be configured. In development the reset token
          is returned directly.
        </p>

        {error && (
          <div
            role="alert"
            className="mt-4 rounded-xl border border-red-500/20 bg-red-500/[0.07] p-3 text-sm text-red-300"
          >
            {error}
          </div>
        )}

        {message && (
          <div className="mt-4 rounded-xl border border-emerald-400/20 bg-emerald-400/10 p-3 text-sm text-emerald-300">
            {message}
          </div>
        )}

        <form onSubmit={requestReset} className="mt-5 space-y-3">
          <input
            type="email"
            required
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            placeholder="Account email"
            className="w-full rounded-xl border border-white/10 bg-[#0b1020] px-3 py-2.5 text-sm outline-none focus:border-blue-400"
          />
          <button
            type="submit"
            disabled={requesting}
            className="w-full rounded-xl bg-blue-600 px-4 py-2.5 text-sm font-semibold disabled:opacity-40"
          >
            {requesting ? "Requesting..." : "Request reset token"}
          </button>
        </form>

        {devToken && (
          <code className="mt-3 block break-all rounded-lg border border-white/10 bg-[#0b1020] p-2 text-[10px] text-amber-200">
            {devToken}
          </code>
        )}

        <form onSubmit={resetPassword} className="mt-5 space-y-3 border-t border-white/10 pt-5">
          <input
            required
            value={token}
            onChange={(event) => setToken(event.target.value)}
            placeholder="Reset token"
            className="w-full rounded-xl border border-white/10 bg-[#0b1020] px-3 py-2.5 text-sm outline-none focus:border-blue-400"
          />
          <input
            type="password"
            required
            minLength={12}
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            placeholder="New password (12+ characters)"
            className="w-full rounded-xl border border-white/10 bg-[#0b1020] px-3 py-2.5 text-sm outline-none focus:border-blue-400"
          />
          <button
            type="submit"
            disabled={resetting}
            className="w-full rounded-xl border border-white/15 px-4 py-2.5 text-sm font-semibold text-slate-200 disabled:opacity-40"
          >
            {resetting ? "Resetting..." : "Set new password"}
          </button>
        </form>
      </div>
    </main>
  );
}
