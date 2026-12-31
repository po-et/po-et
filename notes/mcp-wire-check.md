# MCP Wire Check · Did the tool get the same ID?

An agent asked for order `9007199254740993`. The server received `9007199254740992`. Both are valid JSON numbers. A comparison that first converts both values to binary64 can miss the change.

[Download the Python script](https://raw.githubusercontent.com/po-et/po-et/main/notes/mcp-wire-check.py) and save it as `mcp-wire-check.py`. It uses only the Python standard library. It does not call an LLM, contact an MCP server, or execute the tool.

**中文速用**　保存脚本，运行 `python3 -I mcp-wire-check.py --demo`。用自己的样本时，把模型生成的原始参数保存为 `args.json`，把 MCP 服务接收到的完整请求保存为 `call.json`，再运行 `python3 -I mcp-wire-check.py --tool lookup args.json call.json`，将 `lookup` 换成实际工具名。退出码 0 表示相同，1 表示不同，2 表示输入有问题。请在本地保留原始数据，不要上传业务请求。

[Jump to the AG-UI stream example](#compare-an-ag-ui-stream-with-an-mcp-request) · [Add the pinned GitHub Action](#github-actions)

## Try the built-in examples

```sh
python3 -I mcp-wire-check.py --demo
```

```text
rounded ID: DIFF number changed at "/order_id"
nested ID: DIFF number changed at "/filter/0/order_id"
schema: DIFF number changed at "/definitions/huge/const"
same number: MATCH
```

The demo exits 0 when it detects all three changes and accepts the equivalent numbers. For real comparisons, any difference exits 1.

## Compare an AG-UI stream with an MCP request

You can check a streamed tool call without extracting its name or joining argument fragments by hand. Use a synthetic example first. In a new directory with the script, run the following commands in a POSIX shell.

```sh
cat > run.sse <<'SSE'
data: {"type":"TOOL_CALL_START","toolCallId":"c1","toolCallName":"lookup"}

data: {"type":"TOOL_CALL_ARGS","toolCallId":"c1","delta":"{\"order_id\":9007199"}

data: {"type":"TOOL_CALL_ARGS","toolCallId":"c1","delta":"254740993}"}

data: {"type":"TOOL_CALL_END","toolCallId":"c1"}

SSE
printf '%s\n' '{"jsonrpc":"2.0","id":42,"method":"tools/call","params":{"name":"lookup","arguments":{"order_id":9007199254740992}}}' > outgoing.json
python3 -I mcp-wire-check.py --ag-ui --paths run.sse outgoing.json
```

It should report `DIFF number changed at "/arguments/order_id"` and exit code 1. Change the last digit in `outgoing.json` to 3 for a match.

With parallel calls, pass `--call-id c1` to select the [AG-UI tool call](https://docs.ag-ui.com/concepts/events). The MCP request ID is independent. For a stream on stdin, use `--ag-ui --call-id c1 - outgoing.json`.

- Use a UTF-8 [SSE](https://html.spec.whatwg.org/multipage/server-sent-events.html#event-stream-interpretation) capture with blank lines between events, including after the last event. The 8 MiB limit applies to the whole capture.
- This mode compares one `TOOL_CALL_START`, its `TOOL_CALL_ARGS` deltas in order, and the matching `TOOL_CALL_END`. An empty argument stream represents `{}`. It checks the tool name and the parsed argument object. It does not determine whether execution succeeded.
- An incomplete or repeated selected call, an ambiguous choice or invalid JSON exits 2. Expand compact `TOOL_CALL_CHUNK` events first. Keep production captures off public issue trackers and CI. File names and IDs passed on the command line may be visible to other processes. Omit `--paths` to keep key names out of the output.

**中文速用**　把 Agent 的事件流保存为 `run.sse`，把工具服务实际收到的请求体保存为 `outgoing.json`。上面的例子把订单号拆成两段，模拟转发后末位被改写。并行调用时用 `--call-id` 指定 AG-UI 调用 ID。脚本在本机读取文件，不上传数据。

## Compare an agent's arguments with the outgoing HTTP request

Capture the original argument text **before** parsing it into floats. For an AG-UI stream, use the capture mode above. For other formats, join only that call's argument deltas in order. On the receiving side, capture the JSON request body before parsing. Avoid re-serializing either sample in a tool that can round numbers.

Here is a synthetic example for a POSIX shell. Run it in a new directory with the script. The example creates two files.

```sh
printf '%s\n' '{"order_id":9007199254740993}' > args.json
printf '%s\n' '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"lookup","arguments":{"order_id":9007199254740992}}}' > call.json
python3 -I mcp-wire-check.py --tool lookup --paths args.json call.json
```

Expected output is `DIFF number changed at "/arguments/order_id"`. Correct the last digit in `call.json` to `3` and repeat the command. It should print `MATCH`.

## Use it in a regression check

| Inputs | Command |
| --- | --- |
| AG-UI event stream, then a JSON-RPC request | `python3 -I mcp-wire-check.py --ag-ui run.sse outgoing.json` |
| Argument object, then a JSON-RPC request | `python3 -I mcp-wire-check.py --tool lookup args.json call.json` |
| Two JSON-RPC requests | `python3 -I mcp-wire-check.py --calls incoming.json outgoing.json` |
| Two tool schemas or other JSON values | `python3 -I mcp-wire-check.py schema.json roundtrip.json` |

Use `-` for one input on stdin. In a shell pipeline, enable `pipefail` if your shell supports it so a failed capture also fails the job. Keep captures private. The default output omits payload values and field names. `--paths` shows the first differing JSON Pointer and can reveal sensitive keys. The name given to `--tool` can appear in process listings.

- **0** means the compared values match. It says nothing about a lossy conversion that happened before both captures.
- **1** means a value, type, key or array length changed. Objects can be reordered. Arrays are positional. The numbers `1`, `1.0` and `1e0` compare equal, while `"1"` and `true` remain distinct.
- **2** means the inputs could not be compared. JSON inputs must each contain one UTF-8 JSON value. Each input file is limited to 8 MiB. It rejects duplicate keys, non-finite numbers and malformed input.

Call mode checks the tool name and argument object. It requires a JSON-RPC 2.0 `tools/call` request with a string or integer ID. The ID, transport metadata and other request fields are excluded from comparison. Omitted arguments count as `{}`. Pointers in call mode are relative to the compared pair of fields, `name` and `arguments`. The check compares values. It does not validate every MCP field or compare raw bytes.

## GitHub Actions

The pinned Action supports JSON requests, arguments and schemas. Use the Python CLI for SSE input.

Copy this job into a workflow under `jobs`. It uses synthetic data and needs no checkout, API keys or model. Change the second order ID to `9007199254740992` to see a failing check.

把下面的任务放进工作流的 `jobs` 下即可试跑。接入自己的测试时，用测试程序写出的两份合成请求替换第一步。请把真实业务数据留在本地。

```yaml
  check-mcp:
    runs-on: ubuntu-24.04
    permissions: {}
    steps:
      - name: Prepare two synthetic requests
        run: |
          printf '%s\n' '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"lookup","arguments":{"order_id":9007199254740993}}}' > before.json
          printf '%s\n' '{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"lookup","arguments":{"order_id":9007199254740993}}}' > after.json
      - uses: po-et/po-et/mcp-wire-check@2f90d9315c4a4f91eb5049751f32014f7b8328b3
        id: wire
        with:
          expected: before.json
          received: after.json
```

For your own regression, have your test write two files relative to the workspace. Use Bash and Python 3 on the runner.

- **Two MCP requests** — the default `calls` mode compares the tool name and arguments. The JSON-RPC request IDs can differ.
- **Raw arguments and an MCP request** — add `mode: arguments` and `tool: lookup` under `with`. Use your original argument object as `expected`.
- **Two schemas or other JSON documents** — add `mode: json` for a full value comparison.

Only a match passes. A subsequent step with `if: always()` can read `steps.wire.outputs.result` to distinguish `match`, `different` and `invalid`. Keep secrets out of file names, tool names and fixtures. The runner can show inputs in logs, and differences include JSON paths.

[See the tested workflow](https://github.com/po-et/po-et/blob/2a47030bc7a89b79028405d89f0dd5cc785fdc5e/.github/workflows/verify-mcp-wire.yml) and [its run](https://github.com/po-et/po-et/actions/runs/52555905324/job/162610140981) for examples of all three outcomes.

## Evidence behind the examples

- **Runtime forwarding.** The order IDs come from a loopback HTTP reproduction for [CopilotKit #8977](https://github.com/CopilotKit/CopilotKit/pull/8977). Compare the [original request bodies](https://github.com/po-et/CopilotKit/actions/runs/52418236442/job/162147226817) with the [candidate results](https://github.com/po-et/CopilotKit/actions/runs/52420869477/job/162156191596). These were synthetic orders. The runtime fix is under review. The SSE example above replays the argument values with synthetic event envelopes.
- **Schema round-tripping.** The exponent pair comes from a [regression in mcp-go v1.6.0](https://github.com/mark3labs/mcp-go/blob/077651fd11326d4e6e7cfbf2382bf4b4a6f0a995/mcp/tool_schema_roundtrip_regression_test.go#L20-L30) covered by [#1008](https://github.com/mark3labs/mcp-go/pull/1008). A schema comparison can distinguish `1e400` from `1e399` without implying that an individual runtime accepts numbers that large in a tool call.
