"use client";

import { useEffect, useState } from "react";

import { AppShell } from "@/components/AppShell";
import { Icon } from "@/components/Icon";
import { isProviderReady } from "@/components/ProviderSelector";
import { apiFetch } from "@/lib/api";
import type {
  Agent,
  AgentList,
  AgentRunResponse,
  ConversationDetail,
  ConversationListResponse,
} from "@/lib/types";
import { useProviders } from "@/lib/useProviders";

const templates = [
  {
    name: "Summarizer",
    description: "Condenses long text into key points.",
    instructions:
      "Summarize the task input into concise bullet points. Preserve uncertainty and never invent facts.",
  },
  {
    name: "Reviewer",
    description: "Reviews plans and drafts for gaps.",
    instructions:
      "Review the task input for risks, missing information, and unclear assumptions. Provide a prioritized checklist.",
  },
  {
    name: "Planner",
    description: "Turns goals into ordered steps.",
    instructions:
      "Turn the task into a practical ordered plan with milestones, dependencies, and verification steps.",
  },
];

export default function AgentsPage() {
  const {
    providers,
    loading: providersLoading,
    error: providersError,
  } = useProviders();
  const [agents, setAgents] = useState<Agent[]>([]);
  const [runs, setRuns] = useState<ConversationListResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [creating, setCreating] = useState(false);
  const [form, setForm] = useState({
    name: "",
    description: "",
    instructions: "",
    provider_id: "mock",
  });
  const [taskDrafts, setTaskDrafts] = useState<Record<string, string>>({});
  const [runningId, setRunningId] = useState<string | null>(null);
  const [runResult, setRunResult] = useState<AgentRunResponse | null>(null);
  const [historyDetail, setHistoryDetail] =
    useState<ConversationDetail | null>(null);
  const [confirmDelete, setConfirmDelete] = useState<string | null>(null);
  const readyProviders = providers.filter(isProviderReady);
  const isReadyProvider = (providerId: string) =>
    readyProviders.some((provider) => provider.id === providerId);

  async function loadAgents() {
    setLoading(true);
    setError("");

    try {
      const [agentData, runData] = await Promise.all([
        apiFetch<AgentList>("/agents"),
        apiFetch<ConversationListResponse>("/conversations?module=agents&limit=20"),
      ]);
      setAgents(agentData.agents);
      setRuns(runData);
    } catch (loadError) {
      setError(
        loadError instanceof Error
          ? loadError.message
          : "Unable to load agents.",
      );
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadAgents();
  }, []);

  useEffect(() => {
    if (!isReadyProvider(form.provider_id)) {
      const mock = readyProviders.find(
        (provider) => provider.id === "mock",
      );

      setForm((current) => ({
        ...current,
        provider_id: mock?.id ?? readyProviders[0]?.id ?? "",
      }));
    }
    // isReadyProvider is derived from readyProviders.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [readyProviders, form.provider_id]);

  async function createAgent(event: React.FormEvent) {
    event.preventDefault();
    setCreating(true);
    setError("");
    setNotice("");

    try {
      await apiFetch<Agent>("/agents", {
        method: "POST",
        body: JSON.stringify(form),
      });
      setForm({
        name: "",
        description: "",
        instructions: "",
        provider_id: form.provider_id,
      });
      setNotice("Agent created.");
      await loadAgents();
    } catch (createError) {
      setError(
        createError instanceof Error
          ? createError.message
          : "Unable to create agent.",
      );
    } finally {
      setCreating(false);
    }
  }

  async function toggleAgent(agent: Agent) {
    try {
      await apiFetch<Agent>(`/agents/${agent.id}`, {
        method: "PATCH",
        body: JSON.stringify({ enabled: !agent.enabled }),
      });
      await loadAgents();
    } catch (toggleError) {
      setError(
        toggleError instanceof Error
          ? toggleError.message
          : "Unable to update agent.",
      );
    }
  }

  async function deleteAgent(agentId: string) {
    try {
      await apiFetch(`/agents/${agentId}`, { method: "DELETE" });
      setConfirmDelete(null);
      await loadAgents();
    } catch (deleteError) {
      setError(
        deleteError instanceof Error
          ? deleteError.message
          : "Unable to delete agent.",
      );
    }
  }

  async function runAgent(agent: Agent) {
    const task = (taskDrafts[agent.id] ?? "").trim();

    if (!task) {
      setError("Describe the task first.");
      return;
    }

    setRunningId(agent.id);
    setError("");
    setRunResult(null);

    try {
      const result = await apiFetch<AgentRunResponse>(
        `/agents/${agent.id}/run`,
        {
          method: "POST",
          body: JSON.stringify({ task }),
        },
      );
      setRunResult(result);
      setTaskDrafts((current) => ({ ...current, [agent.id]: "" }));
      await loadAgents();
    } catch (runError) {
      setError(
        runError instanceof Error
          ? runError.message
          : "Agent run failed.",
      );
    } finally {
      setRunningId(null);
    }
  }

  async function openRun(conversationId: string) {
    try {
      const detail = await apiFetch<ConversationDetail>(
        `/conversations/${conversationId}`,
      );
      setHistoryDetail(detail);
    } catch (historyError) {
      setError(
        historyError instanceof Error
          ? historyError.message
          : "Unable to load run history.",
      );
    }
  }

  return (
    <AppShell
      title="AI Agents"
      subtitle="Controlled, tool-free agent tasks"
    >
      <div className="grid gap-5 xl:grid-cols-[22rem_minmax(0,1fr)]">
        <aside className="space-y-5">
          <section className="rounded-2xl border border-white/[0.07] bg-[#101727] p-5">
            <h2 className="font-semibold">Create agent</h2>
            <p className="mt-1 text-xs leading-6 text-slate-500">
              Agents have no shell, file system, network, or tool access. They
              only receive the task and configured instructions.
            </p>

            <div className="mt-3 flex flex-wrap gap-2">
              {templates.map((template) => (
                <button
                  key={template.name}
                  type="button"
                  onClick={() =>
                    setForm({
                      name: template.name,
                      description: template.description,
                      instructions: template.instructions,
                      provider_id: form.provider_id,
                    })
                  }
                  className="rounded-lg border border-white/10 px-2 py-1 text-[10px] text-slate-300 transition hover:bg-white/5"
                >
                  {template.name}
                </button>
              ))}
            </div>

            <form onSubmit={createAgent} className="mt-4 space-y-3">
              <input
                required
                aria-label="Agent name"
                maxLength={120}
                value={form.name}
                onChange={(event) =>
                  setForm({ ...form, name: event.target.value })
                }
                placeholder="Agent name"
                className="w-full rounded-xl border border-white/10 bg-[#0b1020] px-3 py-2 text-sm outline-none focus:border-blue-400"
              />
              <input
                aria-label="Agent description"
                maxLength={500}
                value={form.description}
                onChange={(event) =>
                  setForm({ ...form, description: event.target.value })
                }
                placeholder="Short description"
                className="w-full rounded-xl border border-white/10 bg-[#0b1020] px-3 py-2 text-sm outline-none focus:border-blue-400"
              />
              <textarea
                aria-label="Agent instructions"
                maxLength={4000}
                rows={4}
                value={form.instructions}
                onChange={(event) =>
                  setForm({ ...form, instructions: event.target.value })
                }
                placeholder="Instructions and boundaries"
                className="w-full resize-none rounded-xl border border-white/10 bg-[#0b1020] px-3 py-2 text-sm outline-none focus:border-blue-400"
              />
              {providersError && (
                <p role="alert" className="text-xs text-red-300">
                  {providersError}
                </p>
              )}

              <select
                aria-label="Agent provider"
                value={form.provider_id}
                onChange={(event) =>
                  setForm({ ...form, provider_id: event.target.value })
                }
                disabled={providersLoading || readyProviders.length === 0}
                className="w-full rounded-xl border border-white/10 bg-[#0b1020] px-3 py-2 text-xs text-slate-200 disabled:opacity-40"
              >
                {readyProviders.length === 0 && (
                  <option value="">No provider available</option>
                )}
                {readyProviders.map((provider) => (
                  <option key={provider.id} value={provider.id}>
                    {provider.name} ·{" "}
                    {provider.verification_status.replaceAll("_", " ")}
                  </option>
                ))}
              </select>
              <button
                type="submit"
                disabled={
                  creating ||
                  !form.provider_id ||
                  readyProviders.length === 0 ||
                  providersLoading
                }
                className="w-full rounded-xl bg-blue-600 px-4 py-2 text-xs font-semibold text-white transition hover:bg-blue-500 disabled:opacity-40"
              >
                {creating ? "Creating..." : "Create agent"}
              </button>
            </form>

            {notice && (
              <p className="mt-3 text-xs text-emerald-300">{notice}</p>
            )}
          </section>

          <section className="rounded-2xl border border-white/[0.07] bg-[#101727] p-5">
            <h2 className="font-semibold">Recent runs</h2>
            <div className="mt-3 space-y-2">
              {runs?.conversations.length === 0 && (
                <p className="text-xs text-slate-500">No agent runs yet.</p>
              )}
              {runs?.conversations.map((conversation) => (
                <button
                  key={conversation.id}
                  type="button"
                  onClick={() => void openRun(conversation.id)}
                  className="flex w-full items-center justify-between gap-2 rounded-lg border border-white/[0.07] bg-white/[0.02] px-3 py-2 text-left text-xs text-slate-300 transition hover:bg-white/5"
                >
                  <span className="truncate">{conversation.title}</span>
                  <Icon name="arrow" size={13} />
                </button>
              ))}
            </div>
          </section>
        </aside>

        <div className="space-y-5">
          {error && (
            <div
              role="alert"
              className="rounded-xl border border-red-500/20 bg-red-500/[0.07] p-3 text-sm text-red-300"
            >
              {error}
            </div>
          )}

          <section className="rounded-2xl border border-white/[0.07] bg-[#101727] p-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="font-semibold">Your agents</h2>
                <p className="mt-1 text-xs text-slate-500">
                  {agents.length} configured · execution is limited to one
                  provider call per run
                </p>
              </div>
            </div>

            {loading && (
              <p className="mt-3 text-sm text-slate-500">Loading agents...</p>
            )}

            {!loading && agents.length === 0 && (
              <p className="mt-3 rounded-xl border border-white/[0.07] bg-white/[0.02] p-4 text-sm text-slate-400">
                No agents yet. Start from a template or create one manually.
              </p>
            )}

            <div className="mt-4 space-y-3">
              {agents.map((agent) => (
                <div
                  key={agent.id}
                  className="rounded-xl border border-white/[0.07] bg-white/[0.02] p-4"
                >
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <p className="font-medium">{agent.name}</p>
                        <span
                          className={`rounded-full border px-2 py-0.5 text-[9px] ${
                            agent.enabled
                              ? "border-emerald-400/20 bg-emerald-400/10 text-emerald-300"
                              : "border-white/10 text-slate-500"
                          }`}
                        >
                          {agent.enabled ? "enabled" : "disabled"}
                        </span>
                        <span className="text-[10px] text-slate-500">
                          {agent.provider_id}
                          {!isReadyProvider(agent.provider_id) &&
                            " · provider unavailable"}
                        </span>
                      </div>
                      <p className="mt-1 text-xs text-slate-500">
                        {agent.description || "No description"}
                      </p>
                    </div>

                    <div className="flex flex-wrap gap-2">
                      <button
                        type="button"
                        onClick={() => void toggleAgent(agent)}
                        className="rounded-lg border border-white/10 px-2 py-1 text-[10px] text-slate-300 transition hover:bg-white/5"
                      >
                        {agent.enabled ? "Disable" : "Enable"}
                      </button>
                      {confirmDelete === agent.id ? (
                        <>
                          <button
                            type="button"
                            onClick={() => void deleteAgent(agent.id)}
                            className="rounded-lg bg-red-600 px-2 py-1 text-[10px] font-semibold"
                          >
                            Confirm
                          </button>
                          <button
                            type="button"
                            onClick={() => setConfirmDelete(null)}
                            className="rounded-lg border border-white/10 px-2 py-1 text-[10px]"
                          >
                            Cancel
                          </button>
                        </>
                      ) : (
                        <button
                          type="button"
                          onClick={() => setConfirmDelete(agent.id)}
                          className="rounded-lg border border-red-400/20 px-2 py-1 text-[10px] text-red-300"
                        >
                          Delete
                        </button>
                      )}
                    </div>
                  </div>

                  <p className="mt-3 whitespace-pre-wrap break-words text-[11px] leading-6 text-slate-500">
                    {agent.instructions || "No custom instructions."}
                  </p>

                  <div className="mt-3 flex flex-col gap-2 sm:flex-row">
                    <input
                      aria-label={`Task for ${agent.name}`}
                      value={taskDrafts[agent.id] ?? ""}
                      onChange={(event) =>
                        setTaskDrafts((current) => ({
                          ...current,
                          [agent.id]: event.target.value,
                        }))
                      }
                      placeholder="Task for this agent..."
                      maxLength={10000}
                      disabled={
                        !agent.enabled ||
                        !isReadyProvider(agent.provider_id)
                      }
                      className="min-w-0 flex-1 rounded-lg border border-white/10 bg-[#0b1020] px-3 py-2 text-xs outline-none focus:border-blue-400 disabled:opacity-40"
                    />
                    <button
                      type="button"
                      onClick={() => void runAgent(agent)}
                      disabled={
                        !agent.enabled ||
                        !isReadyProvider(agent.provider_id) ||
                        runningId !== null ||
                        !(taskDrafts[agent.id] ?? "").trim()
                      }
                      className="rounded-lg bg-blue-600 px-3 py-2 text-[11px] font-semibold text-white transition hover:bg-blue-500 disabled:opacity-40"
                    >
                      {runningId === agent.id ? "Running..." : "Run agent"}
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </section>

          {runResult && (
            <section className="rounded-2xl border border-emerald-400/15 bg-emerald-400/[0.04] p-5">
              <p className="text-[10px] uppercase tracking-wider text-emerald-300">
                Latest run · {runResult.agent.name} ·{" "}
                {runResult.result.provider}
              </p>
              <p className="mt-3 whitespace-pre-wrap break-words text-sm leading-7 text-slate-200">
                {runResult.result.status === "success"
                  ? runResult.result.reply
                  : runResult.result.error?.message}
              </p>
              <p className="mt-3 text-[10px] text-slate-500">
                {runResult.result.duration_ms} ms · conversation{" "}
                {runResult.conversation_id}
              </p>
            </section>
          )}

          {historyDetail && (
            <section className="rounded-2xl border border-white/[0.07] bg-[#101727] p-5">
              <div className="flex items-center justify-between">
                <h2 className="font-semibold">{historyDetail.title}</h2>
                <button
                  type="button"
                  onClick={() => setHistoryDetail(null)}
                  className="text-[10px] text-slate-500 hover:text-white"
                >
                  Close
                </button>
              </div>
              <div className="mt-3 space-y-2">
                {historyDetail.messages.map((message) => (
                  <div
                    key={message.id}
                    className="rounded-lg border border-white/[0.07] bg-white/[0.02] p-3"
                  >
                    <p className="text-[10px] uppercase tracking-wider text-slate-500">
                      {message.role} · {message.provider ?? "system"}
                    </p>
                    <p className="mt-1 whitespace-pre-wrap break-words text-xs leading-6 text-slate-300">
                      {message.content ||
                        message.error_message ||
                        "(empty)"}
                    </p>
                  </div>
                ))}
              </div>
            </section>
          )}
        </div>
      </div>
    </AppShell>
  );
}
