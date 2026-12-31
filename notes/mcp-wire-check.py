#!/usr/bin/env python3
"""Compare JSON captures without rounding MCP arguments through binary floats."""

import argparse
import json
from io import StringIO
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path

LIMIT = 8 * 1024 * 1024


class InputError(ValueError):
    """Only fixed, non-sensitive messages may be printed to the caller."""


def reject_constant(_):
    raise InputError("non-finite number")


def unique_keys(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise InputError("duplicate key")
        obj[key] = value
    return obj


def parse(data):
    return json.loads(
        data.decode("utf-8"),
        parse_int=Decimal,
        parse_float=Decimal,
        parse_constant=reject_constant,
        object_pairs_hook=unique_keys,
    )


def read_capture(path):
    if path == "-":
        data = sys.stdin.buffer.read(LIMIT + 1)
    else:
        with Path(path).open("rb") as stream:
            data = stream.read(LIMIT + 1)
    if len(data) > LIMIT:
        raise InputError("input too large")
    return data


def valid_id(value):
    return isinstance(value, str) or (
        isinstance(value, Decimal) and value == value.to_integral_value()
    )


def call_fields(request):
    if not (
        isinstance(request, dict)
        and request.get("jsonrpc") == "2.0"
        and request.get("method") == "tools/call"
        and valid_id(request.get("id"))
    ):
        raise InputError("expected a tools/call request")
    params = request.get("params")
    if not isinstance(params, dict) or not isinstance(params.get("name"), str):
        raise InputError("expected a tool name")
    if not params["name"].strip():
        raise InputError("empty tool name")
    arguments = params.get("arguments", {})
    if not isinstance(arguments, dict):
        raise InputError("expected an argument object")
    return {"name": params["name"], "arguments": arguments}


def sse_data(capture):
    # Split only on SSE line endings. Unicode separators may occur in JSON.
    text = capture.decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
    fields = []
    for record in StringIO(text):
        line = record.removesuffix("\n")
        if not line:
            if fields:
                yield "\n".join(fields)
                fields = []
            continue
        field, _, value = line.partition(":")
        if field == "data":
            fields.append(value.removeprefix(" "))
    if fields:
        raise InputError("unterminated SSE event")


def agent_call(capture, selected):
    call_id = name = None
    chunks = []
    complete = False
    done = False
    for data in sse_data(capture):
        if not data:
            continue
        if done:
            raise InputError("data after end of stream")
        if data == "[DONE]":
            done = True
            continue
        event = parse(data.encode("utf-8"))
        if not isinstance(event, dict) or not isinstance(event.get("type"), str):
            raise InputError("expected an AG-UI event")
        kind = event["type"]
        if kind in ("RUN_STARTED", "RUN_FINISHED", "RUN_ERROR") and call_id is not None and not complete:
            raise InputError("tool call crosses a run boundary")
        if kind == "TOOL_CALL_CHUNK":
            raise InputError("expand TOOL_CALL_CHUNK to START/ARGS/END first")
        if kind not in ("TOOL_CALL_START", "TOOL_CALL_ARGS", "TOOL_CALL_END"):
            continue
        ident = event.get("toolCallId")
        if not isinstance(ident, str) or not ident.strip():
            raise InputError("missing toolCallId")
        if selected is not None and ident != selected:
            continue
        if call_id is not None and ident != call_id:
            raise InputError("multiple calls, choose one with --call-id")
        if kind == "TOOL_CALL_START":
            if call_id is not None:
                raise InputError("repeated tool call ID")
            call_id, name = ident, event.get("toolCallName")
            if not isinstance(name, str) or not name.strip():
                raise InputError("missing toolCallName")
        elif call_id is None or complete:
            raise InputError("out-of-order tool call event")
        elif kind == "TOOL_CALL_ARGS":
            if not isinstance(event.get("delta"), str):
                raise InputError("expected an argument delta string")
            chunks.append(event["delta"])
        else:
            complete = True
    if not complete:
        raise InputError("no complete matching tool call")
    raw = "".join(chunks)
    arguments = parse(raw.encode("utf-8")) if raw else {}
    if not isinstance(arguments, dict):
        raise InputError("expected an argument object")
    return {"name": name, "arguments": arguments}


def first_difference(left, right, path=()):
    if type(left) is not type(right):
        return "type changed", path
    if isinstance(left, dict):
        for key, value in left.items():
            if key not in right:
                return "missing key", path + (key,)
            diff = first_difference(value, right[key], path + (key,))
            if diff:
                return diff
        for key in right:
            if key not in left:
                return "extra key", path + (key,)
    elif isinstance(left, list):
        if len(left) != len(right):
            return "array length changed", path
        for index, (a, b) in enumerate(zip(left, right)):
            diff = first_difference(a, b, path + (index,))
            if diff:
                return diff
    elif left != right:
        return ("number changed" if isinstance(left, Decimal) else "value changed"), path
    return None


def describe(diff, show_path):
    if not diff:
        return "MATCH"
    reason, path = diff
    if not show_path:
        return "DIFF " + reason
    parts = (str(key).replace("~", "~0").replace("/", "~1") for key in path)
    pointer = "".join("/" + part for part in parts)
    return "DIFF " + reason + " at " + json.dumps(pointer)


def demo():
    cases = [
        ("rounded ID", b'{"order_id":9007199254740993}', b'{"order_id":9007199254740992}', True),
        ("nested ID", b'{"filter":[{"order_id":9223372036854775807}]}',
         b'{"filter":[{"order_id":9223372036854776000}]}', True),
        ("schema", b'{"definitions":{"huge":{"const":1e400}}}',
         b'{"definitions":{"huge":{"const":1e399}}}', True),
        ("same number", b'{"qty":1}', b'{"qty":1.0}', False),
    ]
    for label, before, after, changed in cases:
        diff = first_difference(parse(before), parse(after))
        print(f"{label}: {describe(diff, True)}")
        if bool(diff) != changed:
            return 1
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--demo", action="store_true", help="replay built-in examples")
    mode.add_argument("--ag-ui", action="store_true", help="compare an AG-UI SSE capture to an MCP request")
    parser.add_argument("--call-id", help="select one AG-UI toolCallId in a multi-call capture")
    mode.add_argument("--calls", action="store_true", help="compare two tools/call requests")
    mode.add_argument(
        "--tool", metavar="NAME", help="compare an argument object to a tools/call request"
    )
    parser.add_argument(
        "--paths", action="store_true", help="show the first JSON Pointer (may expose keys)"
    )
    parser.add_argument(
        "files", nargs="*", help="two captures, expected then received. Use - once for stdin"
    )
    args = parser.parse_args()
    if args.call_id is not None and (not args.ag_ui or not args.call_id.strip()):
        parser.error("--call-id requires --ag-ui and a nonempty ID")
    if args.demo:
        if args.files:
            parser.error("--demo takes no files")
        return demo()
    if len(args.files) != 2 or args.files.count("-") > 1:
        parser.error("provide two files, at most one from stdin")

    if args.tool is not None and not args.tool.strip():
        parser.error("--tool requires a nonempty name")
    side = "expected"
    try:
        data = read_capture(args.files[0])
        left = agent_call(data, args.call_id) if args.ag_ui else parse(data)
        if args.calls:
            left = call_fields(left)
        elif args.tool is not None:
            if not isinstance(left, dict):
                raise InputError("expected an argument object")
            left = {"name": args.tool, "arguments": left}
        side = "received"
        right = parse(read_capture(args.files[1]))
        if args.ag_ui or args.calls or args.tool is not None:
            right = call_fields(right)
        side = "comparison"
        diff = first_difference(left, right)
    except InputError as exc:
        print(f"ERROR {side}: {exc}", file=sys.stderr)
        return 2
    except json.JSONDecodeError as exc:
        print(f"ERROR {side}: invalid JSON at {exc.lineno}:{exc.colno}", file=sys.stderr)
        return 2
    except (ValueError, OSError, InvalidOperation, RecursionError) as exc:
        print(f"ERROR {side}: {type(exc).__name__}", file=sys.stderr)
        return 2

    print(describe(diff, args.paths))
    return int(diff is not None)


if __name__ == "__main__":
    sys.exit(main())
