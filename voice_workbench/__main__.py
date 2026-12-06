"""Command-line entry point for audio jobs and MCP stdio."""

import argparse
import json
import sys
import traceback

from . import __version__, tools


PROTOCOL_VERSIONS = {"2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25"}
LATEST_SUPPORTED = "2025-11-25"
MAX_LINE = 1024 * 1024


class ProtocolError(Exception):
    def __init__(self, code, message):
        self.code = code
        super().__init__(message)


def request(method, params):
    if method == "initialize":
        version = params.get("protocolVersion")
        if not isinstance(version, str):
            raise ProtocolError(-32602, "initialize requires protocolVersion.")
        return {"protocolVersion": version if version in PROTOCOL_VERSIONS else LATEST_SUPPORTED,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "open-voice-workbench", "version": __version__}}
    if method == "ping":
        return {}
    if method == "tools/list":
        return {"tools": tools.describe()}
    if method == "tools/call":
        try:
            result = tools.call(params.get("name"), params.get("arguments", {}))
        except (ValueError, OSError) as error:
            return {"isError": True, "content": [{"type": "text", "text": str(error)}]}
        return {
            "content": [{"type": "text", "text": json.dumps(result, ensure_ascii=False)}],
            "structuredContent": result,
        }
    raise ProtocolError(-32601, f"Unknown method: {method}")


def respond(line):
    request_id = None
    try:
        try:
            message = json.loads(line)
        except (ValueError, UnicodeError) as error:
            raise ProtocolError(-32700, "Invalid JSON.") from error
        if (not isinstance(message, dict) or message.get("jsonrpc") != "2.0"
                or not isinstance(message.get("method"), str)):
            raise ProtocolError(-32600, "Invalid request.")
        if "id" not in message:
            return None
        if type(message["id"]) not in {str, int}:
            raise ProtocolError(-32600, "Request ID must be a string or an integer.")
        request_id = message["id"]
        params = message.get("params", {})
        if not isinstance(params, dict):
            raise ProtocolError(-32602, "params must be an object.")
        result = request(message["method"], params)
        return {"jsonrpc": "2.0", "id": request_id, "result": result}
    except ProtocolError as error:
        return {"jsonrpc": "2.0", "id": request_id,
                "error": {"code": error.code, "message": str(error)}}
    except Exception:
        traceback.print_exc(file=sys.stderr)
        return {"jsonrpc": "2.0", "id": request_id,
                "error": {"code": -32603, "message": "Internal server error."}}


def serve():
    while line := sys.stdin.buffer.readline(MAX_LINE + 1):
        if len(line) > MAX_LINE:
            while line and not line.endswith(b"\n"):
                line = sys.stdin.buffer.readline(MAX_LINE + 1)
            answer = {"jsonrpc": "2.0", "id": None,
                      "error": {"code": -32700, "message": "Message exceeds 1 MiB."}}
        else:
            answer = respond(line)
        if answer is not None:
            print(json.dumps(answer, allow_nan=False), flush=True)


def main():
    parser = argparse.ArgumentParser(prog="open-voice-workbench")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("mcp", help="Start the MCP stdio server")
    commands.add_parser("status", help="Show available local engines")
    commands.add_parser("tools", help="Show tool names and argument schemas")
    commands.add_parser("setup-bengali", help="Download the licensed Bengali model files")
    invoke = commands.add_parser("call", help="Run one tool and print the output as JSON")
    invoke.add_argument("name", choices=tools.TOOLS)
    invoke.add_argument("arguments", nargs="?", default="{}", help="JSON object or '-' for stdin")
    args = parser.parse_args()
    if args.command == "mcp":
        serve()
        return
    try:
        if args.command == "status":
            result = tools.call("audio_status", {})
        elif args.command == "tools":
            result = tools.describe()
        elif args.command == "setup-bengali":
            from . import bengali_models
            result = bengali_models.install()
        else:
            arguments = json.load(sys.stdin) if args.arguments == "-" else json.loads(args.arguments)
            result = tools.call(args.name, arguments)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
