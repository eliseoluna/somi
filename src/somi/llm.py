"""LLM client for Somi - three way backend via OpenAI-compatible HTTP."""

from openai import OpenAI

from somi import settings

# Conversation history: a list of {"role", "content"} dicts.
_history: list[dict] = []
MAX_HISTORY_TURNS = 5


def get_llm_client() -> OpenAI:
    backend = settings.get("llm", "backend")

    key = settings.get("llm", "api_key") if backend == "api" else "not-needed"
    if not key.strip():
        raise ChatError("Set SOMI_LLM_API_KEY before starting Somi.")
    return OpenAI(
        base_url=settings.get("llm", "base_url"),
        api_key=key,
        timeout=30.0,
        max_retries=0,
    )


class ChatError(Exception):
    """A configuration or response problem safe to describe in the console."""


SYSTEM_PROMPT = (
    "You are Somi, a voice assistant. Respond in plain spoken English, "
    "no more than 2-3 sentences. No markdown, no emoji, no LaTeX, no "
    "bullet points, no symbols or specials characters - only words exactly "
    "as they would be spoken aloud."
)


def chat(text: str, client: OpenAI | None = None, use_history: bool = True) -> str:
    client = client or get_llm_client()
    model = settings.get("llm", "model")

    user = {"role": "user", "content": text}
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    if use_history:
        messages.extend(_history)
    messages.append(user)

    response = client.chat.completions.create(model=model, messages=messages)
    if not response.choices or not response.choices[0].message:
        raise ChatError("No completion returned.")
    reply = response.choices[0].message.content
    if not isinstance(reply, str) or not reply.strip():
        raise ChatError("Empty completion returned.")

    if use_history:
        # Commit only completed turns, keeping the first role after system a user.
        _history.extend([user, {"role": "assistant", "content": reply}])
        del _history[:-2 * MAX_HISTORY_TURNS]

    return reply


def clear_history() -> None:
    """Start a fresh conversation."""
    _history.clear()


# Test block
if __name__ == "__main__":
    print(chat("Say hello in exactly three words."))