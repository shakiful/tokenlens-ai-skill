# TokenLens AI

See how much of an AI request went to the prompt, the tools, and the answer. TokenLens estimates API costs for OpenAI, Gemini, Claude, and DeepSeek, then suggests a shorter prompt you can try on the next run.

[Quick start](#quick-start) · [Agent setup](#install-the-agent-skill) · [API usage](#read-usage-from-an-api-response) · [Dashboard](#explore-the-dashboard) · [Browser extension](#use-the-browser-extension)

![TokenLens dashboard comparing four sample sessions by token count, estimated cost, and share of tokens spent on tools](docs/dashboard.png)

*In these four sample sessions, tool results alone account for 43.1% of all tokens. Select **With Tools** in the dashboard to explore the same data.*

## Quick start

The [Python CLI](scripts/tokenlens_analyzer.py) runs locally with Python 3 and the standard library. You can try it without an API key or a running AI agent.

```bash
git clone https://github.com/shakiful/tokenlens-ai-skill.git
cd tokenlens-ai-skill

python3 scripts/tokenlens_analyzer.py \
  --provider openai --model gpt-4.1 \
  --prompt "Summarize the changes in this release." \
  --response "The release adds CSV export and fixes a date parsing bug." \
  --context-tokens 1000 --tool-tokens 750 \
  --append-log tokenlens_log.json
```

The prompt and prior context use an estimated 1,009 tokens. The reply adds 15. With the 750 tool tokens you supplied, the run totals **1,774 tokens** at an estimated **$0.0036**. The CLI also prints a suggested rewrite and saves the run for the dashboard.

![Breakdown of the quick start showing 750 tool tokens added to a base of 1,024 tokens, a 73.2% increase](docs/tool-impact.png)

For this task, you could reduce the tool output by asking for only the relevant section of the changelog.

> Read the latest release entry in CHANGELOG.md. Summarize user-facing changes in up to three bullets.

## Install the agent skill

Choose the command for your agent. Each installs the complete skill for your user account. Keep [SKILL.md](SKILL.md), `scripts/`, and `references/` together so the analyzer can find its pricing data.

**[Codex](https://developers.openai.com/codex/skills/) and [Google Antigravity](https://antigravity.google/docs/skills)** share a skills directory.

```bash
git clone https://github.com/shakiful/tokenlens-ai-skill.git ~/.agents/skills/tokenlens-ai
```

**[Claude Code](https://code.claude.com/docs/en/skills)** uses its own directory.

```bash
git clone https://github.com/shakiful/tokenlens-ai-skill.git ~/.claude/skills/tokenlens-ai
```

Start a new session and try one of these prompts.

| Agent | Example |
| --- | --- |
| Codex | `$tokenlens-ai Estimate the cost of this turn. Show tool overhead separately and label any estimates.` |
| Claude Code | `/tokenlens-ai Analyze response.json and explain which usage fields the API reported.` |
| Antigravity | `Use TokenLens AI to estimate the cost of my last request and suggest a shorter prompt.` |

For a ChatGPT Project with Python enabled, upload the [repository ZIP](https://github.com/shakiful/tokenlens-ai-skill/archive/refs/heads/main.zip) and a redacted API response. Ask ChatGPT to extract the archive, read `SKILL.md`, and run the analyzer on your response file.

## Read usage from an API response

Pass a saved response with its model ID and `usage` or `usageMetadata` object. You can also pass JSON directly.

```bash
python3 scripts/tokenlens_analyzer.py \
  --usage-json '{"model":"gpt-4.1","usage":{"input_tokens":1200,"output_tokens":300}}' \
  --format json
```

This example returns `EXACT_API` for the reported counts, `tokens.total` of `1500`, and `estimated_cost_usd` of `0.0048`. To read a file, replace the quoted JSON with its path, such as `--usage-json response.json`.

| Option | When to use it |
| --- | --- |
| `--context-tokens` | Add prior messages or system instructions to a text estimate. |
| `--thinking-tokens` | Add reasoning tokens to the visible response in a text estimate. |
| `--tool-tokens` | Supply tool tokens separately when estimating from text. Exclude tokens already counted in context. |
| `--format json` | Print a structured report for a script or pipeline. The default is Markdown. |
| `--append-log tokenlens_log.json` | Save dashboard sessions in a JSON array, newest first. Works in both modes. |

### How to interpret the numbers

- **Text estimates** use character and word counts. The CLI adds tool tokens to billed input and includes thinking tokens in output.
- **API counts** come from recognized fields in the response. In this mode the CLI ignores manual token flags. A zero for tool overhead can mean the provider bundled those tokens into another count or omitted the breakdown.
- **Costs** use the [bundled rates](references/model_pricing.json) in USD per million tokens. Check the model and rates in the report before budgeting. Unrecognized models can fall back to a provider default, and the CLI calculation omits cache discounts and separate tool fees.

## Explore the dashboard

Open [assets/ai_token_dashboard.html](assets/ai_token_dashboard.html) from your local copy in a browser. The page loads charts, styles, icons, and fonts from external services, so it needs internet access.

1. Select **Import** and choose the `tokenlens_log.json` created in the quick start. Use the log file here. The CLI's `--format json` report has a different structure.
2. Type `Summarize the changes` into **Filter tasks** to isolate your run from the six demo sessions.
3. Select the session to inspect **Execution Trace**, **Tool Impact**, and **Prompt Insights**. Use **Log / Analyze** to try another prompt or **Export** to save all sessions.

The dashboard stores sessions in your browser. Importing the same log twice adds duplicate entries.

## Use the browser extension

The optional [Chromium extension](assets/tokenlens_chrome_extension.zip) estimates usage from visible conversations on ChatGPT, Gemini, Google AI Studio, Claude, and DeepSeek.

1. Extract `assets/tokenlens_chrome_extension.zip` to a folder you can keep on your computer.
2. Open `chrome://extensions`, `edge://extensions`, or `brave://extensions` and enable **Developer mode**.
3. Select **Load unpacked** and choose the extracted `tokenlens-extension` folder containing `manifest.json`.
4. Refresh a supported chat page. Look for the floating counter or open the extension from the toolbar to see recent runs.

The extension reads page text and uses its own default model rates. It keeps up to 100 runs, including prompts, in local extension storage. Select **Clear Logged Runs** in the extension popup to remove them.

> [!TIP]
> CLI logs and dashboard exports can contain full prompts. Keep sensitive logs out of version control, redact private data before sharing, and leave the dashboard's optional API key field blank.

## License

[MIT](LICENSE)
