# paper2code

Paste an arXiv link, get a runnable implementation of the paper's core method.

The point of this backend is that **the API key never reaches the browser** —
and that the model is grounded in the paper's *actual* abstract rather than its
memory of it.

## Why a backend at all

The browser-only version couldn't work, and CORS was the symptom, not the
disease. Even with CORS wide open, any key shipped to client JavaScript is
readable by every visitor — view-source, devtools, or the network tab. There is
no way to hold a secret in a browser.

So the browser talks to this server, and only this server talks to Anthropic.

```
browser ──POST /api/extract──▶ FastAPI ──▶ arXiv API   (real abstract)
                                       └─▶ Anthropic  (key from .env)
```

## The second fix: grounding

The original version handed Claude the URL as a *string* and let it reason from
what it remembered of the paper. That works for Attention Is All You Need and
silently confabulates for anything published after training, or anything
obscure — and the output looks identical either way.

`app/arxiv.py` fetches the real abstract from the arXiv API first. Every
response carries a `source` object saying what the model actually saw, and the
system prompt requires unverified recall to be flagged in `gotchas`.

## Setup

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env        # then EDIT it — put your real key in
python3 run.py --reload
```

Open http://localhost:8000.

Use `run.py`, not `uvicorn` directly. It validates your key **before** binding
the port. uvicorn binds first and runs startup checks second, so a bad key
crashes the worker after the socket is taken — and under `--reload` the parent
survives holding it. Your next attempt then fails with `[Errno 48] Address
already in use`, an error that says nothing about the key that actually caused
it. `run.py` refuses earlier, so that state is unreachable.

`python3 -m uvicorn app.main:app` still works if you prefer it; you just get
the worse failure mode.

## About the key

Use a **workspace** key (`sk-ant-api03-…`) scoped to this project.

`app/config.py` refuses to start if you hand it an admin key (`sk-ant-admin…`).
Admin keys manage your *organization* — they can create and revoke API keys —
so a leaked one is far worse than a leaked usage key, and nothing here needs
that authority.

`.env` is gitignored; `.env.example` is not. Verify before your first commit:

```bash
git check-ignore -v .env    # should print the matching .gitignore rule
```

## Tests

```bash
pytest -q     # 27 tests, no network, no token spend
```

They cover arXiv id parsing across every URL form, each credential failure mode
as a *distinct* message, the "exactly one input" rule, the pre-bind port check,
and that `/health` reports a key is configured without echoing any part of it.

One test asserts a malformed key is never echoed back in full — an error message
is a place secrets leak.

## API

`POST /api/extract`

```json
{
  "arxiv_url": "https://arxiv.org/abs/1706.03762",
  "raw_text": null,
  "framework": "pytorch",
  "style": "annotated",
  "include_tests": true
}
```

Exactly one of `arxiv_url` or `raw_text`. Returns `summary`,
`key_contribution`, `gotchas[]`, `algorithm_steps[]`, `filename`, `code`,
`tests`, and `source`.

`GET /health` — status and configured model. Never returns key material.

## Model configuration

`claude-opus-5` with adaptive thinking and `effort: xhigh`, streaming, and a
JSON schema on `output_config.format` so the response shape is guaranteed
rather than parsed out of prose. Streaming is not optional here — a module plus
its test file routinely exceeds the non-streaming ceiling, and a truncated
implementation is worse than a slow one.

Override with `CLAUDE_MODEL` and `CLAUDE_EFFORT` in `.env`.

## When it will not start

`run.py` names the specific problem instead of a generic failure:

| What is wrong | What you get |
|---|---|
| No `.env` at all | tells you to copy `.env.example` |
| `.env` exists, key still `REPLACE_ME` | says the placeholder is still there, quotes the line |
| `ANTHROPIC_API_KEY=` empty | says empty, not "missing file" |
| Admin key (`sk-ant-admin…`) | refuses, and explains why that key is worse to leak |
| Truncated or quoted key | reports the length and prefix, never the value |
| Port already taken | gives the `lsof` line, the `pkill` line, and a different port |

## Limits

- Abstract only. Full-text PDF parsing would give the model the actual
  equations and hyperparameters; right now `gotchas` is where the model is
  supposed to admit what the abstract didn't tell it.
- No rate limiting. Add some before exposing this beyond localhost — the
  backend spends your tokens on behalf of whoever can reach it.
- CORS is an explicit allow-list from `ALLOWED_ORIGINS`, never `*`.
