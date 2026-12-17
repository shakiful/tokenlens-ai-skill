---
name: tokenlens-ai
description: Track, visualize, and optimize AI token usage across Gemini, ChatGPT/OpenAI, Claude, DeepSeek, and custom models. Reports exact or provider-calibrated input/output/thinking/tool token totals, quantifies whether tool use increased token usage, appends an end-of-turn token & cost summary block, and recommends leaner prompt rewrites.
---

# TokenLens AI — Cross-Agent Token Telemetry & Prompt Optimization Skill

Use this skill whenever the user asks to track token usage, analyze how many tokens a prompt or agent workflow consumed, check whether tool calls increased token usage, estimate costs for a specific AI model, or optimize prompts to reduce token consumption.

## Core Capabilities

1. **End-of-Turn Token & Cost Summary**: At the end of any tracked task, report total Input tokens, Output tokens (including reasoning/thinking), Tool overhead tokens, Total tokens, and estimated USD cost calibrated to the active AI model using `references/model_pricing.json`.
2. **Execution Work Breakdown**: Break down every task into discrete phases (`Prompt & Context`, `Tool Schemas & Calls`, `Tool Results`, `AI Reasoning`, `Final Output`) so the user can see exactly where tokens went.
3. **Tool-Use Impact Verdict**: Explicitly state whether external tools were invoked and calculate the exact token overhead (`+X tokens`, `+% over non-tool base`, and `+$cost`).
4. **Prompt Optimization Insights**: Identify token-bloat drivers (unfiltered tool payloads, full-file rewrites, stale thread history, unbounded output length) and provide a concrete rewritten prompt that cuts token usage.

## Workflow Instructions

### Step 1: Measure Tokens Using the Bundled Analyzer Script
Run `scripts/tokenlens_analyzer.py` whenever a shell is available (Codex, Antigravity, Claude Code, or ChatGPT Code Interpreter).

- **From raw provider API usage JSON (100% exact):**
  ```bash
  python3 scripts/tokenlens_analyzer.py --usage-json path/to/response.json
  ```
- **From a prompt/response pair (provider-calibrated estimate):**
  ```bash
  python3 scripts/tokenlens_analyzer.py \
    --provider gemini \
    --model gemini-3.8-flash \
    --prompt "User prompt text" \
    --response "Model response text" \
    --context-tokens 600 \
    --thinking-tokens 350 \
    --tool-tokens 1400
  ```
- **Log to TokenLens Dashboard JSON:** Pass `--append-log tokenlens_log.json` to append the run so it can be imported directly into `assets/ai_token_dashboard.html`.

### Step 2: Fallback When Shell Execution Is Unavailable (ChatGPT Custom GPT / Web Chat)
If running in a chat environment without shell execution:
1. Reference `references/model_pricing.json` for the active model's per-1M input/output rates.
2. Estimate tokens using provider calibration: Gemini `~4.0 chars/token`, OpenAI/ChatGPT `~3.85 chars/token`, Claude `~3.70 chars/token`, DeepSeek `~3.90 chars/token`.
3. Compute `cost = (input_tokens + tool_tokens) / 1e6 * input_rate + output_tokens / 1e6 * output_rate`.
4. Compute `tool_increase_pct = (tool_tokens / (input_tokens + output_tokens)) * 100` (0% if no tools were used).

### Step 3: Append the Standardized End-of-Turn Summary Block
Always conclude tracked responses with this concise summary block:

```markdown
### TokenLens Summary (<Model Name> · <Exact API | Estimated>)
- **Input Tokens:** <X> | **Output Tokens:** <Y> (incl. <T> thinking) | **Total:** <Z>
- **Tools Used:** <YES (+N tok, +P% over base, +$C) | NO (0 tool overhead)>
- **Estimated Cost:** <$0.XXXX> (`$In` in / `$Out` out per 1M tokens)
- **Prompt Insight:** <1-sentence root cause of token usage>
- **Leaner Prompt:** `<Rewritten concise prompt>`
```

## Bundled Assets
- `references/model_pricing.json` — Verified Dec 2026 per-1M token pricing for Gemini, OpenAI, Claude, and DeepSeek.
- `scripts/tokenlens_analyzer.py` — Zero-dependency Python 3 CLI for token analysis, exact API JSON parsing, and dashboard log generation.
- `assets/ai_token_dashboard.html` — Standalone interactive TokenLens AI web dashboard.
- `assets/tokenlens_chrome_extension.zip` — Manifest V3 Chrome/Edge/Brave extension for live browser token tracking.
