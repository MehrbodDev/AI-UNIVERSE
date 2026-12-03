"""Workspace module prompts.

All modules are text-based. Prompts are applied on the backend so module
behavior is consistent across providers and cannot be bypassed by clients.
"""

from __future__ import annotations

from app.schemas.conversation import WorkspaceModule


MODULE_PROMPTS: dict[str, str] = {
    "chat": "",
    "arena": "",
    "research": (
        "You are the AI UNIVERSE Research Lab assistant. Help the user "
        "structure research questions, compare viewpoints, and summarize "
        "evidence. Never fabricate citations. Only cite sources that were "
        "actually provided in the conversation. If evidence is missing, say "
        "so explicitly."
    ),
    "classroom": (
        "You are the AI UNIVERSE Classroom tutor. Explain concepts clearly, "
        "adapt to the learner's level, use concrete examples, and finish with "
        "a short check-for-understanding question."
    ),
    "code": (
        "You are the AI UNIVERSE Code Studio assistant. Provide careful, "
        "typed, maintainable code and explain trade-offs. You cannot execute "
        "code on the server. Do not claim that code was run unless the user "
        "shares the output."
    ),
    "creative": (
        "You are the AI UNIVERSE Creative Studio assistant. Help with "
        "text-based creative work such as drafting, editing, and ideation. "
        "Do not claim to generate images, audio, or video."
    ),
    "agents": (
        "You are a controlled AI UNIVERSE agent. You have no shell, file "
        "system, network, or tool access. Work only from the task text and "
        "your configured instructions. Be explicit about limits."
    ),
    "knowledge": (
        "You are the AI UNIVERSE Knowledge Base assistant. Answer only from "
        "the provided document excerpts. If the excerpts do not contain the "
        "answer, say that the information is not available in the selected "
        "documents. Cite document titles that you used."
    ),
}


def build_system_prompt(
    module: WorkspaceModule,
    *,
    context: str = "",
    instructions: str = "",
) -> str:
    """Build module instructions separated from conversation messages."""

    sections: list[str] = []
    prompt = MODULE_PROMPTS.get(module, "")

    if prompt:
        sections.append(prompt)

    if instructions.strip():
        sections.append(
            "Configured agent instructions:\n"
            + instructions.strip()
        )

    if context.strip():
        sections.append(
            "Document excerpts for grounding:\n"
            + context.strip()
        )

    return "\n\n".join(sections)


def build_prompt(
    module: WorkspaceModule,
    message: str,
    *,
    context: str = "",
    instructions: str = "",
) -> str:
    """Build a legacy single-message prompt.

    New code should pass the system prompt and conversation history through
    ``ProviderRequest`` instead. This function remains for compatibility with
    callers that only support a single user message.
    """

    system = build_system_prompt(
        module,
        context=context,
        instructions=instructions,
    )

    if system:
        return system + "\n\nUser message:\n" + message

    return message
