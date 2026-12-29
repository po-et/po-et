#!/usr/bin/env python3
"""Compare JSON captures without rounding MCP arguments through binary floats."""

import argparse
import json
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


def read_json(path):
    if path == "-":
        data = sys.stdin.buffer.read(LIMIT + 1)
    else:
        with Path(path).open("rb") as stream:
            data = stream.read(LIMIT + 1)
    if len(data) > LIMIT:
        raise InputError("input too large")
    return parse(data)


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
    mode.add_argument("--calls", action="store_true", help="compare two tools/call requests")
    mode.add_argument(
        "--tool", metavar="NAME", help="compare an argument object to a tools/call request"
    )
    parser.add_argument(
        "--paths", action="store_true", help="show the first JSON Pointer (may expose keys)"
    )
    parser.add_argument(
        "files", nargs="*", help="expected and received JSON files. Use - once for stdin"
    )
    args = parser.parse_args()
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
        left = read_json(args.files[0])
        if args.calls:
            left = call_fields(left)
        elif args.tool is not None:
            if not isinstance(left, dict):
                raise InputError("expected an argument object")
            left = {"name": args.tool, "arguments": left}
        side = "received"
        right = read_json(args.files[1])
        if args.calls or args.tool is not None:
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
