import Link from "next/link";

export default function NotFound() {
  return (
    <main className="flex min-h-screen items-center justify-center bg-[#080b14] px-4 text-white">
      <div className="max-w-md text-center">
        <p className="text-[10px] font-semibold uppercase tracking-[0.3em] text-blue-300">
          404
        </p>
        <h1 className="mt-3 text-2xl font-semibold">Page not found</h1>
        <p className="mt-3 text-sm leading-7 text-slate-400">
          The page you requested does not exist or is no longer available.
        </p>
        <Link
          href="/"
          className="mt-6 inline-block rounded-xl bg-blue-600 px-4 py-2 text-sm font-semibold"
        >
          Return home
        </Link>
      </div>
    </main>
  );
}
