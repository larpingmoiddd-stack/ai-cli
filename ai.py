#!/usr/bin/env python3
"""
ai - chat with AI from your terminal. $0, ~20 MB RAM, zero dependencies.

Two free providers, one command:
  gemini   Google Gemini free tier    (default)
  groq     Groq free tier, blazing fast Llama/Qwen/GPT-OSS models

The model runs in the cloud; this script is just a thin client.

Usage:
  ai "question"               one-shot answer
  ai chat                     interactive session (plain `ai` also works)
  ai config                   show saved settings
  ai config --key KEY         save API key for the current provider
  ai config --provider P      switch provider (gemini | groq), persists
  ai config --model M         set default model
  ai --provider groq "q"      one-shot on a specific provider (session only)
  ai --model NAME "q"         one-shot on a specific model (session only)
  ai models                   list models for the current provider
  ai doctor                   diagnose keys: format + live API check

Free keys:
  gemini: https://aistudio.google.com/api-keys
  groq:   https://console.groq.com/keys
"""

import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

CONFIG_DIR = Path.home() / ".ai-cli"
CONFIG_FILE = CONFIG_DIR / "config.json"

PROVIDERS = {
    "gemini": {
        "url": "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
        "key_url": "https://aistudio.google.com/api-keys",
        "env": ("AI_API_KEY", "GEMINI_API_KEY"),
        "default_model": "gemini-3.8-flash",
        "models": {
            "gemini-3.8-flash": "fast, current default, free tier",
            "gemini-3.5-flash-lite": "lightest/cheapest, free tier",
            "gemini-2.0-flash": "older generation, still fine",
            "gemini-4-neon": "new flagship gen (may require paid tier)",
            "gemini-4-carbon": "top reasoning model (paid tier only)",
        },
    },
    "groq": {
        "url": "https://api.groq.com/openai/v1/chat/completions",
        "key_url": "https://console.groq.com/keys",
        "env": ("GROQ_API_KEY",),
        "default_model": "openai/gpt-oss-20b",
        "models": {
            "openai/gpt-oss-20b": "default workhorse, fast, 131k context, tools",
            "openai/gpt-oss-120b": "smartest, 120b open-weight",
            "qwen/qwen3.8-27b": "multimodal - accepts images + text, reasoning",
            "allam-2-7b": "arabic-focused (SDAIA)",
            "openai/gpt-oss-safeguard-20b": "safety classifier - not for chat",
        },
    },
}

DEFAULT_PROVIDER = "gemini"
DEFAULT_MODEL = PROVIDERS[DEFAULT_PROVIDER]["default_model"]

# groq retired these in late 2026; auto-migrate saved configs to current models
DEPRECATED_MODELS = {
    "llama-3.1-8b-instant": "openai/gpt-oss-20b",
    "llama-3.3-70b-versatile": "openai/gpt-oss-120b",
    "meta-llama/llama-4-scout-17b-16e-instruct": "openai/gpt-oss-120b",
}

DEFAULT_SYSTEM = (
    "You are a concise, direct terminal assistant. Prefer short answers. "
    "Put code in fenced code blocks. Plain text over heavy formatting."
)


# ---------------------------------------------------------------- colors ----
class C:
    RESET = "\033[0m"
    BOLD = "\033[1m"
    DIM = "\033[2m"
    RED = "\033[31m"
    GREEN = "\033[32m"
    CYAN = "\033[36m"
    YELLOW = "\033[33m"


def _color_ok():
    return bool(sys.stdout.isatty() and not os.environ.get("NO_COLOR"))


def _enable_windows_vt():
    if os.name == "nt":
        try:
            import ctypes

            k = ctypes.windll.kernel32
            h = k.GetStdHandle(-11)
            mode = ctypes.c_uint32()
            if k.GetConsoleMode(h, ctypes.byref(mode)):
                k.SetConsoleMode(h, mode.value | 0x0004)
        except Exception:
            pass


def paint(text, *codes):
    if not _color_ok():
        return text
    return "".join(codes) + text + C.RESET


def ok(text):
    return paint(text, C.GREEN)


def err(text):
    return paint(text, C.RED)


def hint(text):
    return paint(text, C.DIM)


