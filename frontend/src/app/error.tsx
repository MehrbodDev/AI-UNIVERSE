"use client";

export default function GlobalError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <main className="flex min-h-screen items-center justify-center bg-[#080b14] px-4 text-white">
      <div className="max-w-md rounded-2xl border border-red-400/20 bg-red-500/[0.06] p-6 text-center">
        <h1 className="text-xl font-semibold">Something went wrong</h1>
        <p className="mt-3 text-sm leading-7 text-slate-400">
          The page could not finish loading. Your account data is not changed.
        </p>
        <p className="mt-2 break-words text-[10px] text-slate-500">
          {error.message}
        </p>
        <button
          type="button"
          onClick={reset}
          className="mt-5 rounded-xl bg-blue-600 px-4 py-2 text-sm font-semibold"
        >
          Try again
        </button>
      </div>
    </main>
  );
}
