"use client";

import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";

import {
  isProviderReady,
  ProviderSelector,
} from "@/components/ProviderSelector";
import { apiFetch, ApiError } from "@/lib/api";
import { useProviders } from "@/lib/useProviders";
import type {
  ConversationDetail,
  ConversationListResponse,
  ConversationSummary,
  MessagePublic,
  SendMessageResponse,
  WorkspaceModule,
} from "@/lib/types";

interface MessageGroup {
  user: MessagePublic;
  replies: MessagePublic[];
}

function groupMessages(messages: MessagePublic[]): MessageGroup[] {
  const groups: MessageGroup[] = [];
  const groupsByUser = new Map<string, MessageGroup>();

  for (const message of messages) {
    if (message.role === "user") {
      const group = { user: message, replies: [] };
      groups.push(group);
      groupsByUser.set(message.id, group);
      continue;
    }

    if (message.role !== "assistant") {
      continue;
    }

    const group = message.retry_of
      ? groupsByUser.get(message.retry_of)
      : groups[groups.length - 1];

    if (group) {
      group.replies.push(message);
    }
  }

  return groups;
}

function transientResultMessage(
  result: SendMessageResponse["results"][number],
  requestGroup: string,
  index: number,
): MessagePublic {
  return {
    id: `ephemeral-${requestGroup}-${index}`,
    role: "assistant",
    content: result.reply ?? "",
    provider: result.provider,
    model: result.model,
    status: result.status,
    error_code: result.error?.code ?? null,
    error_message: result.error?.message ?? null,
    duration_ms: result.duration_ms,
    input_tokens: result.usage?.input_tokens ?? null,
    output_tokens: result.usage?.output_tokens ?? null,
    cost_usd: result.usage?.cost_usd ?? null,
    request_group: requestGroup,
    retry_of: null,
    created_at: new Date().toISOString(),
  };
}

function formatDuration(durationMs: number | null): string | null {
  if (durationMs === null) {
    return null;
  }

  if (durationMs < 1000) {
    return `${durationMs} ms`;
  }

  return `${(durationMs / 1000).toFixed(1)} s`;
}

function usageLabel(message: MessagePublic): string | null {
  const parts: string[] = [];

  if (message.input_tokens !== null || message.output_tokens !== null) {
    parts.push(
      `${message.input_tokens ?? 0} in / ${message.output_tokens ?? 0} out tokens`,
    );
  }

  if (message.cost_usd !== null) {
    parts.push(`$${message.cost_usd.toFixed(6)}`);
  }

  return parts.length > 0 ? parts.join(" · ") : null;
}

function ReplyCard({ message }: { message: MessagePublic }) {
  const [copied, setCopied] = useState(false);

  async function copyReply() {
    if (!message.content) {
      return;
    }

    await navigator.clipboard.writeText(message.content);
    setCopied(true);
    window.setTimeout(() => setCopied(false), 1500);
  }

  const duration = formatDuration(message.duration_ms);
  const usage = usageLabel(message);

  return (
    <div className="overflow-hidden rounded-2xl border border-white/[0.08] bg-[#111827]">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-white/[0.07] px-4 py-3">
        <div className="min-w-0">
          <p className="truncate text-sm font-semibold">
            {message.provider ?? "Provider"}
          </p>
          <p className="truncate text-[10px] text-slate-500">
            {message.model ?? "Model unavailable"}
            {duration ? ` · ${duration}` : ""}
          </p>
        </div>

        <div className="flex items-center gap-2">
          <span
            className={`rounded-full border px-2.5 py-1 text-[10px] ${
              message.status === "success"
                ? "border-emerald-400/20 bg-emerald-400/10 text-emerald-300"
                : "border-red-400/20 bg-red-400/10 text-red-300"
            }`}
          >
            {message.status === "success" ? "Success" : "Error"}
          </span>
          {message.status === "success" && (
            <button
              type="button"
              onClick={() => void copyReply()}
              className="rounded-lg border border-white/10 px-2 py-1 text-[10px] text-slate-400 transition hover:bg-white/5"
            >
              {copied ? "Copied" : "Copy"}
            </button>
          )}
        </div>
      </div>

      <div className="p-4">
        {message.status === "success" ? (
          <p className="whitespace-pre-wrap break-words text-sm leading-7 text-slate-200">
            {message.content}
          </p>
        ) : (
          <div className="space-y-2">
            <p className="text-sm font-medium text-red-300">
              {message.error_message ?? "Provider request failed."}
            </p>
            <p className="text-[10px] text-slate-500">
              Error code: {message.error_code ?? "unknown"}
            </p>
          </div>
        )}

        {usage && (
          <p className="mt-3 text-[10px] text-slate-500">{usage}</p>
        )}
      </div>
    </div>
  );
}

