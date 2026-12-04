"use client";

import { useEffect, useState } from "react";

import { AppShell } from "@/components/AppShell";
import { Icon } from "@/components/Icon";
import { isProviderReady } from "@/components/ProviderSelector";
import { apiFetch } from "@/lib/api";
import type {
  KnowledgeAskResponse,
  KnowledgeDocument,
  KnowledgeDocumentList,
} from "@/lib/types";
import { useProviders } from "@/lib/useProviders";

const MAX_DOCUMENT_BYTES = 1_000_000;
const MAX_SELECTED_DOCUMENTS = 10;

export default function KnowledgePage() {
  const {
    providers,
    loading: providersLoading,
    error: providersError,
  } = useProviders();
  const [documents, setDocuments] = useState<KnowledgeDocument[]>([]);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [title, setTitle] = useState("");
  const [uploading, setUploading] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState<string | null>(null);
  const [selectedDocuments, setSelectedDocuments] = useState<string[]>([]);
  const [question, setQuestion] = useState("");
  const [providerId, setProviderId] = useState("mock");
  const [asking, setAsking] = useState(false);
  const [answer, setAnswer] = useState<KnowledgeAskResponse | null>(null);
  const readyProviders = providers.filter(isProviderReady);

  async function loadDocuments(query = search) {
    setLoading(true);
    setError("");

    try {
      const suffix = query.trim()
        ? `?search=${encodeURIComponent(query.trim())}`
        : "";
      const data = await apiFetch<KnowledgeDocumentList>(
        `/knowledge/documents${suffix}`,
      );
      setDocuments(data.documents);
    } catch (loadError) {
      setError(
        loadError instanceof Error
          ? loadError.message
          : "Unable to load documents.",
      );
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadDocuments("");
    // The initial load intentionally ignores later search state changes.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (!readyProviders.some((provider) => provider.id === providerId)) {
      const mock = readyProviders.find(
        (provider) => provider.id === "mock",
      );

      setProviderId(mock?.id ?? readyProviders[0]?.id ?? "");
    }
  }, [readyProviders, providerId]);

  async function uploadDocument(event: React.FormEvent) {
    event.preventDefault();

    if (!file) {
      setError("Choose a text document first.");
      return;
    }

    if (file.size > MAX_DOCUMENT_BYTES) {
      setError("Document exceeds the 1 MB limit.");
      return;
    }

    const body = new FormData();
    body.set("file", file);

    if (title.trim()) {
      body.set("title", title.trim());
    }

    setUploading(true);
    setError("");
    setNotice("");

    try {
      await apiFetch<KnowledgeDocument>("/knowledge/documents", {
        method: "POST",
        body,
      });
      setFile(null);
      setTitle("");
      const input = document.getElementById(
        "knowledge-file",
      ) as HTMLInputElement | null;

      if (input) {
        input.value = "";
      }

      setNotice("Document uploaded.");
      await loadDocuments();
    } catch (uploadError) {
      setError(
        uploadError instanceof Error
          ? uploadError.message
          : "Upload failed.",
      );
    } finally {
      setUploading(false);
    }
  }

  async function deleteDocument(documentId: string) {
    try {
      await apiFetch(`/knowledge/documents/${documentId}`, {
        method: "DELETE",
      });
      setConfirmDelete(null);
      setSelectedDocuments((current) =>
        current.filter((item) => item !== documentId),
      );
      await loadDocuments();
    } catch (deleteError) {
      setError(
        deleteError instanceof Error
          ? deleteError.message
          : "Delete failed.",
      );
    }
  }

  async function askQuestion(event: React.FormEvent) {
    event.preventDefault();

    if (!question.trim()) {
      return;
    }

    setAsking(true);
    setError("");
    setAnswer(null);

    try {
      const data = await apiFetch<KnowledgeAskResponse>("/knowledge/ask", {
        method: "POST",
        body: JSON.stringify({
          question: question.trim(),
          provider_id: providerId,
          document_ids: selectedDocuments,
        }),
      });
      setAnswer(data);
    } catch (askError) {
      setError(
        askError instanceof Error
          ? askError.message
          : "Unable to answer the question.",
      );
    } finally {
      setAsking(false);
    }
  }

  return (
    <AppShell
      title="Knowledge Base"
      subtitle="Upload text documents and ask grounded questions"
    >
      <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_22rem]">
        <div className="space-y-5">
          <section className="rounded-2xl border border-white/[0.07] bg-[#101727] p-5">
            <h2 className="font-semibold">Upload a document</h2>
            <p className="mt-1 text-xs leading-6 text-slate-500">
              UTF-8 .txt, .md, .markdown, or .json files up to 1 MB. Files are
              stored as text, never executed, and are private to your account.
            </p>

            <form
              onSubmit={uploadDocument}
              className="mt-4 grid gap-3 sm:grid-cols-[minmax(0,1fr)_14rem_auto]"
            >
              <input
                id="knowledge-file"
                type="file"
                accept=".txt,.md,.markdown,.json,text/plain,text/markdown,application/json"
                onChange={(event) =>
                  setFile(event.target.files?.[0] ?? null)
                }
                className="rounded-xl border border-white/10 bg-[#0b1020] px-3 py-2 text-xs text-slate-300 file:mr-3 file:rounded-lg file:border-0 file:bg-white/10 file:px-2 file:py-1 file:text-slate-200"
              />
              <input
                type="text"
                value={title}
                onChange={(event) => setTitle(event.target.value)}
                placeholder="Optional title"
                maxLength={200}
                className="rounded-xl border border-white/10 bg-[#0b1020] px-3 py-2 text-sm outline-none focus:border-blue-400"
              />
              <button
                type="submit"
                disabled={uploading}
                className="rounded-xl bg-blue-600 px-4 py-2 text-xs font-semibold text-white transition hover:bg-blue-500 disabled:opacity-40"
              >
                {uploading ? "Uploading..." : "Upload"}
              </button>
            </form>

            {notice && (
              <p className="mt-3 text-xs text-emerald-300">{notice}</p>
            )}
          </section>

          <section className="rounded-2xl border border-white/[0.07] bg-[#101727] p-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h2 className="font-semibold">Your documents</h2>
              <div className="flex gap-2">
                <input
                  type="search"
                  aria-label="Search documents"
                  value={search}
                  onChange={(event) => setSearch(event.target.value)}
                  placeholder="Search documents"
                  className="rounded-lg border border-white/10 bg-[#0b1020] px-3 py-1.5 text-xs outline-none focus:border-blue-400"
                />
                <button
                  type="button"
                  onClick={() => void loadDocuments()}
                  className="rounded-lg border border-white/10 px-3 py-1.5 text-xs text-slate-300 transition hover:bg-white/5"
                >
                  Search
                </button>
              </div>
            </div>

            <p className="mt-3 text-[10px] text-slate-500">
              {selectedDocuments.length} of {MAX_SELECTED_DOCUMENTS} documents
              selected. If none are selected, the most recent documents are
              used.
            </p>

            <div className="mt-4 space-y-2">
              {loading && (
                <p className="text-sm text-slate-500">Loading documents...</p>
              )}

              {!loading && documents.length === 0 && (
                <p className="rounded-xl border border-white/[0.07] bg-white/[0.02] p-4 text-sm text-slate-400">
                  No documents found. Upload one to enable grounded questions.
                </p>
              )}

              {documents.map((document) => {
                const selected = selectedDocuments.includes(document.id);

                return (
                  <div
                    key={document.id}
                    className={`rounded-xl border p-3 transition ${
                      selected
                        ? "border-blue-500/50 bg-blue-500/[0.06]"
                        : "border-white/[0.07] bg-white/[0.02]"
                    }`}
                  >
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <label className="flex min-w-0 items-start gap-3">
                        <input
                          type="checkbox"
                          checked={selected}
                          disabled={
                            !selected &&
                            selectedDocuments.length >=
                              MAX_SELECTED_DOCUMENTS
                          }
                          onChange={() =>
                            setSelectedDocuments((current) =>
                              current.includes(document.id)
                                ? current.filter(
                                    (item) => item !== document.id,
                                  )
                                : current.length >= MAX_SELECTED_DOCUMENTS
                                  ? current
                                  : [...current, document.id],
                            )
                          }
                          className="mt-1 disabled:opacity-40"
                        />
                        <span className="min-w-0">
                          <span className="block truncate text-sm font-medium">
                            {document.title}
                          </span>
                          <span className="mt-0.5 block text-[10px] text-slate-500">
                            {document.filename} ·{" "}
                            {(document.size_bytes / 1024).toFixed(1)} KB
                          </span>
                        </span>
                      </label>

                      {confirmDelete === document.id ? (
                        <div className="flex gap-2">
                          <button
                            type="button"
                            onClick={() => void deleteDocument(document.id)}
                            className="rounded-lg bg-red-600 px-2 py-1 text-[10px] font-semibold"
                          >
                            Confirm
                          </button>
                          <button
                            type="button"
                            onClick={() => setConfirmDelete(null)}
                            className="rounded-lg border border-white/10 px-2 py-1 text-[10px] text-slate-300"
                          >
                            Cancel
                          </button>
                        </div>
                      ) : (
                        <button
                          type="button"
                          onClick={() => setConfirmDelete(document.id)}
                          className="rounded-lg border border-red-400/20 px-2 py-1 text-[10px] text-red-300"
                        >
                          Delete
                        </button>
                      )}
                    </div>

                    <p className="mt-2 line-clamp-2 text-[11px] leading-5 text-slate-500">
                      {document.content_preview}
                    </p>
                  </div>
                );
              })}
            </div>
          </section>
        </div>

        <aside className="space-y-5">
          <section className="rounded-2xl border border-white/[0.07] bg-[#101727] p-5">
            <div className="flex items-center gap-2">
              <Icon name="search" size={18} />
              <h2 className="font-semibold">Ask your documents</h2>
            </div>
            <p className="mt-2 text-xs leading-6 text-slate-500">
              Answers are grounded in the selected documents, or the most
              recent documents when none are selected. Citations show the
              excerpts that were actually retrieved.
            </p>

            <form onSubmit={askQuestion} className="mt-4 space-y-3">
              {providersError && (
                <p role="alert" className="text-xs text-red-300">
                  {providersError}
                </p>
              )}

              <select
                aria-label="Knowledge answer provider"
                value={providerId}
                onChange={(event) => setProviderId(event.target.value)}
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

              <textarea
                aria-label="Question for selected documents"
                value={question}
                onChange={(event) => setQuestion(event.target.value)}
                rows={3}
                maxLength={2000}
                placeholder="What do the selected documents say about...?"
                className="w-full resize-none rounded-xl border border-white/10 bg-[#0b1020] px-3 py-2 text-sm outline-none focus:border-blue-400"
              />

              <button
                type="submit"
                disabled={
                  asking ||
                  !question.trim() ||
                  !providerId ||
                  readyProviders.length === 0 ||
                  providersLoading
                }
                className="w-full rounded-xl bg-blue-600 px-4 py-2 text-xs font-semibold text-white transition hover:bg-blue-500 disabled:opacity-40"
              >
                {asking ? "Retrieving..." : "Ask documents"}
              </button>
            </form>
          </section>

          {answer && (
            <section className="rounded-2xl border border-emerald-400/15 bg-emerald-400/[0.04] p-5">
              <p className="text-[10px] uppercase tracking-wider text-emerald-300">
                Answer · {answer.provider} · {answer.model}
              </p>
              <p className="mt-3 whitespace-pre-wrap break-words text-sm leading-7 text-slate-200">
                {answer.answer}
              </p>

              <div className="mt-4 space-y-2 border-t border-white/10 pt-3">
                <p className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">
                  Citations
                </p>
                {answer.citations.map((citation) => (
                  <div
                    key={citation.document_id}
                    className="rounded-lg border border-white/[0.07] bg-black/10 p-2"
                  >
                    <p className="text-xs font-medium text-slate-200">
                      {citation.title}
                    </p>
                    <p className="mt-1 text-[10px] leading-5 text-slate-500">
                      {citation.snippet}
                    </p>
                  </div>
                ))}
              </div>
            </section>
          )}
        </aside>
      </div>

      {error && (
        <div
          role="alert"
          className="mt-4 rounded-xl border border-red-500/20 bg-red-500/[0.07] p-3 text-sm text-red-300"
        >
          {error}
        </div>
      )}
    </AppShell>
  );
}
