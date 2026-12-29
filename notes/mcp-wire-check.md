# Did the tool get the same ID?

An agent asked for order `9007199254740993`. The server received `9007199254740992`. Both are valid JSON numbers. A comparison that first converts both values to binary64 can miss the change.

[Download the Python script](https://raw.githubusercontent.com/po-et/po-et/main/notes/mcp-wire-check.py) and save it as `mcp-wire-check.py`. It uses only the Python standard library. It does not call an LLM, contact an MCP server, or execute the tool.

**中文速用**　保存脚本，运行 `python3 -I mcp-wire-check.py --demo`。用自己的样本时，把模型生成的原始参数保存为 `args.json`，把 MCP 服务接收到的完整请求保存为 `call.json`，再运行 `python3 -I mcp-wire-check.py --tool lookup args.json call.json`，将 `lookup` 换成实际工具名。退出码 0 表示相同，1 表示不同，2 表示输入有问题。请在本地保留原始数据，不要上传业务请求。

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

## Compare an agent's arguments with the outgoing HTTP request

Capture the original argument text **before** parsing it into floats. For a streamed call, join only that call's argument deltas in order. On the receiving side, capture the JSON request body before parsing. Avoid re-serializing either sample in a tool that can round numbers.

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
| Argument object, then a JSON-RPC request | `python3 -I mcp-wire-check.py --tool lookup args.json call.json` |
| Two JSON-RPC requests | `python3 -I mcp-wire-check.py --calls incoming.json outgoing.json` |
| Two tool schemas or other JSON values | `python3 -I mcp-wire-check.py schema.json roundtrip.json` |

Use `-` for one input on stdin. In a shell pipeline, enable `pipefail` if your shell supports it so a failed capture also fails the job. Keep captures private. The default output omits payload values and field names. `--paths` shows the first differing JSON Pointer and can reveal sensitive keys. The name given to `--tool` can appear in process listings.

- **0** means the compared values match. It says nothing about a lossy conversion that happened before both captures.
- **1** means a value, type, key or array length changed. Objects can be reordered. Arrays are positional. The numbers `1`, `1.0` and `1e0` compare equal, while `"1"` and `true` remain distinct.
- **2** means the inputs could not be compared. The script requires one UTF-8 JSON value per input, at most 8 MiB each. It rejects duplicate keys, non-finite numbers and malformed input.

Call mode checks the tool name and argument object. It requires a JSON-RPC 2.0 `tools/call` request with a string or integer ID. The ID, transport metadata and other request fields are excluded from comparison. Omitted arguments count as `{}`. Pointers in call mode are relative to the compared pair of fields, `name` and `arguments`. The check compares values. It does not validate every MCP field or compare raw bytes.

## Evidence behind the examples

- **Runtime forwarding.** The order IDs come from a loopback HTTP reproduction for [CopilotKit #8977](https://github.com/CopilotKit/CopilotKit/pull/8977). Compare the [original request bodies](https://github.com/po-et/CopilotKit/actions/runs/52418236442/job/162147226817) with the [candidate results](https://github.com/po-et/CopilotKit/actions/runs/52420869477/job/162156191596). These were synthetic orders. The runtime fix is under review.
- **Schema round-tripping.** The exponent pair comes from a [regression in mcp-go v1.6.0](https://github.com/mark3labs/mcp-go/blob/077651fd11326d4e6e7cfbf2382bf4b4a6f0a995/mcp/tool_schema_roundtrip_regression_test.go#L20-L30) covered by [#1008](https://github.com/mark3labs/mcp-go/pull/1008). A schema comparison can distinguish `1e400` from `1e399` without implying that an individual runtime accepts numbers that large in a tool call.