export function ConversationWorkspace({
  module,
  title,
  subtitle,
  emptyTitle,
  emptyDescription,
  placeholder,
  minProviders = 1,
  maxProviders = 5,
}: {
  module: WorkspaceModule;
  title: string;
  subtitle: string;
  emptyTitle: string;
  emptyDescription: string;
  placeholder: string;
  minProviders?: number;
  maxProviders?: number;
}) {
  const { providers, loading: providersLoading, error: providersError } =
    useProviders();
  const [selected, setSelected] = useState<string[]>([]);
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [conversationsLoading, setConversationsLoading] = useState(true);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [detail, setDetail] = useState<ConversationDetail | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [notice, setNotice] = useState("");
  const [renaming, setRenaming] = useState(false);
  const [titleDraft, setTitleDraft] = useState("");
  const [confirmDelete, setConfirmDelete] = useState(false);
  const bottomRef = useRef<HTMLDivElement>(null);

  const groups = useMemo(
    () => groupMessages(detail?.messages ?? []),
    [detail],
  );
  const readyProviders = useMemo(
    () => providers.filter(isProviderReady),
    [providers],
  );
  const requiredProviders =
    readyProviders.length === 0
      ? minProviders
      : Math.min(minProviders, readyProviders.length);
  const readyProviderIds = useMemo(
    () => new Set(readyProviders.map((provider) => provider.id)),
    [readyProviders],
  );
  const readyProviderKey = [...readyProviderIds].sort().join(",");

  useEffect(() => {
    if (providers.length === 0) {
      return;
    }

    const readyIds = new Set(
      providers.filter(isProviderReady).map((provider) => provider.id),
    );

    setSelected((current) => {
      const retained = current.filter((providerId) =>
        readyIds.has(providerId),
      );

      return retained.length === current.length ? current : retained;
    });
  }, [providers]);

  useEffect(() => {
    if (providers.length === 0 || selected.length > 0) {
      return;
    }

    const ordered = [...readyProviders].sort((a, b) => {
      if (a.id === "mock") return -1;
      if (b.id === "mock") return 1;
      return a.name.localeCompare(b.name);
    });
    const picks = ordered
      .slice(0, maxProviders)
      .map((provider) => provider.id);

    setSelected(picks);
  }, [providers.length, readyProviders, selected.length, maxProviders]);

  const loadConversations = useCallback(async () => {
    setConversationsLoading(true);

    try {
      const data = await apiFetch<ConversationListResponse>(
        `/conversations?module=${module}&limit=50`,
      );
      setConversations(data.conversations);
    } catch (error) {
      setNotice(
        error instanceof Error
          ? error.message
          : "Unable to load conversations.",
      );
    } finally {
      setConversationsLoading(false);
    }
  }, [module]);

  useEffect(() => {
    void loadConversations();
  }, [loadConversations]);

  useEffect(() => {
    const requested = new URLSearchParams(window.location.search).get(
      "conversation",
    );

    if (requested) {
      setActiveId(requested);
    }
  }, []);

  useEffect(() => {
    if (activeId === null && conversations.length > 0) {
      setActiveId(conversations[0].id);
    }
  }, [activeId, conversations]);

  useEffect(() => {
    if (activeId === null) {
      setDetail(null);
      return;
    }

    const controller = new AbortController();
    setDetailLoading(true);

    async function loadDetail() {
      try {
        const data = await apiFetch<ConversationDetail>(
          `/conversations/${activeId}`,
        );

        if (!controller.signal.aborted) {
          setDetail(data);
          const stored = (data.provider_ids ?? []).filter((providerId) =>
            readyProviderIds.has(providerId),
          );

          if (stored.length > 0) {
            setSelected(stored);
          }
        }
      } catch (error) {
        if (!controller.signal.aborted) {
          setNotice(
            error instanceof Error
              ? error.message
              : "Unable to load conversation.",
          );
        }
      } finally {
        if (!controller.signal.aborted) {
          setDetailLoading(false);
        }
      }
    }

    void loadDetail();

    return () => controller.abort();
  }, [activeId, readyProviderKey, readyProviderIds]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [detail, sending]);

  async function createConversation(): Promise<ConversationSummary> {
    const created = await apiFetch<ConversationSummary>("/conversations", {
      method: "POST",
      body: JSON.stringify({
        module,
        provider_ids: selected,
      }),
    });

    setConversations((current) => [created, ...current]);
    setActiveId(created.id);
    setDetail({ ...created, messages: [] });
    setNotice("");

    return created;
  }

  async function handleNewConversation() {
    try {
      await createConversation();
      setInput("");
      setConfirmDelete(false);
    } catch (error) {
      setNotice(
        error instanceof Error
          ? error.message
          : "Unable to create a conversation.",
      );
    }
  }

  async function handleSend() {
    const message = input.trim();

    if (!message || sending) {
      return;
    }

    if (selected.some((providerId) => !readyProviderIds.has(providerId))) {
      setSelected((current) =>
        current.filter((providerId) => readyProviderIds.has(providerId)),
      );
      setNotice("Remove unavailable providers before sending.");
      return;
    }

    if (selected.length < requiredProviders) {
      setNotice(
        `Select at least ${requiredProviders} available provider(s).`,
      );
      return;
    }

    setSending(true);
    setNotice("");

    let conversationId = activeId;
    let sent: SendMessageResponse;

    try {
      if (conversationId === null) {
        const created = await createConversation();
        conversationId = created.id;
      }

      sent = await apiFetch<SendMessageResponse>(
        `/conversations/${conversationId}/messages`,
        {
          method: "POST",
          body: JSON.stringify({
            message,
            provider_ids: selected,
          }),
        },
      );
      setInput("");
    } catch (error) {
      if (error instanceof ApiError && error.status === 429) {
        setNotice(error.message);
      } else {
        setNotice(
          error instanceof Error
            ? error.message
            : "Unable to send the message.",
        );
      }
      setSending(false);
      return;
    }

    const fallbackDetail: ConversationDetail = {
      ...sent.conversation,
      messages: [
        ...(detail?.messages ?? []),
        sent.user_message,
        ...sent.results.map((result, index) =>
          transientResultMessage(
            result,
            sent.request_group,
            index,
          ),
        ),
      ],
    };

    try {
      const updated = await apiFetch<ConversationDetail>(
        `/conversations/${conversationId}`,
      );

      setDetail(updated.messages.length > 0 ? updated : fallbackDetail);
    } catch {
      setDetail(fallbackDetail);
      setNotice(
        "The message was sent, but the latest history could not be refreshed.",
      );
    }

    await loadConversations();
    setSending(false);
  }

  async function handleRetry(userMessageId: string) {
    if (!activeId) {
      return;
    }

    if (selected.some((providerId) => !readyProviderIds.has(providerId))) {
      setSelected((current) =>
        current.filter((providerId) => readyProviderIds.has(providerId)),
      );
      setNotice("Remove unavailable providers before retrying.");
      return;
    }

    setSending(true);
    setNotice("");

    try {
      await apiFetch(
        `/conversations/${activeId}/messages/${userMessageId}/retry`,
        {
          method: "POST",
          body: JSON.stringify({ provider_ids: selected }),
        },
      );
    } catch (error) {
      setNotice(
        error instanceof Error ? error.message : "Retry failed.",
      );
      setSending(false);
      return;
    }

    try {
      const updated = await apiFetch<ConversationDetail>(
        `/conversations/${activeId}`,
      );
      setDetail(updated);
    } catch {
      setNotice(
        "Retry completed, but the latest history could not be refreshed.",
      );
    }

    await loadConversations();
    setSending(false);
  }

  async function saveTitle() {
    if (!activeId) {
      return;
    }

    const title = titleDraft.trim();

    if (!title) {
      return;
    }

    try {
      const updated = await apiFetch<ConversationSummary>(
        `/conversations/${activeId}`,
        {
          method: "PATCH",
          body: JSON.stringify({ title }),
        },
      );

      setDetail((current) =>
        current ? { ...current, title: updated.title } : current,
      );
      setConversations((current) =>
        current.map((conversation) =>
          conversation.id === updated.id
            ? { ...conversation, title: updated.title }
            : conversation,
        ),
      );
      setRenaming(false);
    } catch (error) {
      setNotice(
        error instanceof Error ? error.message : "Rename failed.",
      );
    }
  }

  async function deleteConversation() {
    if (!activeId) {
      return;
    }

    try {
      const deletedId = activeId;

      await apiFetch(`/conversations/${deletedId}`, {
        method: "DELETE",
      });
      setConversations((current) =>
        current.filter((conversation) => conversation.id !== deletedId),
      );
      setActiveId(null);
      setDetail(null);
      setConfirmDelete(false);
      await loadConversations();
    } catch (error) {
      setNotice(
        error instanceof Error ? error.message : "Delete failed.",
      );
    }
  }

  const selectedUnavailable = providers.filter(
    (provider) =>
      selected.includes(provider.id) && !isProviderReady(provider),
  );

  return (
    <div className="grid gap-5 lg:grid-cols-[18rem_minmax(0,1fr)]">
      <aside className="rounded-2xl border border-white/[0.07] bg-[#101727] p-3">
        <div className="flex items-center justify-between gap-2 px-1">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
            Sessions
          </h2>
          <button
            type="button"
            onClick={() => void handleNewConversation()}
            disabled={sending || providersLoading}
            className="rounded-lg bg-blue-600 px-2.5 py-1.5 text-[11px] font-semibold text-white transition hover:bg-blue-500 disabled:opacity-40"
          >
            New
          </button>
        </div>

        <label className="mt-3 block lg:hidden">
          <span className="sr-only">Select conversation</span>
          <select
            value={activeId ?? ""}
            onChange={(event) => setActiveId(event.target.value || null)}
            className="w-full rounded-lg border border-white/10 bg-[#0b1020] px-2 py-2 text-xs text-slate-200"
          >
            <option value="">New session</option>
            {conversations.map((conversation) => (
              <option key={conversation.id} value={conversation.id}>
                {conversation.title}
              </option>
            ))}
          </select>
        </label>

        <div className="mt-3 hidden max-h-[60vh] space-y-1 overflow-y-auto lg:block">
          {conversationsLoading && (
            <p className="px-2 py-2 text-xs text-slate-500">Loading...</p>
          )}

          {!conversationsLoading && conversations.length === 0 && (
            <p className="px-2 py-2 text-xs text-slate-500">
              No saved sessions yet.
            </p>
          )}

          {conversations.map((conversation) => (
            <button
              key={conversation.id}
              type="button"
              onClick={() => {
                setActiveId(conversation.id);
                setConfirmDelete(false);
                setRenaming(false);
              }}
              className={`w-full rounded-xl px-2.5 py-2 text-left text-xs transition ${
                conversation.id === activeId
                  ? "bg-blue-500/15 text-blue-200"
                  : "text-slate-400 hover:bg-white/5 hover:text-white"
              }`}
            >
              <span className="block truncate font-medium">
                {conversation.title}
              </span>
              <span className="mt-0.5 block text-[10px] text-slate-500">
                {conversation.message_count} messages
              </span>
            </button>
          ))}
        </div>
      </aside>

      <section className="min-w-0 rounded-2xl border border-white/[0.07] bg-[#0b1020] p-4 sm:p-5">
        <div className="flex flex-wrap items-start justify-between gap-3 border-b border-white/[0.07] pb-4">
          <div className="min-w-0">
            {renaming && detail ? (
              <div className="flex items-center gap-2">
                <input
                  value={titleDraft}
                  onChange={(event) => setTitleDraft(event.target.value)}
                  maxLength={200}
                  className="rounded-lg border border-white/15 bg-[#101727] px-2 py-1 text-sm text-white outline-none focus:border-blue-400"
                />
                <button
                  type="button"
                  onClick={() => void saveTitle()}
                  className="rounded-lg bg-blue-600 px-2 py-1 text-[11px] font-semibold"
                >
                  Save
                </button>
                <button
                  type="button"
                  onClick={() => setRenaming(false)}
                  className="rounded-lg border border-white/10 px-2 py-1 text-[11px] text-slate-300"
                >
                  Cancel
                </button>
              </div>
            ) : (
              <>
                <h2 className="truncate text-lg font-semibold">
                  {detail?.title ?? title}
                </h2>
                <p className="mt-1 text-xs text-slate-500">{subtitle}</p>
              </>
            )}
          </div>

          {detail && (
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={() => {
                  setTitleDraft(detail.title);
                  setRenaming(true);
                }}
                className="rounded-lg border border-white/10 px-2.5 py-1.5 text-[11px] text-slate-300 transition hover:bg-white/5"
              >
                Rename
              </button>
              {confirmDelete ? (
                <>
                  <button
                    type="button"
                    onClick={() => void deleteConversation()}
                    className="rounded-lg bg-red-600 px-2.5 py-1.5 text-[11px] font-semibold text-white"
                  >
                    Confirm delete
                  </button>
                  <button
                    type="button"
                    onClick={() => setConfirmDelete(false)}
                    className="rounded-lg border border-white/10 px-2.5 py-1.5 text-[11px] text-slate-300"
                  >
                    Cancel
                  </button>
                </>
              ) : (
                <button
                  type="button"
                  onClick={() => setConfirmDelete(true)}
                  className="rounded-lg border border-red-400/20 px-2.5 py-1.5 text-[11px] text-red-300 transition hover:bg-red-500/10"
                >
                  Delete
                </button>
              )}
            </div>
          )}
        </div>

        {providersError && (
          <div
            role="alert"
            className="mt-4 rounded-xl border border-red-500/20 bg-red-500/[0.07] p-3 text-sm text-red-300"
          >
            {providersError}
          </div>
        )}

        {notice && (
          <div
            role="alert"
            className="mt-4 rounded-xl border border-amber-400/20 bg-amber-400/[0.06] p-3 text-xs text-amber-200"
          >
            {notice}
          </div>
        )}

        <details
          className="mt-4 rounded-xl border border-white/[0.07] bg-white/[0.02] p-3"
          open={!detail}
        >
          <summary className="cursor-pointer text-xs font-medium text-slate-300">
            Providers ({selected.length} selected)
          </summary>
          <div className="mt-3">
            {providersLoading ? (
              <p className="text-xs text-slate-500">Loading providers...</p>
            ) : (
              <ProviderSelector
                providers={providers}
                selected={selected}
                onChange={setSelected}
                disabled={sending}
                minSelected={requiredProviders}
                maxSelected={maxProviders}
                compact
              />
            )}
          </div>

        </details>

        {selectedUnavailable.length > 0 && (
          <div
            role="alert"
            className="mt-3 rounded-lg border border-amber-400/20 bg-amber-400/[0.06] p-2 text-[10px] leading-5 text-amber-200"
          >
            Not ready:{" "}
            {selectedUnavailable
              .map(
                (provider) =>
                  `${provider.name} (${provider.reason})`,
              )
              .join(" · ")}
          </div>
        )}

        <div className="mt-4 min-h-[35vh] space-y-5">
          {detailLoading && (
            <p className="text-sm text-slate-500">Loading messages...</p>
          )}

          {!detailLoading && groups.length === 0 && (
            <div className="flex min-h-[30vh] flex-col items-center justify-center text-center">
              <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-gradient-to-br from-blue-500/20 to-violet-500/20 text-2xl">
                ✦
              </div>
              <h3 className="mt-5 text-xl font-semibold">{emptyTitle}</h3>
              <p className="mt-2 max-w-md text-sm leading-7 text-slate-400">
                {emptyDescription}
              </p>
            </div>
          )}

          {groups.map((group) => {
            const failed = group.replies.some(
              (reply) => reply.status === "error",
            );

            return (
              <article key={group.user.id} className="space-y-3">
                <div className="flex justify-end">
                  <div className="max-w-[92%] rounded-2xl rounded-br-sm bg-blue-600 p-3.5 sm:max-w-[75%]">
                    <p className="mb-1 text-[9px] font-semibold uppercase tracking-wider text-blue-100/70">
                      You
                    </p>
                    <p className="whitespace-pre-wrap break-words text-sm leading-7">
                      {group.user.content}
                    </p>
                  </div>
                </div>

                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="text-[10px] uppercase tracking-wider text-slate-500">
                    {group.replies.length} provider response(s)
                  </p>

                  {failed && (
                    <button
                      type="button"
                      onClick={() => void handleRetry(group.user.id)}
                      disabled={sending}
                      className="rounded-lg border border-amber-400/20 px-2.5 py-1 text-[10px] text-amber-300 transition hover:bg-amber-400/10 disabled:opacity-40"
                    >
                      Retry failed request
                    </button>
                  )}
                </div>

                <div className="grid gap-3 xl:grid-cols-2">
                  {group.replies.map((reply) => (
                    <ReplyCard key={reply.id} message={reply} />
                  ))}
                </div>
              </article>
            );
          })}

          {sending && (
            <div className="rounded-xl border border-white/[0.08] bg-[#111827] p-3 text-sm text-slate-400">
              Waiting for provider responses...
            </div>
          )}

          <div ref={bottomRef} />
        </div>

        <form
          onSubmit={(event) => {
            event.preventDefault();
            void handleSend();
          }}
          className="mt-4 rounded-2xl border border-white/[0.08] bg-[#111827] p-3"
        >
          <textarea
            value={input}
            onChange={(event) => setInput(event.target.value)}
            placeholder={placeholder}
            rows={3}
            maxLength={10000}
            disabled={sending || providersLoading}
            className="w-full resize-none bg-transparent px-2 py-1.5 text-sm leading-7 text-white outline-none placeholder:text-slate-600 disabled:opacity-50"
          />

          <div className="flex flex-wrap items-center justify-between gap-2 border-t border-white/[0.07] pt-3">
            <span className="px-2 text-[10px] text-slate-500">
              {selected.length} providers selected · responses are independent
            </span>

            <button
              type="submit"
              disabled={
                sending ||
                providersLoading ||
                selected.length < requiredProviders ||
                selected.length > maxProviders ||
                !input.trim()
              }
              className="rounded-xl bg-blue-600 px-4 py-2 text-xs font-semibold text-white transition hover:bg-blue-500 disabled:cursor-not-allowed disabled:opacity-40"
            >
              {sending ? "Processing..." : "Send"}
            </button>
          </div>
        </form>
      </section>
    </div>
  );
}