# ---------------------------------------------------------------- config ----
def load_config():
    if CONFIG_FILE.exists():
        try:
            cfg = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        except Exception:
            return {}
        # groq retired the llama lineup in late 2026 - migrate saved configs
        if cfg.get("provider") == "groq" and cfg.get("model") in DEPRECATED_MODELS:
            new = DEPRECATED_MODELS[cfg["model"]]
            print(
                "note: default model {} was retired by groq - switched to {}".format(
                    cfg["model"], new
                ),
                file=sys.stderr,
            )
            cfg["model"] = new
            save_config(cfg)
        return cfg
    return {}


def save_config(cfg):
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG_FILE.write_text(
        json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    try:
        os.chmod(CONFIG_FILE, 0o600)
    except Exception:
        pass


def get_provider(cfg):
    return cfg.get("provider") if cfg.get("provider") in PROVIDERS else DEFAULT_PROVIDER


def get_api_key(cfg, provider=None):
    provider = provider or get_provider(cfg)
    for var in PROVIDERS[provider]["env"]:
        if os.environ.get(var):
            return os.environ[var]
    keys = cfg.get("keys") or {}
    if keys.get(provider):
        return keys[provider]
    if provider == "gemini":
        return cfg.get("api_key")  # pre-multihoming layout
    return None


def need_key(cfg, provider=None):
    provider = provider or get_provider(cfg)
    key = get_api_key(cfg, provider)
    if not key:
        print(err("no {} API key saved.".format(provider)))
        print()
        print("  1. grab a free one at:  " + paint(PROVIDERS[provider]["key_url"], C.CYAN))
        print("  2. then run:")
        if provider != get_provider(cfg):
            print("        " + paint("ai config --provider " + provider, C.BOLD))
        print("        " + paint("ai config --key YOUR_KEY", C.BOLD))
        print()
        print(hint("(no card, no billing - free tiers are genuinely free)"))
        sys.exit(1)
    return key


# ------------------------------------------------------------------ chat ----
class ApiError(Exception):
    pass


def stream_chat(messages, model, provider, api_key):
    """Yield text deltas from a streaming chat completion."""
    body = json.dumps(
        {
            "model": model,
            "messages": messages,
            "stream": True,
            "temperature": 0.7,
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        PROVIDERS[provider]["url"],
        data=body,
        headers={
            "Authorization": "Bearer " + api_key,
            "Content-Type": "application/json",
            "Accept": "text/event-stream",
        },
        method="POST",
    )
    try:
        resp = urllib.request.urlopen(req, timeout=300)
    except urllib.error.HTTPError as e:
        detail = ""
        try:
            detail = e.read().decode("utf-8", "replace")
        except Exception:
            pass
        raise ApiError(describe_http_error(e.code, detail, provider))
    except urllib.error.URLError as e:
        raise ApiError(
            "can't reach {} ({})\n".format(provider, e.reason)
            + "check your internet / VPN / firewall and try again"
        )

    with resp:
        for raw in resp:
            line = raw.decode("utf-8", "replace").strip()
            if not line or not line.startswith("data:"):
                continue
            payload = line[len("data:"):].strip()
            if payload == "[DONE]":
                break
            try:
                chunk = json.loads(payload)
            except ValueError:
                continue
            choices = chunk.get("choices") or []
            if not choices:
                continue
            delta = (choices[0] or {}).get("delta") or {}
            piece = delta.get("content")
            if piece:
                yield piece


def models_url(provider):
    return PROVIDERS[provider]["url"].rsplit("/chat/", 1)[0] + "/models"


def describe_http_error(code, detail, provider):
    # The real APIs answer in JSON. An HTML body means a web firewall
    # (Cloudflare) blocked the request before the key was ever checked.
    if detail.lstrip().startswith("<"):
        return (
            "blocked before reaching {} (HTTP {} - got a web block page, not an API error).\n".format(provider, code)
            + "your key was never checked - this is a network-level block.\n"
            + "usual causes: VPN/proxy running, country not served by {}, or a school/work network filter.\n".format(provider)
            + "try: 1) turn off any VPN/proxy and retry   2) test from a phone hotspot\n"
            + "     3) sanity check in PowerShell:\n"
            + "          curl.exe -s {} -H \"Authorization: Bearer YOUR_KEY\"\n".format(models_url(provider))
            + "        JSON comes back = key is fine (retry, or new key at " + PROVIDERS[provider]["key_url"] + ")\n"
            + "        HTML / 'error code: 1020' = {} is blocking your network\n".format(provider)
            + "     4) or hop providers:  ai config --provider gemini --key YOUR_GEMINI_KEY"
        )
    snippet = ""
    try:
        parsed = json.loads(detail)
        if isinstance(parsed, list):
            parsed = parsed[0] if parsed else {}
        err_obj = parsed.get("error", {})
        if isinstance(err_obj, dict):
            snippet = err_obj.get("message", "")[:300]
        else:
            snippet = str(err_obj)[:300]
    except Exception:
        snippet = detail[:300]
    key_hint = "get a fresh one at " + PROVIDERS[provider]["key_url"] + " then: ai config --key NEW_KEY"
    if code in (400, 401, 403) and "api key" in snippet.lower():
        return "API key rejected.\nserver said: {}\n{}".format(snippet, key_hint)
    if code == 403 and snippet.strip().lower() == "forbidden":
        return (
            "403 Forbidden - {} refused the request at the firewall/permission level (your key's format was fine).\n".format(provider)
            + "common cause: VPN/proxy or datacenter IP blocked by their front door - the key was never judged.\n"
            + "fix: turn off any VPN/proxy and retry, or test from a phone hotspot.\n"
            + "still stuck? run 'ai doctor' or hop providers:\n"
            + "     ai config --provider gemini --key YOUR_GEMINI_KEY"
        )
    if code in (401, 403):
        return (
            "API key rejected ({}).\n".format(code)
            + ("server said: {}\n".format(snippet) if snippet else "")
            + "run 'ai doctor' to check the key, or " + key_hint
        )
    if code == 404:
        return "model not found on {}.\ntry another:  ai models\nthen switch:  ai config --model NAME".format(provider)
    if code == 429:
        return (
            "rate limited (429) - free tier cap.\n"
            "wait ~1 minute (or until tomorrow for daily caps) and retry"
        )
    return "API error {}:\n{}".format(code, snippet or "no detail returned")


def ask(cfg, messages, model=None, provider=None, show_thinking=True):
    """Send messages, print the streamed reply, return the full text."""
    provider = provider or get_provider(cfg)
    if not model:
        if provider == get_provider(cfg):
            model = cfg.get("model") or PROVIDERS[provider]["default_model"]
        else:
            model = PROVIDERS[provider]["default_model"]
    api_key = get_api_key(cfg, provider)
    if not api_key:
        need_key(cfg, provider)
    if show_thinking and sys.stdout.isatty():
        sys.stdout.write(hint("thinking...\r"))
        sys.stdout.flush()
    chunks = []
    first = True
    try:
        for piece in stream_chat(messages, model, provider, api_key):
            if first:
                sys.stdout.write("\033[K")
                first = False
            sys.stdout.write(piece)
            sys.stdout.flush()
            chunks.append(piece)
    except ApiError as e:
        sys.stdout.write("\033[K\n")
        print(err(str(e)))
        return None
    except KeyboardInterrupt:
        sys.stdout.write("\033[K\n" + hint("(stopped)\n"))
        return None
    if first:
        sys.stdout.write("\033[K")
    sys.stdout.write("\n")
    return "".join(chunks)


# ------------------------------------------------------------------ repl ----
def repl(cfg, model=None, provider=None):
    provider = provider or get_provider(cfg)
    if not model:
        if provider == get_provider(cfg):
            model = cfg.get("model") or PROVIDERS[provider]["default_model"]
        else:
            model = PROVIDERS[provider]["default_model"]
    need_key(cfg, provider)
    print(
        paint("ai", C.BOLD) + ok(" ready")
        + "  provider: " + paint(provider, C.YELLOW)
        + "  model: " + paint(model, C.CYAN)
    )
    print(hint("slash commands: /help /new /model NAME /provider NAME /exit    (Ctrl+C also exits)"))
    print()
    history = [{"role": "system", "content": cfg.get("system", DEFAULT_SYSTEM)}]
    while True:
        try:
            line = input(paint("you> ", C.GREEN))
        except (EOFError, KeyboardInterrupt):
            print()
            break
        text = line.strip()
        if not text:
            continue
        if text.startswith("/"):
            low = text.lower()
            if low in ("/exit", "/quit", "/q"):
                break
            if low == "/help":
                print(hint("/new - clear history   /model NAME - switch model"))
                print(hint("/provider NAME - switch provider   /exit - leave"))
                continue
            if low == "/new":
                history = [history[0]]
                print(hint("history cleared"))
                continue
            if low.startswith("/model"):
                parts = text.split()
                if len(parts) < 2:
                    print(hint("current: " + model + "  (try: /model openai/gpt-oss-120b)"))
                    continue
                model = parts[1]
                print(hint("model switched to " + model))
                continue
            if low.startswith("/provider"):
                parts = text.split()
                if len(parts) < 2:
                    print(hint("current: " + provider + "  (try: /provider groq)"))
                    continue
                if parts[1] not in PROVIDERS:
                    print(err("unknown provider - known: " + ", ".join(PROVIDERS)))
                    continue
                provider = parts[1]
                model = PROVIDERS[provider]["default_model"]
                print(hint("provider switched to " + provider + "  (model: " + model + ")"))
                continue
            print(hint("unknown command - /help for list"))
            continue
        history.append({"role": "user", "content": text})
        print(paint("ai> ", C.BOLD), end="", flush=True)
        reply = ask(cfg, history, model=model, provider=provider, show_thinking=False)
        if reply:
            history.append({"role": "assistant", "content": reply})


# ------------------------------------------------------------------- cli ----
def key_format_problem(provider, key):
    """Return a human warning if the key looks wrong, else None."""
    k = key.strip()
    if provider == "groq":
        if not k.startswith("gsk_"):
            return "groq keys start with 'gsk_' - this one doesn't"
        if any(c.isspace() for c in k):
            return "key contains whitespace - re-copy it"
        if len(k) < 50:
            return "groq keys are ~56 chars, this one is {} - copy likely got truncated".format(len(k))
    if provider == "gemini":
        if not k.startswith("AIza"):
            return "gemini keys start with 'AIza' - this one doesn't"
        if any(c.isspace() for c in k):
            return "key contains whitespace - re-copy it"
        if len(k) < 30:
            return "gemini keys are ~39 chars, this one is {} - copy likely got truncated".format(len(k))
    return None


def cmd_doctor():
    """Check config, key formats, and do a live API test per provider."""
    cfg = load_config()
    print(paint("ai doctor", C.BOLD))
    print("  config : {} ({})".format(CONFIG_FILE, "exists" if CONFIG_FILE.exists() else "missing"))
    for pname, pinfo in PROVIDERS.items():
        print()
        print(paint("[" + pname + "]", C.BOLD))
        key = get_api_key(cfg, pname)
        if not key:
            print("  key    : (none)" + hint("  - free: " + pinfo["key_url"]))
            continue
        print("  key    : {}...{}  ({} chars)".format(key[:6], key[-4:], len(key)))
        problem = key_format_problem(pname, key)
        if problem:
            print("  format : " + err(problem))
        else:
            print("  format : " + ok("looks right"))
        # live check against the provider's model list endpoint
        url = models_url(pname)
        req = urllib.request.Request(url, headers={"Authorization": "Bearer " + key})
        try:
            resp = urllib.request.urlopen(req, timeout=30)
            body = resp.read().decode("utf-8", "replace")
            n = body.count('"id"')
            print("  api    : " + ok("HTTP {} - key accepted, {} models visible".format(resp.status, n)))
        except urllib.error.HTTPError as e:
            detail = ""
            try:
                detail = e.read().decode("utf-8", "replace")
            except Exception:
                pass
            if detail.lstrip().startswith("<"):
                print("  api    : " + err("HTTP {} - BLOCKED at the edge (web block page, not an API answer)".format(e.code)))
                print(hint("             ^ network/region block from {} - VPN off, hotspot test, or use the other provider".format(pname)))
            else:
                print("  api    : " + err("HTTP {} - {}".format(e.code, (detail or "(no body)")[:200])))
                if "forbidden" in detail.lower():
                    print(hint("             ^ 'Forbidden' = firewall/permission block (VPN or datacenter IP), NOT the key - VPN off / hotspot / other provider"))
                else:
                    print(hint("             ^ key not accepted - make a fresh one (COPY button), then: ai config --key KEY"))
        except urllib.error.URLError as e:
            print("  api    : " + err("can't reach - " + str(e.reason)))
    print()
    print(hint("reading the api line above: 'Invalid API Key' = key problem (new key, use the COPY button)"))
    print(hint("'Forbidden' JSON or a Cloudflare/'1020' HTML page = firewall block (VPN/IP/region), NOT the key"))


def cmd_models():
    cfg = load_config()
    provider = get_provider(cfg)
    info = PROVIDERS[provider]
    print(paint("provider", C.BOLD) + ": " + paint(provider, C.YELLOW)
          + hint("   (switch: ai config --provider groq)"))
    print(paint("models", C.BOLD) + "  (* = default)")
    for name, desc in info["models"].items():
        mark = "*" if name == info["default_model"] else " "
        print("  {} {}  {}".format(mark, paint(name, C.CYAN), hint("- " + desc)))
    print()
    print(hint("free keys:"))
    for pname, pinfo in PROVIDERS.items():
        print(hint("  {:7s} {}".format(pname, pinfo["key_url"])))


def cmd_config(args, session_provider=None):
    cfg = load_config()
    provider = session_provider or get_provider(cfg)
    changed = False

    # pre-scan: --provider switches the active provider AND the target for --key
    if "--provider" in args:
        idx = args.index("--provider")
        if idx + 1 >= len(args):
            print(err("--provider needs a value - known: " + ", ".join(PROVIDERS)))
            sys.exit(1)
        new_provider = args[idx + 1]
        if new_provider not in PROVIDERS:
            print(err("unknown provider '{}' - known: {}".format(new_provider, ", ".join(PROVIDERS))))
            sys.exit(1)
        provider = new_provider
        cfg["provider"] = provider
        if "--model" not in args:
            cfg["model"] = PROVIDERS[provider]["default_model"]
        changed = True

    i = 0
    while i < len(args):
        a = args[i]
        if a == "--key" and i + 1 < len(args):
            val = args[i + 1].strip().strip('"').strip("'").strip()
            cfg.setdefault("keys", {})[provider] = val
            if provider == "gemini":
                cfg["api_key"] = val  # legacy layout, keeps old installs working
            warn = key_format_problem(provider, val)
            if warn:
                print(paint("heads up: ", C.YELLOW) + warn)
            changed = True
            i += 2
        elif a == "--model" and i + 1 < len(args):
            cfg["model"] = args[i + 1]
            changed = True
            i += 2
        elif a == "--system" and i + 1 < len(args):
            cfg["system"] = args[i + 1]
            changed = True
            i += 2
        elif a == "--provider":
            i += 2  # already handled by the pre-scan
        else:
            i += 1
    if changed:
        save_config(cfg)
        print(ok("saved to ") + str(CONFIG_FILE))
    provider = get_provider(cfg)
    print("  provider: " + provider)
    for pname in PROVIDERS:
        key = get_api_key(cfg, pname)
        shown = (key[:6] + "..." + key[-4:]) if key else "(none)"
        print("  key [{}]: {}".format(pname, shown))
    print("  model   : " + (cfg.get("model") or PROVIDERS[provider]["default_model"]))
    sysline = cfg.get("system", DEFAULT_SYSTEM)
    print("  system  : " + (sysline[:60] + "..." if len(sysline) > 60 else sysline))
    if not get_api_key(cfg, provider):
        print()
        print(hint("no key yet? ") + PROVIDERS[provider]["key_url"])


def extract_flags(argv):
    """Pull --provider/-p and --model/-m (with values) out of argv."""
    flags = {}
    out = []
    i = 0
    known = {"--provider": "provider", "-p": "provider", "--model": "model", "-m": "model"}
    while i < len(argv):
        a = argv[i]
        if a in known and i + 1 < len(argv):
            flags[known[a]] = argv[i + 1]
            i += 2
        else:
            out.append(a)
            i += 1
    return flags, out


def main():
    _enable_windows_vt()
    argv = sys.argv[1:]
    if not argv:
        repl(load_config())
        return
    if argv[0] == "config":
        # `ai config --provider X` persists; cmd_config handles it itself
        cmd_config(argv[1:])
        return
    session_provider = None
    session_model = None
    if argv[0] != "config":
        flags, argv = extract_flags(argv)
        session_provider = flags.get("provider")
        session_model = flags.get("model")
        if session_provider and session_provider not in PROVIDERS:
            print(err("unknown provider '{}' - known: {}".format(session_provider, ", ".join(PROVIDERS))))
            sys.exit(1)
    first = argv[0] if argv else "chat"
    if first in ("-h", "--help", "help"):
        print(__doc__.strip())
    elif first == "models":
        cmd_models()
    elif first == "doctor":
        cmd_doctor()
    elif first == "chat":
        repl(load_config(), model=session_model, provider=session_provider)
    else:
        prompt = " ".join(argv)
        cfg = load_config()
        reply = ask(cfg, [
            {"role": "system", "content": cfg.get("system", DEFAULT_SYSTEM)},
            {"role": "user", "content": prompt},
        ], model=session_model, provider=session_provider)
        sys.exit(0 if reply is not None else 1)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print()
        sys.exit(130)
