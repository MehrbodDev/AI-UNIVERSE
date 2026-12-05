"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { AppShell } from "@/components/AppShell";
import { useAuth } from "@/components/AuthProvider";
import { Icon } from "@/components/Icon";
import { apiFetch } from "@/lib/api";
import type {
  ConversationListResponse,
  ProviderListResponse,
  SystemInfo,
  UsageSummary,
} from "@/lib/types";

const modules = [
  {
    name: "AI Chat",
    description: "Persistent multi-provider conversations",
    href: "/chat",
    icon: "message",
    tone: "text-blue-300",
  },
  {
    name: "AI Arena",
    description: "Compare provider responses side by side",
    href: "/arena",
    icon: "arena",
    tone: "text-purple-300",
  },
  {
    name: "Research Lab",
    description: "Structured, source-aware research sessions",
    href: "/research",
    icon: "search",
    tone: "text-cyan-300",
  },
  {
    name: "AI Classroom",
    description: "Tutoring, explanations, and study notes",
    href: "/classroom",
    icon: "book",
    tone: "text-orange-300",
  },
  {
    name: "Code Studio",
    description: "Code explanations and review (no execution)",
    href: "/code-studio",
    icon: "code",
    tone: "text-green-300",
  },
  {
    name: "Knowledge Base",
    description: "Upload text documents and ask grounded questions",
    href: "/knowledge",
    icon: "database",
    tone: "text-pink-300",
  },
  {
    name: "Creative Studio",
    description: "Text-based drafting and ideation",
    href: "/creative",
    icon: "spark",
    tone: "text-yellow-300",
  },
  {
    name: "AI Agents",
    description: "Controlled, tool-free agent tasks",
    href: "/agents",
    icon: "bot",
    tone: "text-indigo-300",
  },
];

function moduleHref(module: string, conversationId?: string): string {
  const routes: Record<string, string> = {
    chat: "/chat",
    arena: "/arena",
    research: "/research",
    classroom: "/classroom",
    code: "/code-studio",
    creative: "/creative",
    agents: "/agents",
    knowledge: "/knowledge",
  };

  const route = routes[module] ?? "/chat";

  return conversationId
    ? `${route}?conversation=${encodeURIComponent(conversationId)}`
    : route;
}

