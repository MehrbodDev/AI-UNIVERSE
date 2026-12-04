"use client";

import { AppShell } from "@/components/AppShell";
import { ConversationWorkspace } from "@/components/ConversationWorkspace";

export default function ResearchPage() {
  return (
    <AppShell
      title="Research Lab"
      subtitle="Structured research sessions with source honesty"
    >
      <ConversationWorkspace
        module="research"
        title="New research session"
        subtitle="The system prompt instructs the model to avoid fabricated citations."
        emptyTitle="Explore a research question"
        emptyDescription="Organize questions, compare viewpoints, and save sessions. Use the Knowledge Base for document-grounded answers."
        placeholder="Describe the research question..."
      />
    </AppShell>
  );
}
