"""Request and response shapes, plus the JSON schema Claude must fill."""
from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field, model_validator


class Framework(str, Enum):
    pytorch = "pytorch"
    numpy = "numpy"
    jax = "jax"
    sklearn = "sklearn"


class Style(str, Enum):
    annotated = "annotated"
    production = "production"
    notebook = "notebook"


class ExtractRequest(BaseModel):
    arxiv_url: str | None = Field(None, description="arXiv URL or bare id")
    raw_text: str | None = Field(None, description="Pasted abstract or algorithm text")
    framework: Framework = Framework.pytorch
    style: Style = Style.annotated
    include_tests: bool = True

    @model_validator(mode="after")
    def one_input(self) -> "ExtractRequest":
        if bool(self.arxiv_url) == bool(self.raw_text):
            raise ValueError("provide exactly one of arxiv_url or raw_text")
        if self.raw_text and len(self.raw_text.strip()) < 80:
            raise ValueError("raw_text is too short to extract an algorithm from")
        return self


class Source(BaseModel):
    """Where the model's context came from. Never inferred — set by the server."""
    kind: str                 # "arxiv" | "pasted_text"
    title: str | None = None
    url: str | None = None
    grounded: bool            # True only when real text was fetched or pasted


class ExtractResponse(BaseModel):
    summary: str
    key_contribution: str
    gotchas: list[str]
    algorithm_steps: list[str]
    filename: str
    code: str
    tests: str | None = None
    source: Source


# Schema handed to the Messages API via output_config.format.
# additionalProperties:false + required is what makes the output reliable.
OUTPUT_SCHEMA: dict = {
    "type": "object",
    "additionalProperties": False,
    "required": [
        "summary", "key_contribution", "gotchas",
        "algorithm_steps", "filename", "code", "tests",
    ],
    "properties": {
        "summary": {
            "type": "string",
            "description": "2-3 sentences, plain English, no jargon the abstract didn't use.",
        },
        "key_contribution": {
            "type": "string",
            "description": "The single thing this paper introduced that did not exist before.",
        },
        "gotchas": {
            "type": "array",
            "items": {"type": "string"},
            "description": (
                "Implementation traps: details the paper states imprecisely, "
                "hyperparameters it omits, or steps commonly got wrong. "
                "If the provided text is too thin to know, say so explicitly."
            ),
        },
        "algorithm_steps": {
            "type": "array",
            "items": {"type": "string"},
            "description": "Numbered steps of the core method, in order.",
        },
        "filename": {"type": "string", "description": "snake_case .py filename"},
        "code": {"type": "string", "description": "Complete runnable module."},
        "tests": {
            "type": "string",
            "description": "pytest file with synthetic cases. Empty string if not requested.",
        },
    },
}
