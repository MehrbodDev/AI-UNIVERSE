"use client";

import { useEffect, useState } from "react";

import { apiFetch } from "@/lib/api";
import type { ProviderListResponse, ProviderStatus } from "@/lib/types";

export function useProviders() {
  const [providers, setProviders] = useState<ProviderStatus[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    const controller = new AbortController();

    async function load() {
      setLoading(true);
      setError("");

      try {
        const data = await apiFetch<ProviderListResponse>("/providers");
        setProviders(data.providers);
      } catch (err) {
        if (controller.signal.aborted) {
          return;
        }

        setError(
          err instanceof Error ? err.message : "Unable to load providers.",
        );
      } finally {
        if (!controller.signal.aborted) {
          setLoading(false);
        }
      }
    }

    void load();

    return () => controller.abort();
  }, []);

  return { providers, loading, error };
}
