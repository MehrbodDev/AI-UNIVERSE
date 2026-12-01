"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { Icon } from "@/components/Icon";
import { apiFetch } from "@/lib/api";

export default function VerifyEmailPage() {
  const [token, setToken] = useState("");
  const [email, setEmail] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [verifying, setVerifying] = useState(false);
  const [resending, setResending] = useState(false);
  const [devToken, setDevToken] = useState<string | null>(null);

  useEffect(() => {
    const hash = window.location.hash;

    if (hash.startsWith("#token=")) {
      setToken(decodeURIComponent(hash.slice("#token=".length)));
    }
  }, []);

  async function verify(event: React.FormEvent) {
    event.preventDefault();
    setVerifying(true);
    setError("");
    setMessage("");
    setDevToken(null);

    try {
      const data = await apiFetch<{ status: string; email: string }>(
        "/auth/email/verify",
        {
          method: "POST",
          body: JSON.stringify({ token }),
        },
      );
      setMessage(`Email verified for ${data.email}. You can now sign in.`);
      setToken("");
    } catch (verifyError) {
      setError(
        verifyError instanceof Error
          ? verifyError.message
          : "Verification failed.",
      );
    } finally {
      setVerifying(false);
    }
  }

  async function resend(event: React.FormEvent) {
    event.preventDefault();
    setResending(true);
    setError("");
    setMessage("");
    setDevToken(null);

    try {
      const data = await apiFetch<{
        status: string;
        dev_token: string | null;
      }>("/auth/email/resend", {
        method: "POST",
        body: JSON.stringify({ email }),
      });
      setMessage(
        data.dev_token
          ? "A new development verification token was issued."
          : "If the address exists and is unverified, a new token has been queued.",
      );
      setDevToken(data.dev_token);
    } catch (resendError) {
      setError(
        resendError instanceof Error
          ? resendError.message
          : "Unable to resend verification.",
      );
    } finally {
      setResending(false);
    }
  }

  return (
    <main className="flex min-h-screen items-center justify-center bg-[#080b14] px-4 py-10 text-white">
      <div className="w-full max-w-md rounded-2xl border border-white/[0.08] bg-[#101727] p-6 sm:p-8">
        <Link
          href="/login"
          className="flex items-center gap-2 text-xs text-slate-400 hover:text-white"
        >
          <Icon name="arrow" size={14} />
          Back to sign in
        </Link>

        <h1 className="mt-5 text-xl font-semibold">Verify email</h1>
        <p className="mt-2 text-sm text-slate-400">
          Paste the verification token issued by the backend.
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
            {message.startsWith("Email verified") && (
              <Link
                href="/login"
                className="mt-2 block text-xs font-semibold text-emerald-200 underline"
              >
                Continue to sign in
              </Link>
            )}
          </div>
        )}

        <form onSubmit={verify} className="mt-5 space-y-3">
          <input
            required
            value={token}
            onChange={(event) => setToken(event.target.value)}
            placeholder="Verification token"
            className="w-full rounded-xl border border-white/10 bg-[#0b1020] px-3 py-2.5 text-sm outline-none focus:border-blue-400"
          />
          <button
            type="submit"
            disabled={verifying}
            className="w-full rounded-xl bg-blue-600 px-4 py-2.5 text-sm font-semibold disabled:opacity-40"
          >
            {verifying ? "Verifying..." : "Verify email"}
          </button>
        </form>

        <form
          onSubmit={resend}
          className="mt-6 space-y-3 border-t border-white/10 pt-5"
        >
          <p className="text-xs font-medium text-slate-300">
            Need a new verification token?
          </p>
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
            disabled={resending}
            className="w-full rounded-xl border border-white/15 px-4 py-2.5 text-sm font-semibold text-slate-200 disabled:opacity-40"
          >
            {resending ? "Requesting..." : "Resend verification token"}
          </button>
          {devToken && (
            <code className="block break-all rounded-xl border border-white/10 bg-[#0b1020] p-3 text-xs text-amber-200">
              {devToken}
            </code>
          )}
        </form>
      </div>
    </main>
  );
}
