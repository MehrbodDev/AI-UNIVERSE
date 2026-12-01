"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";

import { Icon } from "@/components/Icon";
import { useAuth } from "@/components/AuthProvider";

const navigation = [
  { name: "Dashboard", href: "/", icon: "grid" },
  { name: "AI Chat", href: "/chat", icon: "message" },
  { name: "AI Arena", href: "/arena", icon: "arena" },
  { name: "Research Lab", href: "/research", icon: "search" },
  { name: "AI Classroom", href: "/classroom", icon: "book" },
  { name: "Code Studio", href: "/code-studio", icon: "code" },
  { name: "Knowledge Base", href: "/knowledge", icon: "database" },
  { name: "Creative Studio", href: "/creative", icon: "spark" },
  { name: "AI Agents", href: "/agents", icon: "bot" },
];

const footerNavigation = [
  { name: "Settings", href: "/settings", icon: "settings" },
  { name: "Account", href: "/account", icon: "user" },
];

function isActive(pathname: string, href: string): boolean {
  if (href === "/") {
    return pathname === "/";
  }

  return pathname === href || pathname.startsWith(`${href}/`);
}

function SignInRequired() {
  return (
    <main className="flex min-h-screen items-center justify-center bg-[#080b14] px-6 text-white">
      <div className="w-full max-w-md rounded-3xl border border-white/10 bg-[#101727] p-8 text-center">
        <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-blue-500/15 text-blue-300">
          <Icon name="shield" size={26} />
        </div>
        <h1 className="mt-5 text-xl font-semibold">Sign in required</h1>
        <p className="mt-3 text-sm leading-7 text-slate-400">
          AI UNIVERSE conversations, usage, and workspace data are private to
          your account.
        </p>
        <div className="mt-6 flex justify-center gap-3">
          <Link
            href="/login"
            className="rounded-xl bg-blue-600 px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-blue-500"
          >
            Sign in
          </Link>
          <Link
            href="/register"
            className="rounded-xl border border-white/15 px-5 py-2.5 text-sm font-semibold text-slate-200 transition hover:bg-white/5"
          >
            Create account
          </Link>
        </div>
      </div>
    </main>
  );
}

