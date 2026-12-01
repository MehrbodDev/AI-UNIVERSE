"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { Icon } from "@/components/Icon";
import { apiFetch } from "@/lib/api";
import type { UserPublic } from "@/lib/types";

export default function InvitePage() {
  const [form, setForm] = useState({
    token: "",
    display_name: "",
    date_of_birth: "",
    password: "",
    accept_terms: false,
    age_attestation: false,
  });
  const [accepted, setAccepted] = useState<UserPublic | null>(null);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    const hash = window.location.hash;

    if (hash.startsWith("#token=")) {
      setForm((current) => ({
        ...current,
        token: decodeURIComponent(hash.slice("#token=".length)),
      }));
    }
  }, []);

  async function accept(event: React.FormEvent) {
    event.preventDefault();
    setSubmitting(true);
    setError("");

    try {
      const user = await apiFetch<UserPublic>("/auth/accept-invite", {
        method: "POST",
        body: JSON.stringify({
          token: form.token.trim(),
          password: form.password,
          display_name: form.display_name || null,
          date_of_birth: form.date_of_birth,
          accept_terms: form.accept_terms,
          age_attestation: form.age_attestation,
        }),
      });
      setAccepted(user);
    } catch (acceptError) {
      setError(
        acceptError instanceof Error
          ? acceptError.message
          : "Unable to accept the invitation.",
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
              CONTROLLED BETA
            </span>
          </span>
        </Link>

        <div className="rounded-2xl border border-white/[0.08] bg-[#101727] p-6 sm:p-8">
          <h1 className="text-xl font-semibold">Accept invitation</h1>
          <p className="mt-2 text-sm text-slate-400">
            Invitation tokens are single-use and expire after 72 hours. Adult
            eligibility is enforced by the server.
          </p>

          {accepted ? (
            <div className="mt-5 space-y-4">
              <div className="rounded-xl border border-emerald-400/20 bg-emerald-400/10 p-4 text-sm text-emerald-200">
                Account created for {accepted.email}. It is already verified.
              </div>
              <Link
                href="/login"
                className="block rounded-xl bg-blue-600 px-4 py-2.5 text-center text-sm font-semibold"
              >
                Sign in
              </Link>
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

              <form onSubmit={accept} className="mt-5 space-y-4">
                <input
                  required
                  value={form.token}
                  onChange={(event) =>
                    setForm({ ...form, token: event.target.value })
                  }
                  placeholder="Invitation token"
                  className="w-full rounded-xl border border-white/10 bg-[#0b1020] px-3 py-2.5 text-sm outline-none focus:border-blue-400"
                />
                <p className="text-[10px] text-slate-500">
                  The invited email is defined by the token.
                </p>
                <input
                  value={form.display_name}
                  onChange={(event) =>
                    setForm({ ...form, display_name: event.target.value })
                  }
                  maxLength={120}
                  placeholder="Display name (optional)"
                  className="w-full rounded-xl border border-white/10 bg-[#0b1020] px-3 py-2.5 text-sm outline-none focus:border-blue-400"
                />
                <input
                  type="date"
                  required
                  value={form.date_of_birth}
                  onChange={(event) =>
                    setForm({ ...form, date_of_birth: event.target.value })
                  }
                  className="w-full rounded-xl border border-white/10 bg-[#0b1020] px-3 py-2.5 text-sm outline-none focus:border-blue-400"
                />
                <input
                  type="password"
                  required
                  minLength={12}
                  autoComplete="new-password"
                  value={form.password}
                  onChange={(event) =>
                    setForm({ ...form, password: event.target.value })
                  }
                  placeholder="Password (12+ characters)"
                  className="w-full rounded-xl border border-white/10 bg-[#0b1020] px-3 py-2.5 text-sm outline-none focus:border-blue-400"
                />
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
                  I accept the draft terms and privacy notice.
                </label>
                <button
                  type="submit"
                  disabled={submitting}
                  className="w-full rounded-xl bg-blue-600 px-4 py-2.5 text-sm font-semibold disabled:opacity-40"
                >
                  {submitting ? "Accepting..." : "Create verified account"}
                </button>
              </form>
            </>
          )}
        </div>
      </div>
    </main>
  );
}
