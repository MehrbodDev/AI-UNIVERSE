"use client";

import { AppShell } from "@/components/AppShell";
import { ConversationWorkspace } from "@/components/ConversationWorkspace";

export default function CreativePage() {
  return (
    <AppShell
      title="Creative Studio"
      subtitle="Text-based drafting and ideation"
    >
      <ConversationWorkspace
        module="creative"
        title="New creative session"
        subtitle="Text only: image, audio, and video generation are not configured."
        emptyTitle="Start a creative draft"
        emptyDescription="Draft, edit, and iterate on text-based creative work in saved sessions."
        placeholder="Describe the creative project or paste a draft..."
      />
    </AppShell>
  );
}
