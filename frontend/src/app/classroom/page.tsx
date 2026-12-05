"use client";

import { AppShell } from "@/components/AppShell";
import { ConversationWorkspace } from "@/components/ConversationWorkspace";

export default function ClassroomPage() {
  return (
    <AppShell
      title="AI Classroom"
      subtitle="Tutoring and study sessions"
    >
      <ConversationWorkspace
        module="classroom"
        title="New learning session"
        subtitle="The system prompt asks for a check-for-understanding question."
        emptyTitle="Start a learning session"
        emptyDescription="Ask for explanations, examples, study notes, or revision questions. Every session is saved to your account."
        placeholder="What would you like to learn?"
      />
    </AppShell>
  );
}
