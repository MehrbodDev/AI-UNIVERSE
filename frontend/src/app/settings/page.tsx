"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { AppShell } from "@/components/AppShell";
import { apiFetch } from "@/lib/api";
import type { Preferences, SystemInfo, UsageSummary } from "@/lib/types";

export default function SettingsPage() {
  const [system, setSystem] = useState<SystemInfo | null>(null);
  const [usage, setUsage] = useState<UsageSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [preferencesLoaded, setPreferencesLoaded] = useState(false);
  const [reloadKey, setReloadKey] = useState(0);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [form, setForm] = useState<Preferences>({
    theme: "dark",
    language: "en",
    store_history: true,
    retention_days: 365,
    reduce_motion: false,
  });

  useEffect(() => {
    async function load() {
      setLoading(true);
      setPreferencesLoaded(false);
      setError("");

      try {
        const [preferenceData, systemData, usageData] = await Promise.all([
          apiFetch<Preferences>("/account/preferences"),
          apiFetch<SystemInfo>("/system/info"),
          apiFetch<UsageSummary>("/usage"),
        ]);
        setSystem(systemData);
        setUsage(usageData);
        setForm(preferenceData);
        setPreferencesLoaded(true);
      } catch (loadError) {
        setError(
          loadError instanceof Error
            ? loadError.message
            : "Unable to load settings.",
        );
      } finally {
        setLoading(false);
      }
    }

    void load();
  }, [reloadKey]);

  useEffect(() => {
    const prefersDark = window.matchMedia(
      "(prefers-color-scheme: dark)",
    ).matches;
    document.documentElement.style.colorScheme =
      form.theme === "system"
        ? prefersDark
          ? "dark"
          : "light"
        : form.theme === "light"
          ? "light"
          : "dark";
    document.documentElement.style.scrollBehavior = form.reduce_motion
      ? "auto"
      : "smooth";
  }, [form.theme, form.reduce_motion]);

  async function savePreferences(event: React.FormEvent) {
    event.preventDefault();
    setSaving(true);
    setError("");
    setNotice("");

    try {
      const updated = await apiFetch<Preferences>("/account/preferences", {
        method: "PATCH",
        body: JSON.stringify(form),
      });
      setForm(updated);
      setNotice("Preferences saved.");
    } catch (saveError) {
      setError(
        saveError instanceof Error
          ? saveError.message
          : "Unable to save preferences.",
      );
    } finally {
      setSaving(false);
    }
  }

  return (
    <AppShell
      title="Settings"
      subtitle="Application, privacy, and workspace preferences"
    >
      <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_20rem]">
        <form
          onSubmit={savePreferences}
          className="space-y-5 rounded-2xl border border-white/[0.07] bg-[#101727] p-5"
        >
          <div>
            <h2 className="font-semibold">Preferences</h2>
            <p className="mt-1 text-xs text-slate-500">
              Preferences are stored on the backend and survive restarts.
            </p>
          </div>

          {loading ? (
            <p className="text-sm text-slate-500">Loading settings...</p>
          ) : !preferencesLoaded ? (
            <div
              role="alert"
              className="rounded-xl border border-red-500/20 bg-red-500/[0.07] p-3 text-sm text-red-300"
            >
              <p>{error || "Unable to load preferences."}</p>
              <button
                type="button"
                onClick={() => setReloadKey((current) => current + 1)}
                className="mt-2 rounded-lg border border-white/15 px-3 py-1.5 text-xs text-white"
              >
                Retry
              </button>
            </div>
          ) : (
            <>
              <label className="block">
                <span className="mb-1.5 block text-xs text-slate-400">
                  Interface theme
                </span>
                <select
                  value={form.theme}
                  onChange={(event) =>
                    setForm({ ...form, theme: event.target.value })
                  }
                  className="w-full rounded-xl border border-white/10 bg-[#0b1020] px-3 py-2 text-sm text-slate-200"
                >
                  <option value="dark">Dark (fully styled)</option>
                  <option value="system">System color scheme</option>
                  <option value="light">Light color scheme</option>
                </select>
                <span className="mt-1 block text-[10px] text-slate-500">
                  The current design system is dark-first. Light mode changes
                  the browser color scheme; all data and workflows are
                  unchanged.
                </span>
              </label>

              <label className="block">
                <span className="mb-1.5 block text-xs text-slate-400">
                  Language preference
                </span>
                <select
                  value={form.language}
                  onChange={(event) =>
                    setForm({ ...form, language: event.target.value })
                  }
                  className="w-full rounded-xl border border-white/10 bg-[#0b1020] px-3 py-2 text-sm text-slate-200"
                >
                  <option value="en">English</option>
                  <option value="fa">فارسی</option>
                </select>
                <span className="mt-1 block text-[10px] text-slate-500">
                  The interface language is not translated yet; this preference
                  is stored for future localization.
                </span>
              </label>

              <label className="flex items-start gap-3 rounded-xl border border-white/[0.07] bg-white/[0.02] p-3 text-xs text-slate-400">
                <input
                  type="checkbox"
                  checked={form.store_history}
                  onChange={(event) =>
                    setForm({
                      ...form,
                      store_history: event.target.checked,
                    })
                  }
                  className="mt-0.5"
                />
                <span>
                  <span className="block font-medium text-slate-200">
                    Store conversation content
                  </span>
                  When disabled, prompts and replies are not saved. Provider
                  usage records are still stored for quota accounting.
                </span>
              </label>

              <label className="block">
                <span className="mb-1.5 block text-xs text-slate-400">
                  Conversation retention (days)
                </span>
                <input
                  type="number"
                  min={1}
                  max={3650}
                  value={form.retention_days}
                  onChange={(event) =>
                    setForm({
                      ...form,
                      retention_days: Number(event.target.value),
                    })
                  }
                  className="w-full rounded-xl border border-white/10 bg-[#0b1020] px-3 py-2 text-sm outline-none focus:border-blue-400"
                />
                <span className="mt-1 block text-[10px] text-slate-500">
                  Older conversations are removed when you open your
                  conversation list.
                </span>
              </label>

              <label className="flex items-start gap-3 text-xs text-slate-400">
                <input
                  type="checkbox"
                  checked={form.reduce_motion}
                  onChange={(event) =>
                    setForm({
                      ...form,
                      reduce_motion: event.target.checked,
                    })
                  }
                  className="mt-0.5"
                />
                Reduce interface motion
              </label>

              <button
                type="submit"
                disabled={saving || !preferencesLoaded}
                className="rounded-xl bg-blue-600 px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-blue-500 disabled:opacity-40"
              >
                {saving ? "Saving..." : "Save preferences"}
              </button>

              {notice && (
                <p className="text-xs text-emerald-300">{notice}</p>
              )}
              {error && (
                <p role="alert" className="text-xs text-red-300">
                  {error}
                </p>
              )}
            </>
          )}
        </form>

        <aside className="space-y-5">
          <section className="rounded-2xl border border-white/[0.07] bg-[#101727] p-5">
            <h2 className="font-semibold">Usage this month</h2>
            {usage ? (
              <div className="mt-3 space-y-2 text-xs text-slate-400">
                <p>
                  Requests today:{" "}
                  <span className="text-slate-200">
                    {usage.requests_today} / {usage.daily_limit}
                  </span>
                </p>
                <p>
                  Requests this month:{" "}
                  <span className="text-slate-200">
                    {usage.requests_this_month}
                  </span>
                </p>
                <p>
                  Tokens:{" "}
                  <span className="text-slate-200">
                    {usage.input_tokens_this_month} in /{" "}
                    {usage.output_tokens_this_month} out
                  </span>
                </p>
                <p>
                  Spend:{" "}
                  <span className="text-slate-200">
                    {usage.cost_available && usage.spend_usd !== null
                      ? `$${usage.spend_usd.toFixed(6)}`
                      : usage.unknown_cost_present
                        ? "Unavailable — some external costs are unknown"
                        : "Unavailable (provider does not report cost)"}
                  </span>
                </p>
              </div>
            ) : (
              <p className="mt-2 text-xs text-slate-500">
                Usage data unavailable.
              </p>
            )}
          </section>

          <section className="rounded-2xl border border-white/[0.07] bg-[#101727] p-5">
            <h2 className="font-semibold">Platform limits</h2>
            {system && (
              <div className="mt-3 space-y-2 text-xs text-slate-400">
                <p>Daily requests: {system.limits.daily_requests}</p>
                <p>Requests per minute: {system.limits.requests_per_minute}</p>
                <p>
                  Maximum request size:{" "}
                  {(system.limits.max_request_bytes / 1_000_000).toFixed(1)} MB
                </p>
                <p>
                  Monthly spend limit:{" "}
                  {system.limits.monthly_spend_limit_usd !== null
                    ? `$${system.limits.monthly_spend_limit_usd}`
                    : "Not configured"}
                </p>
              </div>
            )}
          </section>

          <section className="rounded-2xl border border-white/[0.07] bg-[#101727] p-5 text-xs text-slate-400">
            <h2 className="font-semibold text-slate-200">Account & privacy</h2>
            <p className="mt-2 leading-6">
              Manage sessions, export your data, or delete your account.
            </p>
            <Link
              href="/account"
              className="mt-3 inline-block rounded-lg border border-white/10 px-3 py-2 text-xs text-slate-200 transition hover:bg-white/5"
            >
              Open account settings
            </Link>
          </section>
        </aside>
      </div>
    </AppShell>
  );
}
