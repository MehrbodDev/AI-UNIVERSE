"use client";

import { AppShell } from "@/components/AppShell";
import { ConversationWorkspace } from "@/components/ConversationWorkspace";

export default function ArenaPage() {
  return (
    <AppShell
      title="AI Arena"
      subtitle="Compare independent provider responses"
    >
      <ConversationWorkspace
        module="arena"
        title="New comparison"
        subtitle="The same prompt is sent to multiple providers. Rankings are never invented."
        emptyTitle="Run a side-by-side comparison"
        emptyDescription="Choose the available providers and send one prompt. Timing and token usage are shown only when actually measured."
        placeholder="Prompt every selected provider with the same message..."
        minProviders={2}
      />
    </AppShell>
  );
}
