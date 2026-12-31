<div align="center">

<img src="./assets/banner.svg" width="100%" alt="po-et — agent infrastructure and developer tools"/>

<p><strong>Backend engineer working on MCP, agent tooling and RAG.</strong></p>
<p>I trace failures in agent tools, model evaluations and retrieval pipelines, then turn them into regression tests.</p>
<p>我用可复现的案例，记录 Agent 工具调用、评测和检索中容易漏掉的错误。</p>

<p>
  <a href="https://github.com/pulls?q=is%3Apr+author%3Apo-et+is%3Amerged+-user%3Apo-et"><img src="https://img.shields.io/badge/Merged-upstream-22d3ee?style=flat-square" alt="Merged upstream pull requests"/></a>
  <a href="https://github.com/pulls?q=is%3Apr+author%3Apo-et+is%3Aopen+-user%3Apo-et"><img src="https://img.shields.io/badge/Current-pull_requests-a78bfa?style=flat-square" alt="Current open pull requests"/></a>
</p>

</div>

## MCP Wire Check · AG-UI → MCP

[**Check your own captures**](https://github.com/po-et/po-et/blob/main/notes/mcp-wire-check.md) · [Download the Python script](https://raw.githubusercontent.com/po-et/po-et/main/notes/mcp-wire-check.py)

An agent requested order `9007199254740993`. A Go runtime sent `9007199254740992`. Compare a streamed AG-UI call with the request your MCP server received. The script joins the fragments locally and checks the tool name and arguments without rounding IDs. No dependencies or model keys.

```sh
python3 -I mcp-wire-check.py --demo
```

[**Try the split order ID example**](https://github.com/po-et/po-et/blob/main/notes/mcp-wire-check.md#compare-an-ag-ui-stream-with-an-mcp-request) · `python3 -I mcp-wire-check.py --ag-ui run.sse outgoing.json`

[**Run it in GitHub Actions**](https://github.com/po-et/po-et/blob/main/notes/mcp-wire-check.md#github-actions) · [See the regression cases](https://github.com/po-et/po-et/actions/runs/52555905324)

直接比对 Agent 事件流和 MCP 请求，自动拼接分片。也可以在 CI 里用两份模拟请求检查回归。

## Reproduce failures in agent workflows

[**Why did a score of 0.750 fail a 0.75 threshold?**](https://github.com/po-et/po-et/blob/main/notes/tool-call-f1.md) Two recorded tool lists each matched three names. The evaluator displayed identical scores and gave them opposite verdicts. [Replay both cases](https://github.com/po-et/po-et/blob/main/notes/tool-call-f1.json) with Promptfoo’s echo provider. No API key or model call needed.

[**Why did a daily report fail after the CLI exited 0?**](https://github.com/po-et/po-et/blob/main/notes/quiet-day.md) Check how `gptme-util` handles an empty history and a quiet day. The [Python check](https://github.com/po-et/po-et/blob/main/notes/check-gptme-stats.py) uses synthetic logs and verifies the counts without calling a model.

## Fixes in released versions

| What changed for users | Upstream fix | Release |
| --- | --- | --- |
| The tool selection check now accepts three matches out of five calls and three expected tools at a 0.75 threshold. | [Promptfoo #13188](https://github.com/promptfoo/promptfoo/pull/13188) | [0.128.0](https://github.com/promptfoo/promptfoo/releases/tag/0.128.0) |
| A failed answer stream keeps its partial text and signals the failure to the calling MCP client. | [WeKnora #5382](https://github.com/Tencent/WeKnora/pull/5382) | [v0.9.1](https://github.com/Tencent/WeKnora/releases/tag/v0.9.1) |
| Tool schemas preserve large integers when decoded, including numbers inside legacy definitions. | [mcp-go #1008](https://github.com/mark3labs/mcp-go/pull/1008) | [v1.6.0](https://github.com/mark3labs/mcp-go/releases/tag/v1.6.0) |
| `mo purge --paths` opens the editor with its arguments, including `EDITOR="code --wait"`. | [Mole #1940](https://github.com/tw93/Mole/pull/1940) | [V1.70.0](https://github.com/tw93/Mole/releases/tag/V1.70.0) |

<details>
<summary>Earlier work on retrieval, embeddings and MCP clients</summary>

| Problem | Change | Pull request |
| --- | --- | --- |
| Mixed Markdown patterns made protected-span sorting quadratic. | Use an O(n log n) sort while preserving chunk boundaries. | [WeKnora #4633](https://github.com/Tencent/WeKnora/pull/4633) · merged Oct 23, 2026 (UTC+8) |
| LanceDB could not embed NumPy text arrays with Ollama. | Convert arrays to lists before the batch embedding request. | [LanceDB #4605](https://github.com/lancedb/lancedb/pull/4605) · merged Oct 23, 2026 (UTC+8) |
| Dynamic OAuth registration omitted the application type. | Send `application_type` in the registration request. | [#1003](https://github.com/mark3labs/mcp-go/pull/1003) · merged Oct 22, 2026 |
| Authorization callbacks needed to stay tied to the transaction that started them. | Bind callbacks to their initiating authorization transaction. | [#1006](https://github.com/mark3labs/mcp-go/pull/1006) · merged Oct 22, 2026 |
| Resources with the same name could be missed during pagination. | Handle the cursor tie-break and legacy name-only cursors. | [#991](https://github.com/mark3labs/mcp-go/pull/991) · merged Oct 13, 2026 |
| A recognized modern discovery response could still fall back to the legacy handshake. | Avoid legacy initialization after modern discovery. | [#997](https://github.com/mark3labs/mcp-go/pull/997) · merged Oct 13, 2026 |

</details>

## Tools I build

| Tool | What it does | Try it |
| --- | --- | --- |
| [HAR Triage](https://github.com/po-et/dsh-har-triage) | Turns a local HAR capture into an offline report of failed and slow requests, linked to the original entry indexes. | [Synthetic demo and CLI](https://github.com/po-et/dsh-har-triage#try-without-harness) |
| [HTTP Probe](https://github.com/po-et/dsh-http-probe) | Gives a Harness agent an HTTP status, header latency and selected response headers without reading the body. Supports cancellation and a GET fallback when HEAD is unsupported. | [Install in Harness](https://github.com/po-et/dsh-http-probe#install--安装) |
| [SheetDiff](https://github.com/po-et/dsh-sheet-diff) | Compares CSV or XLSX files by a business key. Review changed values, types, formulas and stored results in a local HTML report. | [Run the synthetic demo](https://github.com/po-et/dsh-sheet-diff#try-it-locally) |

HAR Triage and SheetDiff also run as standalone CLIs. Their examples use synthetic data and need no model call. SheetDiff compares stored formula results without editing workbooks or recalculating formulas.

## How I contribute

I start with a reproducible failure, keep the fix focused, and add a regression test. I use AI assistance for development and review, with disclosure according to each project's policy.

Most of my code is Go, TypeScript and Python. I am currently focused on MCP clients, agent SDKs and the developer tools around them.

<details>
<summary>Stack</summary>

<br/>
<img src="https://skillicons.dev/icons?i=go,ts,js,nodejs,python,react,vue,docker,kubernetes,postgres,redis,mysql,git,linux,vim&theme=dark" alt="Go, TypeScript, JavaScript, Node.js, Python and backend tooling"/>

</details>
