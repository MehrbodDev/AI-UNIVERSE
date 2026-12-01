"use client";

import Link from "next/link";
import { useState } from "react";

import { useAuth } from "@/components/AuthProvider";
import { Icon } from "@/components/Icon";

export default function RegisterPage() {
  const { register } = useAuth();
  const [form, setForm] = useState({
    email: "",
    password: "",
    display_name: "",
    date_of_birth: "",
    accept_terms: false,
    age_attestation: false,
  });
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [registered, setRegistered] = useState(false);
  const [registeredEmail, setRegisteredEmail] = useState("");
  const [verificationToken, setVerificationToken] = useState<string | null>(
    null,
  );

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    setSubmitting(true);
    setError("");

    try {
      const data = await register({
        email: form.email,
        password: form.password,
        display_name: form.display_name || null,
        date_of_birth: form.date_of_birth,
        accept_terms: form.accept_terms,
        age_attestation: form.age_attestation,
      });

      setRegisteredEmail(data.user.email);
      setVerificationToken(data.verification_token);
      setRegistered(true);
    } catch (registerError) {
      setError(
        registerError instanceof Error
          ? registerError.message
          : "Unable to create the account.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="flex min-h-screen items-center justify-center bg-[#080b14] px-4 py-10 text-white">
      <div className="w-full max-w-lg">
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
          <h1 className="text-xl font-semibold">Create account</h1>
          <p className="mt-2 text-sm text-slate-400">
            Registration is server-enforced for adults aged 18 and older.
          </p>

          {registered ? (
            <div className="mt-5 space-y-4">
              <div className="rounded-xl border border-emerald-400/20 bg-emerald-400/10 p-4 text-sm text-emerald-200">
                Account created for {registeredEmail}. Email verification is
                required before normal access.
              </div>

              {verificationToken ? (
                <>
                  <p className="text-xs leading-6 text-slate-400">
                    Email delivery is not configured in this environment, so a
                    development verification token is shown below.
                  </p>
                  <code className="block break-all rounded-xl border border-white/10 bg-[#0b1020] p-3 text-xs text-amber-200">
                    {verificationToken}
                  </code>
                </>
              ) : (
                <p className="text-xs leading-6 text-slate-400">
                  Check your email for the verification link or token.
                </p>
              )}

              <div className="flex flex-wrap gap-2">
                <Link
                  href={
                    verificationToken
                      ? `/verify-email#token=${encodeURIComponent(verificationToken)}`
                      : "/verify-email"
                  }
                  className="flex-1 rounded-xl bg-blue-600 px-4 py-2.5 text-center text-sm font-semibold"
                >
                  Verify email
                </Link>
                <Link
                  href="/login"
                  className="flex-1 rounded-xl border border-white/15 px-4 py-2.5 text-center text-sm font-semibold text-slate-200"
                >
                  Sign in
                </Link>
              </div>
            </div>
          ) : (
            <>
              {error && (
                <div
                  role="alert"
                  className="mt-4 rounded-xl border border-red-500/20 bg-red-500/[0.07] p-3 text-sm text-red-300"
                >
                  {error}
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
                    value={form.email}
                    onChange={(event) =>
                      setForm({ ...form, email: event.target.value })
                    }
                    className="w-full rounded-xl border border-white/10 bg-[#0b1020] px-3 py-2.5 text-sm outline-none focus:border-blue-400"
                  />
                </label>

                <label className="block">
                  <span className="mb-1.5 block text-xs text-slate-400">
                    Display name (optional)
                  </span>
                  <input
                    type="text"
                    autoComplete="nickname"
                    value={form.display_name}
                    onChange={(event) =>
                      setForm({ ...form, display_name: event.target.value })
                    }
                    maxLength={120}
                    className="w-full rounded-xl border border-white/10 bg-[#0b1020] px-3 py-2.5 text-sm outline-none focus:border-blue-400"
                  />
                </label>

                <label className="block">
                  <span className="mb-1.5 block text-xs text-slate-400">
                    Date of birth
                  </span>
                  <input
                    type="date"
                    required
                    value={form.date_of_birth}
                    onChange={(event) =>
                      setForm({ ...form, date_of_birth: event.target.value })
                    }
                    className="w-full rounded-xl border border-white/10 bg-[#0b1020] px-3 py-2.5 text-sm outline-none focus:border-blue-400"
                  />
                </label>

                <label className="block">
                  <span className="mb-1.5 block text-xs text-slate-400">
                    Password
                  </span>
                  <input
                    type="password"
                    autoComplete="new-password"
                    required
                    minLength={12}
                    value={form.password}
                    onChange={(event) =>
                      setForm({ ...form, password: event.target.value })
                    }
                    className="w-full rounded-xl border border-white/10 bg-[#0b1020] px-3 py-2.5 text-sm outline-none focus:border-blue-400"
                  />
                  <span className="mt-1 block text-[10px] text-slate-500">
                    At least 12 characters with uppercase, lowercase, and a
                    number.
                  </span>
                </label>

                <label className="flex items-start gap-3 text-xs text-slate-400">
                  <input
                    type="checkbox"
                    checked={form.age_attestation}
                    onChange={(event) =>
                      setForm({
                        ...form,
                        age_attestation: event.target.checked,
                      })
                    }
                    className="mt-0.5"
                  />
                  I confirm that I am 18 years of age or older.
                </label>

                <label className="flex items-start gap-3 text-xs text-slate-400">
                  <input
                    type="checkbox"
                    checked={form.accept_terms}
                    onChange={(event) =>
                      setForm({
                        ...form,
                        accept_terms: event.target.checked,
                      })
                    }
                    className="mt-0.5"
                  />
                  I accept the draft terms of service and privacy notice.
                </label>

                <button
                  type="submit"
                  disabled={submitting}
                  className="w-full rounded-xl bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-blue-500 disabled:opacity-50"
                >
                  {submitting ? "Creating account..." : "Create account"}
                </button>
              </form>
            </>
          )}

          <p className="mt-5 text-center text-xs text-slate-500">
            Already registered?{" "}
            <Link href="/login" className="text-blue-300 hover:underline">
              Sign in
            </Link>
          </p>
        </div>
      </div>
    </main>
  );
}