export default function DashboardPage() {
  const { user } = useAuth();
  const [system, setSystem] = useState<SystemInfo | null>(null);
  const [providers, setProviders] = useState<ProviderListResponse | null>(null);
  const [conversations, setConversations] =
    useState<ConversationListResponse | null>(null);
  const [usage, setUsage] = useState<UsageSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [ready, setReady] = useState<boolean | null>(null);

  useEffect(() => {
    let active = true;

    apiFetch<{ status: string }>("/system/ready")
      .then(() => {
        if (active) setReady(true);
      })
      .catch(() => {
        if (active) setReady(false);
      });

    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    const controller = new AbortController();

    async function load() {
      setLoading(true);
      setError("");

      try {
        const [systemData, providerData] = await Promise.all([
          apiFetch<SystemInfo>("/system/info"),
          apiFetch<ProviderListResponse>("/providers"),
        ]);

        if (controller.signal.aborted) {
          return;
        }

        setSystem(systemData);
        setProviders(providerData);

        if (user) {
          const [conversationData, usageData] = await Promise.all([
            apiFetch<ConversationListResponse>("/conversations?limit=5"),
            apiFetch<UsageSummary>("/usage"),
          ]);

          if (!controller.signal.aborted) {
            setConversations(conversationData);
            setUsage(usageData);
          }
        }
      } catch (loadError) {
        if (!controller.signal.aborted) {
          setError(
            loadError instanceof Error
              ? loadError.message
              : "Unable to load dashboard data.",
          );
        }
      } finally {
        if (!controller.signal.aborted) {
          setLoading(false);
        }
      }
    }

    void load();

    return () => controller.abort();
  }, [user]);

  return (
    <AppShell
      title="Dashboard"
      subtitle="Live workspace, provider, and usage status"
      requireAuth={false}
    >
      <div className="space-y-6">
        <section className="relative overflow-hidden rounded-3xl border border-blue-400/10 bg-gradient-to-br from-[#14254a] via-[#111a35] to-[#17112f] p-6 sm:p-9">
          <div className="pointer-events-none absolute -right-16 -top-24 h-72 w-72 rounded-full bg-blue-500/15 blur-3xl" />
          <div className="relative max-w-3xl">
            <span className="inline-flex items-center gap-2 rounded-full border border-blue-300/20 bg-blue-300/10 px-3 py-1.5 text-[10px] font-semibold tracking-[0.15em] text-blue-200">
              <Icon name="spark" size={13} />
              MULTI-AI COMMAND CENTER
            </span>
            <h1 className="mt-5 text-3xl font-bold leading-tight sm:text-4xl">
              Welcome to{" "}
              <span className="bg-gradient-to-r from-blue-300 to-violet-300 bg-clip-text text-transparent">
                AI UNIVERSE
              </span>
            </h1>
            <p className="mt-3 max-w-2xl text-sm leading-7 text-slate-300">
              One workspace for supported AI providers, persistent
              conversations, independent response comparison, and
              source-grounded knowledge work.
            </p>

            <div className="mt-6 flex flex-wrap gap-3">
              <Link
                href={user ? "/chat" : "/login"}
                className="inline-flex items-center gap-2 rounded-xl bg-blue-500 px-5 py-2.5 text-sm font-semibold text-white shadow-lg shadow-blue-500/20 transition hover:bg-blue-400"
              >
                {user ? "Open AI Chat" : "Sign in to start"}
                <Icon name="arrow" size={16} />
              </Link>
              <Link
                href="/arena"
                className="inline-flex items-center gap-2 rounded-xl border border-white/15 px-5 py-2.5 text-sm font-semibold text-slate-200 transition hover:bg-white/[0.06]"
              >
                Compare providers
              </Link>
            </div>
          </div>
        </section>

        {error && (
          <div
            role="alert"
            className="rounded-xl border border-red-500/20 bg-red-500/[0.07] p-4 text-sm text-red-300"
          >
            {error}
          </div>
        )}

        <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <div className="rounded-2xl border border-white/[0.07] bg-[#101727] p-5">
            <div className="flex items-center justify-between text-sm text-slate-400">
              Backend
              <Icon name="cpu" size={19} />
            </div>
            <p
              className={`mt-4 text-2xl font-bold ${
                system && ready
                  ? "text-emerald-400"
                  : ready === false
                    ? "text-amber-300"
                    : "text-slate-300"
              }`}
            >
              {loading || ready === null
                ? "Checking..."
                : system && ready
                  ? "Ready"
                  : system
                    ? "Degraded"
                    : "Offline"}
            </p>
            <p className="mt-2 text-xs text-slate-500">
              {system
                ? `v${system.version} · ${system.environment}`
                : "Backend health unavailable"}
            </p>
          </div>

          <div className="rounded-2xl border border-white/[0.07] bg-[#101727] p-5">
            <div className="flex items-center justify-between text-sm text-slate-400">
              Providers
              <Icon name="bot" size={19} />
            </div>
            <p className="mt-4 text-2xl font-bold text-blue-300">
              {providers
                ? `${providers.registered} registered`
                : loading
                  ? "Loading..."
                  : "Unavailable"}
            </p>
            <p className="mt-2 text-xs text-slate-500">
              {providers
                ? `${providers.available} ready · ${providers.total} tracked`
                : "Provider catalog unavailable"}
            </p>
          </div>

          <div className="rounded-2xl border border-white/[0.07] bg-[#101727] p-5">
            <div className="flex items-center justify-between text-sm text-slate-400">
              Usage today
              <Icon name="chart" size={19} />
            </div>
            <p className="mt-4 text-2xl font-bold text-violet-300">
              {usage
                ? `${usage.requests_today} requests`
                : user
                  ? loading
                    ? "Loading..."
                    : "Unavailable"
                  : "Sign in required"}
            </p>
            <p className="mt-2 text-xs text-slate-500">
              {usage
                ? `Limit ${usage.daily_limit} · ${usage.remaining_today} remaining`
                : "Usage is private to your account"}
            </p>
          </div>

          <div className="rounded-2xl border border-white/[0.07] bg-[#101727] p-5">
            <div className="flex items-center justify-between text-sm text-slate-400">
              Account
              <Icon name="user" size={19} />
            </div>
            <p className="mt-4 truncate text-lg font-bold text-slate-200">
              {user ? user.display_name || user.email : "Guest"}
            </p>
            <p className="mt-2 text-xs text-slate-500">
              {user
                ? `${user.role} · ${user.email_verified ? "email verified" : "email unverified"}`
                : "Register or sign in to save work"}
            </p>
          </div>
        </section>

        {user && (
          <section className="rounded-2xl border border-white/[0.07] bg-[#101727] p-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="font-semibold">Recent conversations</h2>
                <p className="mt-1 text-xs text-slate-500">
                  Saved conversations survive restarts and belong only to you.
                </p>
              </div>
              <Link
                href={moduleHref(
                  conversations?.conversations[0]?.module ?? "chat",
                )}
                className="rounded-lg border border-white/10 px-3 py-2 text-xs text-slate-300 transition hover:bg-white/5"
              >
                View all
              </Link>
            </div>

            <div className="mt-4 space-y-2">
              {conversations?.conversations.length === 0 && (
                <p className="rounded-xl border border-white/[0.07] bg-white/[0.02] p-4 text-sm text-slate-400">
                  No conversations yet. Start one in AI Chat or AI Arena.
                </p>
              )}

              {conversations?.conversations.map((conversation) => (
                <Link
                  key={conversation.id}
                  href={moduleHref(conversation.module, conversation.id)}
                  className="flex items-center justify-between gap-3 rounded-xl border border-white/[0.07] bg-white/[0.02] px-4 py-3 transition hover:bg-white/[0.05]"
                >
                  <span className="min-w-0">
                    <span className="block truncate text-sm font-medium">
                      {conversation.title}
                    </span>
                    <span className="mt-0.5 block text-[10px] text-slate-500">
                      {conversation.module} · {conversation.message_count}{" "}
                      messages
                    </span>
                  </span>
                  <Icon name="arrow" size={15} />
                </Link>
              ))}
            </div>
          </section>
        )}

        <section>
          <div className="mb-4">
            <h2 className="text-lg font-semibold">AI Workspace</h2>
            <p className="mt-1 text-xs text-slate-500">
              Functional text-based modules backed by the same provider
              orchestration layer.
            </p>
          </div>

          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            {modules.map((module) => (
              <Link
                key={module.href}
                href={module.href}
                className="group rounded-2xl border border-white/[0.07] bg-[#101727] p-5 transition hover:-translate-y-1 hover:border-blue-400/30 hover:bg-[#141e32]"
              >
                <div
                  className={`flex h-11 w-11 items-center justify-center rounded-xl bg-white/[0.04] ${module.tone}`}
                >
                  <Icon name={module.icon} size={22} />
                </div>
                <h3 className="mt-4 font-semibold transition group-hover:text-blue-300">
                  {module.name}
                </h3>
                <p className="mt-2 min-h-10 text-xs leading-5 text-slate-500">
                  {module.description}
                </p>
              </Link>
            ))}
          </div>
        </section>

        <footer className="border-t border-white/[0.07] py-5 text-center text-[10px] text-slate-600">
          AI UNIVERSE · {system ? `v${system.version}` : "development"} ·
          Adults 18+ only · Provider availability is reported honestly
        </footer>
      </div>
    </AppShell>
  );
}
