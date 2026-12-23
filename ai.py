#!/usr/bin/env python3
"""
ai - chat with Gemini from your terminal.

$0 to use (Gemini API free tier), ~20 MB RAM, zero dependencies.
The model runs on Google's servers; this script is just a thin client.

Usage:
  ai "question"           one-shot answer
  ai chat                 interactive session (plain `ai` also works)
  ai config               show saved settings
  ai config --key KEY     save your API key
  ai config --model M     set default model
  ai models               list known models

Free API key: https://aistudio.google.com/api-keys
"""

import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

API_URL = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
KEY_URL = "https://aistudio.google.com/api-keys"

CONFIG_DIR = Path.home() / ".ai-cli"
CONFIG_FILE = CONFIG_DIR / "config.json"

DEFAULT_MODEL = "gemini-3.8-flash"
KNOWN_MODELS = {
    "gemini-3.8-flash": "fast, current default, free tier",
    "gemini-3.5-flash-lite": "lightest/cheapest, free tier",
    "gemini-2.0-flash": "older generation, still fine",
    "gemini-4-neon": "new flagship gen (may require paid tier)",
    "gemini-4-carbon": "top reasoning model (paid tier only)",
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
            return json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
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


def get_api_key(cfg):
    for var in ("AI_API_KEY", "GEMINI_API_KEY"):
        if os.environ.get(var):
            return os.environ[var]
    return cfg.get("api_key")


def need_key(cfg):
    key = get_api_key(cfg)
    if not key:
        print(err("no API key saved."))
        print()
        print("  1. grab a free one at:  " + paint(KEY_URL, C.CYAN))
        print("  2. then run:            " + paint("ai config --key YOUR_KEY", C.BOLD))
        print()
        print(hint("(no card, no billing - the free tier is genuinely free)"))
        sys.exit(1)
    return key


# ------------------------------------------------------------------ chat ----
class ApiError(Exception):
    pass


def stream_chat(messages, model, api_key):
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
        API_URL,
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
        raise ApiError(describe_http_error(e.code, detail))
    except urllib.error.URLError as e:
        raise ApiError(
            "can't reach Google's API ({})\n".format(e.reason)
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


def describe_http_error(code, detail):
    snippet = ""
    try:
        parsed = json.loads(detail)
        if isinstance(parsed, list):
            parsed = parsed[0] if parsed else {}
        snippet = parsed.get("error", {}).get("message", "")[:300]
    except Exception:
        snippet = detail[:300]
    if code in (400, 401, 403) and "api key" in snippet.lower():
        return (
            "API key rejected.\n"
            "get a fresh one at " + KEY_URL + " then: ai config --key NEW_KEY"
        )
    if code in (401, 403):
        return (
            "API key rejected ({}).\n".format(code)
            + "get a fresh key at " + KEY_URL + " then: ai config --key NEW_KEY"
        )
    if code == 404:
        return "model not found.\ntry another:  ai models\nthen switch:  ai config --model NAME"
    if code == 429:
        return (
            "rate limited (429) - free tier cap.\n"
            "wait ~1 minute (or until tomorrow for daily caps) and retry"
        )
    return "API error {}:\n{}".format(code, snippet or "no detail returned")


def ask(cfg, messages, model=None, show_thinking=True):
    """Send messages, print the streamed reply, return the full text."""
    model = model or cfg.get("model", DEFAULT_MODEL)
    api_key = get_api_key(cfg)
    if not api_key:
        need_key(cfg)
    if show_thinking and sys.stdout.isatty():
        sys.stdout.write(hint("thinking...\r"))
        sys.stdout.flush()
    chunks = []
    first = True
    try:
        for piece in stream_chat(messages, model, api_key):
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
def repl(cfg, model=None):
    model = model or cfg.get("model", DEFAULT_MODEL)
    need_key(cfg)
    print(paint("ai", C.BOLD) + ok(" ready") + "  model: " + paint(model, C.CYAN))
    print(hint("slash commands: /help /new /model NAME /exit    (Ctrl+C also exits)"))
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
                print(hint("/new - clear history   /model NAME - switch   /exit - leave"))
                continue
            if low == "/new":
                history = [history[0]]
                print(hint("history cleared"))
                continue
            if low.startswith("/model"):
                parts = text.split()
                if len(parts) < 2:
                    print(hint("current: " + model + "  (try: /model gemini-3.5-flash-lite)"))
                    continue
                model = parts[1]
                print(hint("model switched to " + model))
                continue
            print(hint("unknown command - /help for list"))
            continue
        history.append({"role": "user", "content": text})
        print(paint("ai> ", C.BOLD), end="", flush=True)
        reply = ask(cfg, history, model, show_thinking=False)
        if reply:
            history.append({"role": "assistant", "content": reply})


# ------------------------------------------------------------------- cli ----
def cmd_models():
    print(paint("known models", C.BOLD) + "  (* = default)")
    for name, desc in KNOWN_MODELS.items():
        mark = "*" if name == DEFAULT_MODEL else " "
        print("  {} {}  {}".format(mark, paint(name, C.CYAN), hint("- " + desc)))
    print()
    print(hint("free tier: flash models. get a key: " + KEY_URL))


def cmd_config(args):
    cfg = load_config()
    changed = False
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--key" and i + 1 < len(args):
            cfg["api_key"] = args[i + 1]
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
        else:
            i += 1
    if changed:
        save_config(cfg)
        print(ok("saved to ") + str(CONFIG_FILE))
    key = cfg.get("api_key")
    shown = (key[:6] + "..." + key[-4:]) if key else "(none)"
    print("  key    : " + shown)
    print("  model  : " + cfg.get("model", DEFAULT_MODEL))
    sysline = cfg.get("system", DEFAULT_SYSTEM)
    print("  system : " + (sysline[:60] + "..." if len(sysline) > 60 else sysline))
    if not key:
        print()
        print(hint("no key yet? ") + KEY_URL)


def main():
    _enable_windows_vt()
    argv = sys.argv[1:]
    if not argv:
        repl(load_config())
        return
    first = argv[0]
    if first in ("-h", "--help", "help"):
        print(__doc__.strip())
    elif first == "models":
        cmd_models()
    elif first == "config":
        cmd_config(argv[1:])
    elif first == "chat":
        repl(load_config())
    else:
        prompt = " ".join(argv)
        cfg = load_config()
        reply = ask(cfg, [
            {"role": "system", "content": cfg.get("system", DEFAULT_SYSTEM)},
            {"role": "user", "content": prompt},
        ])
        sys.exit(0 if reply is not None else 1)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print()
        sys.exit(130)
