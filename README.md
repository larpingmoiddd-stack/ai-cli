# ai-cli

An AI chatbot that lives in your terminal. **$0 to use**, **~20 MB of RAM**, **zero dependencies**.

Two free providers, one command: **Gemini** (Google, default) and **Groq** (insanely fast Llama/Qwen/GPT-OSS). Switch anytime, both keys can live side by side.

The model runs in the cloud — this script is just a featherweight client, so your RAM stays free for gaming.

## Why

| | RAM | Cost |
|---|---|---|
| AI chat in a browser tab | 300-500 MB+ | data + eyeballs on ads |
| this | ~20 MB (one Python process) | $0 |

## Setup (Windows, 5 minutes)

**1. Python** (skip if you have it — check with `py --version`):
```
winget install -e --id Python.Python.3.12
```
...or grab it from [python.org](https://www.python.org/downloads/) and check "Add python.exe to PATH" during install.

**2. Free API key(s)** — no card, no billing:
- Gemini (default): <https://aistudio.google.com/api-keys> → "Create API key" → copy
- Groq (optional, recommended too): <https://console.groq.com/keys> → sign up with email/Google → "Create API Key" → copy

**3. Install — pick one:**

No git? One command in PowerShell (downloads to `%LOCALAPPDATA%\ai-cli`, adds itself to PATH):
```powershell
irm https://raw.githubusercontent.com/larpingmoiddd-stack/ai-cli/main/install.ps1 | iex
```

Or the classic way:
```powershell
git clone https://github.com/larpingmoiddd-stack/ai-cli.git   # or: Code button -> Download ZIP
cd ai-cli
powershell -ExecutionPolicy Bypass -File .\install.ps1
```

**4. Save your key(s), then open a NEW terminal:**
```
ai config --key GEMINI_KEY
ai config --provider groq --key GROQ_KEY   (optional - second provider)
ai hello
```

## Usage

```
ai "explain quicksort in 3 sentences"     one-shot question
ai chat                                   interactive session (or just: ai)
ai models                                 list models for current provider
ai config --provider groq                 switch default provider (persists)
ai --provider groq "question"             one-shot on groq (session only)
ai config --model llama-3.3-70b-versatile switch default model
```

Inside a chat session: `/new` clears history, `/model NAME` switches model, `/provider NAME` jumps providers mid-chat, `/exit` leaves. `Ctrl+C` cancels a generation, `Ctrl+C` again exits.

Keys are stored per-provider in `~/.ai-cli/config.json`. Environment variables also work: `AI_API_KEY` / `GEMINI_API_KEY` for Gemini, `GROQ_API_KEY` for Groq.

## Models

**Gemini** (default provider)

| model | notes |
|---|---|
| `gemini-3.8-flash` | default, fast, free tier |
| `gemini-3.5-flash-lite` | lightest, free tier |
| `gemini-2.0-flash` | older gen, fine for chat |
| `gemini-4-neon` | flagship gen — may need paid tier |
| `gemini-4-carbon` | top reasoning — paid tier only |

**Groq** (switch with `ai config --provider groq`)

| model | notes |
|---|---|
| `openai/gpt-oss-20b` | default, fast, 131k context, tools |
| `openai/gpt-oss-120b` | smartest, 120b open-weight |
| `qwen/qwen3.8-27b` | accepts images + text, reasoning |
| `allam-2-7b` | arabic-focused (SDAIA) |
| `openai/gpt-oss-safeguard-20b` | safety classifier — not for chat |

Groq retired the old llama chat models in late 2026 — ai-cli auto-migrates saved configs to the current lineup.

## Honest small print

- **Gemini free tier limits**: roughly 10-15 requests/min and a few hundred/day per model. Way more than a human needs; if you ever see a 429 error, just wait a minute.
- **Groq free tier limits**: no card, no trial clock — but model-specific caps that were tightened in late 2026 (roughly 100-1,000 requests/day per model, ~30/min). Fine for a human in a terminal; cached prompts don't count against limits.
- **Privacy**: on free tiers, providers may use your prompts to improve their products. Don't paste secrets. (Want full privacy? Run local models via [Ollama](https://ollama.com) instead — costs RAM, not money.)
- **Eligibility**: free tiers aren't available in every country; if the free option doesn't appear for you, that's why.

## Troubleshooting

| symptom | fix |
|---|---|
| `ai` is not recognized | re-run `install.ps1`, then open a **new** terminal |
| no Python found | `winget install -e --id Python.Python.3.12`, re-run installer |
| API key rejected | run `ai doctor` — it checks key format/length and tests the key against the live API, showing the raw server response |
| key rejected (401/403) on groq, server reply is **JSON** | `Invalid API Key` = the key really is bad: new key via **COPY button**, then `ai config --key THE_NEW_KEY`. JSON just says `Forbidden` = firewall/VPN/IP block (row below), key is fine |
| 403 with an **HTML page** / `error code: 1020` / Cloudflare text | NOT a key problem — Cloudflare blocked you before the API saw your key. Turn off any VPN/proxy, try a phone hotspot, or hop providers: `ai config --provider gemini --key YOUR_GEMINI_KEY` (Gemini serves more countries) |
| rate limited (429) | wait a minute — free tier cap (groq caps are stricter) |
| model not found (404) | `ai models` then `ai config --model NAME` — models are provider-specific |
| want a clean reinstall | uninstall then install: `irm https://raw.githubusercontent.com/larpingmoiddd-stack/ai-cli/main/uninstall.ps1 \| iex` → `irm https://raw.githubusercontent.com/larpingmoiddd-stack/ai-cli/main/install.ps1 \| iex` (keys survive by default) |

Tip: re-running the install one-liner alone also updates the files in place (it re-downloads everything) — the uninstaller is for a truly clean slate.

## License

MIT — do whatever, ship it, sell it, blame yourself.