export function AppShell({
  children,
  title,
  subtitle,
  requireAuth = true,
}: {
  children: ReactNode;
  title: string;
  subtitle?: string;
  requireAuth?: boolean;
}) {
  const pathname = usePathname();
  const { user, loading, logout } = useAuth();

  if (requireAuth && loading) {
    return (
      <main className="flex min-h-screen items-center justify-center bg-[#080b14] text-sm text-slate-400">
        Loading workspace...
      </main>
    );
  }

  if (requireAuth && !user) {
    return <SignInRequired />;
  }

  return (
    <div className="min-h-screen bg-[#080b14] text-white">
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-64 flex-col border-r border-white/[0.07] bg-[#0b1020] lg:flex">
        <Link
          href="/"
          className="flex h-20 items-center gap-3 border-b border-white/[0.07] px-6"
        >
          <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-blue-500 to-violet-600 shadow-lg shadow-blue-500/20">
            <Icon name="spark" size={22} />
          </span>
          <span>
            <span className="block text-base font-bold tracking-wide">
              AI UNIVERSE
            </span>
            <span className="block text-[10px] tracking-[0.22em] text-slate-500">
              COMMAND CENTER
            </span>
          </span>
        </Link>

        <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-6">
          {navigation.map((item) => (
            <Link
              key={item.href}
              href={item.href}
              className={`flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm transition ${
                isActive(pathname, item.href)
                  ? "bg-blue-500/15 font-semibold text-blue-300"
                  : "text-slate-400 hover:bg-white/[0.05] hover:text-white"
              }`}
            >
              <Icon name={item.icon} size={18} />
              {item.name}
            </Link>
          ))}
        </nav>

        <div className="border-t border-white/[0.07] p-3">
          {footerNavigation.map((item) => (
            <Link
              key={item.href}
              href={item.href}
              className={`flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm transition ${
                isActive(pathname, item.href)
                  ? "bg-blue-500/15 font-semibold text-blue-300"
                  : "text-slate-400 hover:bg-white/[0.05] hover:text-white"
              }`}
            >
              <Icon name={item.icon} size={18} />
              {item.name}
            </Link>
          ))}

          {user?.role === "admin" && (
            <Link
              href="/admin"
              className={`flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm transition ${
                isActive(pathname, "/admin")
                  ? "bg-blue-500/15 font-semibold text-blue-300"
                  : "text-slate-400 hover:bg-white/[0.05] hover:text-white"
              }`}
            >
              <Icon name="shield" size={18} />
              Administration
            </Link>
          )}

          <div className="mt-2 rounded-xl border border-white/[0.07] bg-white/[0.03] p-3">
            {user ? (
              <>
                <p className="truncate text-xs font-medium text-slate-200">
                  {user.display_name || user.email}
                </p>
                <p className="mt-1 truncate text-[10px] text-slate-500">
                  {user.email}
                </p>
                <button
                  type="button"
                  onClick={() => void logout()}
                  className="mt-3 flex w-full items-center justify-center gap-2 rounded-lg border border-white/10 px-2 py-1.5 text-[11px] text-slate-300 transition hover:bg-white/5"
                >
                  <Icon name="logout" size={14} />
                  Sign out
                </button>
              </>
            ) : (
              <div className="flex gap-2">
                <Link
                  href="/login"
                  className="flex-1 rounded-lg bg-blue-600 px-2 py-1.5 text-center text-[11px] font-semibold"
                >
                  Sign in
                </Link>
                <Link
                  href="/register"
                  className="flex-1 rounded-lg border border-white/10 px-2 py-1.5 text-center text-[11px]"
                >
                  Register
                </Link>
              </div>
            )}
          </div>
        </div>
      </aside>

      <div className="lg:pl-64">
        <header className="sticky top-0 z-20 border-b border-white/[0.07] bg-[#080b14]/90 backdrop-blur">
          <div className="flex min-h-16 items-center justify-between gap-4 px-4 sm:px-8">
            <div className="min-w-0">
              <p className="text-[10px] uppercase tracking-[0.2em] text-slate-500">
                AI UNIVERSE
              </p>
              <h1 className="truncate text-base font-semibold sm:text-lg">
                {title}
              </h1>
              {subtitle && (
                <p className="truncate text-xs text-slate-500">{subtitle}</p>
              )}
            </div>

            <div className="flex items-center gap-3">
              <span className="hidden rounded-full border border-emerald-400/20 bg-emerald-400/10 px-3 py-1 text-[10px] font-medium text-emerald-300 sm:inline">
                {user ? user.role : "guest"}
              </span>
              <div className="flex h-9 w-9 items-center justify-center rounded-full border border-blue-400/20 bg-blue-500/10 text-xs font-bold text-blue-300">
                {user ? (user.display_name || user.email)[0].toUpperCase() : "AI"}
              </div>
            </div>
          </div>

          <nav className="flex gap-1 overflow-x-auto px-3 pb-2 lg:hidden">
            {[...navigation, ...footerNavigation].map((item) => (
              <Link
                key={item.href}
                href={item.href}
                className={`whitespace-nowrap rounded-lg px-3 py-1.5 text-xs ${
                  isActive(pathname, item.href)
                    ? "bg-blue-500/15 font-semibold text-blue-300"
                    : "text-slate-400"
                }`}
              >
                {item.name}
              </Link>
            ))}
            {user?.role === "admin" && (
              <Link
                href="/admin"
                className="whitespace-nowrap rounded-lg px-3 py-1.5 text-xs text-slate-400"
              >
                Administration
              </Link>
            )}
            {user && (
              <button
                type="button"
                onClick={() => void logout()}
                className="whitespace-nowrap rounded-lg px-3 py-1.5 text-xs text-red-300"
              >
                Sign out
              </button>
            )}
          </nav>
        </header>

        <main className="mx-auto w-full max-w-7xl p-4 sm:p-6 lg:p-8">
          {children}
        </main>
      </div>
    </div>
  );
}
