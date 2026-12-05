"use client";

import { AppShell } from "@/components/AppShell";
import { ConversationWorkspace } from "@/components/ConversationWorkspace";

export default function ChatPage() {
  return (
    <AppShell
      title="AI Chat"
      subtitle="Persistent multi-provider conversations"
    >
      <ConversationWorkspace
        module="chat"
        title="New chat"
        subtitle="Every provider response is independent and saved to your account."
        emptyTitle="Start a multi-provider conversation"
        emptyDescription="Select the available providers, write a message, and compare their independent answers side by side."
        placeholder="Message AI UNIVERSE..."
        minProviders={2}
      />
    </AppShell>
  );
}
