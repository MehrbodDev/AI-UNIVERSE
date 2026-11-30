"use client";

import { AppShell } from "@/components/AppShell";
import { ConversationWorkspace } from "@/components/ConversationWorkspace";

export default function CodeStudioPage() {
  return (
    <AppShell
      title="Code Studio"
      subtitle="Code explanations and reviews without server execution"
    >
      <ConversationWorkspace
        module="code"
        title="New code session"
        subtitle="AI UNIVERSE does not execute user code on the server."
        emptyTitle="Review or explain code"
        emptyDescription="Paste snippets for explanations, review requests, or debugging help. Share outputs yourself; the platform never runs code."
        placeholder="Paste code or describe the programming task..."
      />
    </AppShell>
  );
}
