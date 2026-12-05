"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { useAuth } from "@/components/AuthProvider";
import { Icon } from "@/components/Icon";
import { apiFetch } from "@/lib/api";
import type { SystemInfo } from "@/lib/types";

export default function LoginPage() {
  const router = useRouter();
  const { user, loading, login } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [registrationEnabled, setRegistrationEnabled] = useState<
    boolean | null
  >(null);

  useEffect(() => {
    apiFetch<SystemInfo>("/system/info")
      .then((info) => setRegistrationEnabled(info.registration_enabled))
      .catch(() => setRegistrationEnabled(null));
  }, []);

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    setSubmitting(true);
    setError("");

    try {
      await login(email, password);
      router.push("/");
    } catch (loginError) {
      setError(
        loginError instanceof Error
          ? loginError.message
          : "Unable to sign in.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="flex min-h-screen items-center justify-center bg-[#080b14] px-4 py-10 text-white">
      <div className="w-full max-w-md">
        <Link href="/" className="mb-6 flex items-center justify-center gap-3">
          <span className="flex h-11 w-11 items-center justify-center rounded-xl bg-gradient-to-br from-blue-500 to-violet-600">
            <Icon name="spark" size={23} />
          </span>
          <span>
            <span className="block text-lg font-bold tracking-wide">
              AI UNIVERSE
            </span>
            <span className="block text-[10px] tracking-[0.25em] text-slate-500">
              MULTI-AI COMMAND CENTER
            </span>
          </span>
        </Link>

        <div className="rounded-2xl border border-white/[0.08] bg-[#101727] p-6 sm:p-8">
          <h1 className="text-xl font-semibold">Sign in</h1>
          <p className="mt-2 text-sm text-slate-400">
            Access your saved conversations, usage, and workspace.
          </p>

          {user && !loading && (
            <div className="mt-4 rounded-xl border border-emerald-400/20 bg-emerald-400/10 p-3 text-xs text-emerald-300">
              You are already signed in as {user.email}.{" "}
              <Link href="/" className="underline">
                Go to dashboard
              </Link>
            </div>
          )}

          {error && (
            <div
              role="alert"
              className="mt-4 rounded-xl border border-red-500/20 bg-red-500/[0.07] p-3 text-sm text-red-300"
            >
              {error}
              {error.toLowerCase().includes("verification") && (
                <Link
                  href="/verify-email"
                  className="mt-2 block text-xs font-semibold text-red-200 underline"
                >
                  Verify email or resend a token
                </Link>
              )}
            </div>
          )}

          <form onSubmit={handleSubmit} className="mt-5 space-y-4">
            <label className="block">
              <span className="mb-1.5 block text-xs text-slate-400">
                Email
              </span>
              <input
                type="email"
                autoComplete="email"
                required
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                className="w-full rounded-xl border border-white/10 bg-[#0b1020] px-3 py-2.5 text-sm outline-none focus:border-blue-400"
              />
            </label>

            <label className="block">
              <span className="mb-1.5 block text-xs text-slate-400">
                Password
              </span>
              <input
                type="password"
                autoComplete="current-password"
                required
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                className="w-full rounded-xl border border-white/10 bg-[#0b1020] px-3 py-2.5 text-sm outline-none focus:border-blue-400"
              />
            </label>

            <button
              type="submit"
              disabled={submitting}
              className="w-full rounded-xl bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-blue-500 disabled:opacity-50"
            >
              {submitting ? "Signing in..." : "Sign in"}
            </button>
          </form>

          <div className="mt-5 flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500">
            <Link href="/forgot-password" className="hover:text-slate-300">
              Forgot password?
            </Link>
            {registrationEnabled === true ? (
              <span>
                No account?{" "}
                <Link
                  href="/register"
                  className="text-blue-300 hover:underline"
                >
                  Create one
                </Link>
              </span>
            ) : (
              <span>Invitation-only onboarding</span>
            )}
          </div>
        </div>

        <p className="mt-4 text-center text-[10px] text-slate-600">
          Adults aged 18 and older only. Provider availability is reported
          honestly.
        </p>
      </div>
    </main>
  );
}
