"use client";

import type { ProviderStatus } from "@/lib/types";

function lifecycleClasses(status: string): string {
  if (status === "ready") {
    return "border-emerald-400/20 bg-emerald-400/10 text-emerald-300";
  }

  if (status === "planned") {
    return "border-amber-400/20 bg-amber-400/10 text-amber-300";
  }

  return "border-red-400/20 bg-red-400/10 text-red-300";
}

export function isProviderReady(provider: ProviderStatus): boolean {
  return (
    provider.registered &&
    provider.available &&
    provider.lifecycle_status === "ready"
  );
}

export function providerVerificationLabel(provider: ProviderStatus): string {
  if (provider.verification_status === "internal_mock") {
    return "Internal mock · not an external model";
  }

  if (provider.verification_status === "mock_tested") {
    return "Mock-tested · live verification pending";
  }

  if (!provider.implemented) {
    return "Adapter not implemented";
  }

  return "Live verification pending";
}

export function ProviderSelector({
  providers,
  selected,
  onChange,
  disabled = false,
  minSelected = 1,
  maxSelected = 5,
  compact = false,
}: {
  providers: ProviderStatus[];
  selected: string[];
  onChange: (providers: string[]) => void;
  disabled?: boolean;
  minSelected?: number;
  maxSelected?: number;
  compact?: boolean;
}) {
  function toggle(providerId: string) {
    if (disabled) {
      return;
    }

    if (selected.includes(providerId)) {
      if (selected.length <= minSelected) {
        return;
      }

      onChange(selected.filter((item) => item !== providerId));
      return;
    }

    if (selected.length >= maxSelected) {
      return;
    }

    onChange([...selected, providerId]);
  }

  const readyCount = providers.filter(isProviderReady).length;

  return (
    <div>
      <div
        className={`grid gap-2 ${
          compact
            ? "grid-cols-1 sm:grid-cols-2 xl:grid-cols-3"
            : "grid-cols-1 sm:grid-cols-2"
        }`}
      >
        {providers.map((provider) => {
          const isSelected = selected.includes(provider.id);
          const ready = isProviderReady(provider);
          const disabledByAvailability = !ready && !isSelected;
          const disabledByLimit =
            !isSelected && selected.length >= maxSelected;

          return (
            <button
              key={provider.id}
              type="button"
              onClick={() => toggle(provider.id)}
              disabled={
                disabled ||
                disabledByAvailability ||
                disabledByLimit
              }
              aria-pressed={isSelected}
              aria-label={`${provider.name}: ${
                ready
                  ? `available, ${providerVerificationLabel(provider)}`
                  : provider.reason
              }`}
              title={provider.reason}
              className={`rounded-xl border p-3 text-left transition disabled:cursor-not-allowed disabled:opacity-50 ${
                isSelected
                  ? "border-blue-500/60 bg-blue-500/[0.09]"
                  : "border-white/[0.08] bg-white/[0.02] enabled:hover:bg-white/[0.05]"
              }`}
            >
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0">
                  <p className="truncate text-sm font-semibold">
                    {provider.name}
                  </p>
                  <p className="truncate text-[10px] text-slate-500">
                    {provider.company}
                    {provider.model ? ` · ${provider.model}` : ""}
                  </p>
                </div>
                <span
                  className={`shrink-0 rounded-full border px-2 py-0.5 text-[9px] ${lifecycleClasses(provider.lifecycle_status)}`}
                >
                  {provider.lifecycle_status.replaceAll("_", " ")}
                </span>
              </div>

              <p
                className="mt-2 line-clamp-2 text-[10px] leading-4 text-slate-500"
                title={provider.reason}
              >
                {ready
                  ? providerVerificationLabel(provider)
                  : provider.reason}
              </p>
            </button>
          );
        })}
      </div>

      <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-[10px] text-slate-500">
        <span>
          {selected.length} selected · minimum {minSelected} · maximum{" "}
          {maxSelected}
        </span>
        <span>
          {readyCount} ready of {providers.length}
        </span>
      </div>
    </div>
  );
}
