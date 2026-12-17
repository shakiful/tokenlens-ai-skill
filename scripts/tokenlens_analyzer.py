#!/usr/bin/env python3
"""
TokenLens AI Analyzer CLI (Zero external dependencies)
Works with OpenAI Codex, Google Antigravity, Claude Code, ChatGPT Code Interpreter, and local shells.

Capabilities:
  1. Estimate or parse exact provider-reported tokens (Input, Reasoning, Tool Overhead, Output).
  2. Calculate tool-use token increase (+tokens and +% over non-tool base).
  3. Compute provider-calibrated API cost from references/model_pricing.json.
  4. Generate an end-of-turn Token Summary Markdown block + rewritten leaner prompt insight.
  5. Optionally append structured session telemetry to a TokenLens JSON log file.
"""

import argparse
import json
import os
import re
import sys
import time
from pathlib import Path

PRICING_PATH = Path(__file__).resolve().parent.parent / "references" / "model_pricing.json"


def load_pricing():
    with open(PRICING_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def resolve_model(pricing, provider_key, model_id=None):
    pkey = (provider_key or "openai").strip().lower()
    aliases = {"chatgpt": "openai", "gpt": "openai", "google": "gemini", "anthropic": "claude"}
    pkey = aliases.get(pkey, pkey)
    prov = pricing["providers"].get(pkey) or pricing["providers"]["openai"]
    mid = (model_id or prov["default_model"]).strip().lower()
    model = prov["models"].get(mid)
    if not model:
        for k, v in prov["models"].items():
            if mid in k or mid in v["name"].lower():
                model = v
                mid = k
                break
    if not model:
        mid = prov["default_model"]
        model = prov["models"][mid]
    return pkey, prov, mid, model


def estimate_tokens(text, chars_per_token=3.9):
    clean = (text or "").strip()
    if not clean:
        return 0
    char_est = len(clean) / float(chars_per_token)
    words = len(clean.split())
    code_penalty = len(re.findall(r"[{}()\[\];=<>/\\`]", clean)) * 0.35
    word_est = words * 1.3 + code_penalty
    return max(1, round(char_est * 0.55 + word_est * 0.45))


def parse_usage_json(raw_json_str):
    obj = json.loads(raw_json_str)
    u = obj.get("usage") or obj.get("usageMetadata") or obj
    model_hint = obj.get("model") or obj.get("modelVersion") or ""

    if "promptTokenCount" in u or "candidatesTokenCount" in u:
        provider = "gemini"
        input_tok = int(u.get("promptTokenCount") or 0)
        visible_out = int(u.get("candidatesTokenCount") or 0)
        thinking_tok = int(u.get("thoughtsTokenCount") or 0)
        tool_tok = int(u.get("toolUsePromptTokenCount") or 0)
        cached_tok = int(u.get("cachedContentTokenCount") or 0)
        output_tok = visible_out + thinking_tok
    elif "prompt_tokens" in u or "completion_tokens" in u:
        provider = "deepseek" if "deepseek" in model_hint.lower() else "openai"
        input_tok = int(u.get("prompt_tokens") or 0)
        output_tok = int(u.get("completion_tokens") or 0)
        thinking_tok = int((u.get("completion_tokens_details") or {}).get("reasoning_tokens") or 0)
        cached_tok = int((u.get("prompt_tokens_details") or {}).get("cached_tokens") or u.get("prompt_cache_hit_tokens") or 0)
        tool_tok = int(u.get("tool_tokens") or 0)
    elif "input_tokens" in u or "output_tokens" in u:
        provider = "openai" if "gpt" in model_hint.lower() else "claude"
        input_tok = int(u.get("input_tokens") or 0)
        output_tok = int(u.get("output_tokens") or 0)
        thinking_tok = int((u.get("output_tokens_details") or {}).get("reasoning_tokens") or 0)
        cached_tok = int(u.get("cache_read_input_tokens") or (u.get("input_tokens_details") or {}).get("cached_tokens") or 0)
        tool_tok = int(u.get("tool_tokens") or 0)
    else:
        raise ValueError("Unsupported usage JSON: expected prompt_tokens, input_tokens, or promptTokenCount.")

    return {
        "provider": provider,
        "model": model_hint,
        "input_tokens": input_tok,
        "output_tokens": output_tok,
        "thinking_tokens": thinking_tok,
        "tool_tokens": tool_tok,
        "cached_tokens": cached_tok,
        "exact": True,
    }


def build_optimization(prompt_text, input_tok, output_tok, thinking_tok, tool_tok):
    causes = []
    savings_in = 0
    savings_out = 0

    if tool_tok > 400:
        s = round(tool_tok * 0.6)
        savings_in += s
        causes.append(f"Tool overhead added +{tool_tok:,} tokens — narrow search/file scope to save ~{s:,} input tokens.")
    if output_tok > 450:
        s = round(output_tok * 0.35)
        savings_out += s
        causes.append(f"Verbose output ({output_tok:,} tokens) — add a format/word cap (e.g., '<=150 words, bullets only') to save ~{s:,} output tokens.")
    if input_tok > 1200:
        s = round(input_tok * 0.5)
        savings_in += s
        causes.append(f"Large input context ({input_tok:,} tokens) — start a fresh thread or strip unrelated boilerplate to save ~{s:,} input tokens.")
    if not causes:
        causes.append("Prompt is already lean. Keep using explicit output format and scope constraints.")

    cleaned = re.sub(
        r"\b(hey|hi|hello|please|can you please|could you please|i want you to|make sure to|super detailed|thoroughly)\b",
        "",
        prompt_text or "",
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    core = (cleaned[:160].rstrip() + "...") if len(cleaned) > 165 else cleaned
    tool_clause = " Limit to 1 focused tool call." if tool_tok > 0 else ""
    rewritten = f"{core or 'Complete the task directly.'} Output concisely in structured bullets (<=150 words).{tool_clause}"

    return {
        "causes": causes,
        "rewritten_prompt": rewritten,
        "estimated_input_savings": savings_in,
        "estimated_output_savings": savings_out,
    }


def fmt_cost(c):
    if c == 0:
        return "$0.0000"
    if c < 0.01:
        return f"${c:.4f}"
    if c < 1:
        return f"${c:.3f}"
    return f"${c:.2f}"


def main():
    parser = argparse.ArgumentParser(description="TokenLens AI — Token, Tool-Impact & Prompt Savings Analyzer")
    parser.add_argument("--provider", default="openai", help="Provider: gemini, openai/chatgpt, claude, deepseek")
    parser.add_argument("--model", default="", help="Model ID (e.g., gemini-3.8-flash, gpt-6.2-sol, claude-sonnet-5.5)")
    parser.add_argument("--prompt", default="", help="User prompt text")
    parser.add_argument("--response", default="", help="AI response text")
    parser.add_argument("--context-tokens", type=int, default=0, help="Prior conversation / system context tokens")
    parser.add_argument("--thinking-tokens", type=int, default=0, help="Reasoning / thinking tokens")
    parser.add_argument("--tool-tokens", type=int, default=0, help="Total tool overhead tokens (schemas + calls + results)")
    parser.add_argument("--usage-json", default="", help="Raw JSON string or path to file containing provider usage metadata")
    parser.add_argument("--format", choices=["markdown", "json"], default="markdown", help="Output format")
    parser.add_argument("--append-log", default="", help="Optional path to append TokenLens dashboard JSON log")
    args = parser.parse_args()

    pricing = load_pricing()
    exact = False

    if args.usage_json:
        raw = Path(args.usage_json).read_text(encoding="utf-8") if os.path.exists(args.usage_json) else args.usage_json
        parsed = parse_usage_json(raw)
        pkey, prov, mid, model = resolve_model(pricing, parsed["provider"], parsed["model"] or args.model)
        input_tok = parsed["input_tokens"]
        output_tok = parsed["output_tokens"]
        thinking_tok = parsed["thinking_tokens"]
        tool_tok = parsed["tool_tokens"]
        exact = True
    else:
        pkey, prov, mid, model = resolve_model(pricing, args.provider, args.model)
        prompt_tok = estimate_tokens(args.prompt, prov["chars_per_token"])
        resp_tok = estimate_tokens(args.response, prov["chars_per_token"])
        input_tok = max(0, args.context_tokens) + prompt_tok
        thinking_tok = max(0, args.thinking_tokens)
        output_tok = resp_tok + thinking_tok
        tool_tok = max(0, args.tool_tokens)

    total_in_billed = input_tok + tool_tok
    total_tokens = total_in_billed + output_tok
    base_tokens = input_tok + output_tok
    tool_increase_pct = (tool_tok / base_tokens * 100.0) if (base_tokens > 0 and tool_tok > 0) else 0.0

    est_cost = (total_in_billed / 1e6) * model["input"] + (output_tok / 1e6) * model["output"]
    tool_cost = (tool_tok / 1e6) * model["input"]
    opt = build_optimization(args.prompt, input_tok, output_tok, thinking_tok, tool_tok)

    result = {
        "provider": prov["label"],
        "model": model["name"],
        "model_id": mid,
        "precision": "EXACT_API" if exact else "ESTIMATED",
        "rates_per_1m": {"input": model["input"], "output": model["output"]},
        "tokens": {
            "input": input_tok,
            "tool_overhead": tool_tok,
            "thinking": thinking_tok,
            "output": output_tok,
            "total": total_tokens,
        },
        "tool_impact": {
            "used_tools": tool_tok > 0,
            "increased_usage": tool_tok > 0,
            "overhead_tokens": tool_tok,
            "increase_pct": round(tool_increase_pct, 1),
            "overhead_cost_usd": round(tool_cost, 6),
        },
        "estimated_cost_usd": round(est_cost, 6),
        "optimization": opt,
    }

    if args.append_log:
        log_path = Path(args.append_log)
        existing = json.loads(log_path.read_text(encoding="utf-8")) if log_path.exists() else []
        existing.insert(0, {
            "id": f"skill-{int(time.time() * 1000)}",
            "title": (args.prompt[:50] + "...") if len(args.prompt) > 52 else (args.prompt or f"{model['name']} Run"),
            "provider": "ChatGPT" if pkey == "openai" else pkey.capitalize(),
            "model": model["name"],
            "timestamp": time.strftime("%b %d, %I:%M %p"),
            "inputRate": model["input"],
            "outputRate": model["output"],
            "cachedRate": model["cached"],
            "usedTools": tool_tok > 0,
            "exactApi": exact,
            "originalPrompt": args.prompt or "Logged via TokenLens Skill CLI",
            "optimizedPrompt": opt["rewritten_prompt"],
            "steps": [
                {"id": "s1", "phase": "prompt_context", "billing": "input", "isTool": False, "toolPart": None, "action": "Prompt & context", "tokens": input_tok, "detail": "Input tokens."},
                *([{"id": "s2", "phase": "tool_result", "billing": "input", "isTool": True, "toolPart": "result", "action": "Tool overhead", "tokens": tool_tok, "detail": "Tool schemas, calls, and payloads."}] if tool_tok > 0 else []),
                *([{"id": "s3", "phase": "reasoning", "billing": "output", "isTool": False, "toolPart": None, "action": "Reasoning / thinking", "tokens": thinking_tok, "detail": "Thinking tokens billed at output rate."}] if thinking_tok > 0 else []),
                {"id": "s4", "phase": "output", "billing": "output", "isTool": False, "toolPart": None, "action": "Final output", "tokens": max(0, output_tok - thinking_tok), "detail": "Visible response tokens."},
            ],
            "causes": [{"title": "Token Driver", "severity": "Medium", "wastedTokens": opt["estimated_input_savings"] + opt["estimated_output_savings"], "description": opt["causes"][0]}],
            "optimizations": [
                {"id": "o1", "label": "Apply leaner prompt & output cap", "tokenReduction": opt["estimated_output_savings"], "billing": "output", "enabled": True}
            ],
        })
        log_path.write_text(json.dumps(existing, indent=2), encoding="utf-8")

    if args.format == "json":
        print(json.dumps(result, indent=2))
    else:
        tool_line = (
            f"YES (+{tool_tok:,} tok, +{tool_increase_pct:.1f}% over base, +{fmt_cost(tool_cost)})"
            if tool_tok > 0
            else "NO (0 tool overhead)"
        )
        print(f"### TokenLens Summary ({model['name']} · {'Exact API' if exact else 'Estimated'})")
        print(f"- **Input Tokens:** {input_tok:,} | **Output Tokens:** {output_tok:,} (incl. {thinking_tok:,} thinking) | **Total:** {total_tokens:,}")
        print(f"- **Tools Used:** {tool_line}")
        print(f"- **Estimated Cost:** {fmt_cost(est_cost)} (`${model['input']:.2f}` in / `${model['output']:.2f}` out per 1M tokens)")
        print(f"- **Prompt Insight:** {opt['causes'][0]}")
        print(f"- **Leaner Prompt:** `{opt['rewritten_prompt']}`")


if __name__ == "__main__":
    main()
