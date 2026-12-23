# ai-cli

An AI chatbot that lives in your terminal. **$0 to use**, **~20 MB of RAM**, **zero dependencies**.

The model (Gemini, free tier) runs on Google's servers — this script is just a featherweight client, so your RAM stays free for gaming.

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

**2. Free API key** — no card, no billing:
- go to <https://aistudio.google.com/api-keys>
- sign in with any Google account
- "Create API key" → copy it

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

**4. Save your key, then open a NEW terminal:**
```
ai config --key YOUR_KEY
ai hello
```

## Usage

```
ai "explain quicksort in 3 sentences"     one-shot question
ai chat                                   interactive session (or just: ai)
ai models                                 list models
ai config --model gemini-3.5-flash-lite   switch default model
```

Inside a chat session: `/new` clears history, `/model NAME` switches mid-chat, `/exit` leaves. `Ctrl+C` cancels a generation, `Ctrl+C` again exits.

Key is stored in `~/.ai-cli/config.json`. You can also use the `AI_API_KEY` or `GEMINI_API_KEY` environment variable instead of saving it.

## Models

| model | notes |
|---|---|
| `gemini-3.8-flash` | default, fast, free tier |
| `gemini-3.5-flash-lite` | lightest, free tier |
| `gemini-2.0-flash` | older gen, fine for chat |
| `gemini-4-neon` | flagship gen — may need paid tier |
| `gemini-4-carbon` | top reasoning — paid tier only |

## Honest small print

- **Free tier limits**: roughly 10-15 requests/min and a few hundred/day per model. Way more than a human needs; if you ever see a 429 error, just wait a minute.
- **Privacy**: on the free tier Google may use your prompts to improve their products. Don't paste secrets. (Want full privacy? Run local models via [Ollama](https://ollama.com) instead — costs RAM, not money.)
- **Eligibility**: the free tier isn't available in every country; if the free option doesn't appear for you, that's why.

## Troubleshooting

| symptom | fix |
|---|---|
| `ai` is not recognized | re-run `install.ps1`, then open a **new** terminal |
| no Python found | `winget install -e --id Python.Python.3.12`, re-run installer |
| API key rejected | make a new key at the link above, `ai config --key NEW_KEY` |
| rate limited (429) | wait a minute — free tier cap |
| model not found (404) | `ai models` then `ai config --model NAME` |

## License

MIT — do whatever, ship it, sell it, blame yourself.
