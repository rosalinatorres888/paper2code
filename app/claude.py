"""The Claude call. Runs server-side; the key never reaches the browser."""
from __future__ import annotations

import json

import anthropic

from .config import Settings
from .schema import ExtractRequest, Framework, OUTPUT_SCHEMA, Style

FRAMEWORK_IDIOM = {
    Framework.pytorch: "PyTorch: nn.Module subclasses, explicit tensor shapes in comments, no training loop unless the method requires one.",
    Framework.numpy: "NumPy/SciPy only: no autograd, write gradients by hand where the method needs them, vectorize over loops.",
    Framework.jax: "JAX: pure functions, jit-compatible, explicit PRNGKey threading, no in-place mutation.",
    Framework.sklearn: "scikit-learn: BaseEstimator + the fit/transform/predict contract, validate inputs with check_array.",
}

STYLE_IDIOM = {
    Style.annotated: "Comment every non-obvious line, citing the paper's section or equation number where the step comes from.",
    Style.production: "Clean and typed. Docstrings, no tutorial commentary, raise on invalid input.",
    Style.notebook: "Linear and cell-friendly, with a worked example on synthetic data at the bottom.",
}

SYSTEM = """You turn machine-learning papers into working code.

Two rules govern everything you produce:

1. Implement only what the provided text supports. If the text is an abstract, \
you have the method's shape but not its hyperparameters — say so in `gotchas` \
rather than inventing values that look plausible.

2. Never present recalled knowledge as if it came from the provided text. If \
you know the paper independently and that knowledge goes beyond what was \
provided, mark it in `gotchas` as unverified against the supplied text.

Code must run. Prefer a correct core method with honest limitations over a \
complete-looking implementation with invented details."""


def _prompt(req: ExtractRequest, context: str, grounded: bool) -> str:
    provenance = (
        "The text below was fetched from the arXiv API — it is the real abstract."
        if grounded
        else "The text below was pasted by the user."
    )
    tests = (
        "Include a pytest file with synthetic test cases that would fail if the "
        "method were implemented incorrectly — not just shape assertions."
        if req.include_tests
        else "Set `tests` to an empty string."
    )
    return (
        f"{provenance}\n\n"
        f"<paper>\n{context}\n</paper>\n\n"
        f"Framework — {FRAMEWORK_IDIOM[req.framework]}\n"
        f"Style — {STYLE_IDIOM[req.style]}\n"
        f"{tests}\n\n"
        "Extract the core algorithm and implement it."
    )


async def extract(req: ExtractRequest, context: str, grounded: bool,
                  settings: Settings) -> dict:
    """Call the Messages API and return the validated JSON object."""
    client = anthropic.AsyncAnthropic(api_key=settings.anthropic_api_key)

    # Streaming: generated code plus tests routinely exceeds the non-streaming
    # ceiling, and a truncated module is worse than a slow one.
    async with client.messages.stream(
        model=settings.claude_model,
        max_tokens=64000,
        system=SYSTEM,
        thinking={"type": "adaptive"},
        output_config={
            "effort": settings.claude_effort,
            "format": {"type": "json_schema", "schema": OUTPUT_SCHEMA},
        },
        messages=[{"role": "user", "content": _prompt(req, context, grounded)}],
    ) as stream:
        message = await stream.get_final_message()

    if message.stop_reason == "refusal":
        detail = getattr(message.stop_details, "explanation", "") or ""
        raise RuntimeError(f"The model declined this request. {detail}".strip())

    text = "".join(b.text for b in message.content if b.type == "text")
    if not text.strip():
        raise RuntimeError("The model returned no text content.")
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Model output was not valid JSON: {exc}") from exc
