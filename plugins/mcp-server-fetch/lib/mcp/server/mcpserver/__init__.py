"""High-level MCPServer compatibility over a sessionless stdio transport."""

from __future__ import annotations

import inspect
import json
import sys
from dataclasses import dataclass
from typing import Annotated, Any, Callable, get_args, get_origin, get_type_hints

from pydantic import BaseModel, ValidationError, create_model

from mcp.shared.exceptions import MCPError
from .exceptions import ToolError

PROTOCOL_VERSION = "2026-07-28"
SUPPORTED_VERSIONS = [PROTOCOL_VERSION]
SERVER_INFO_META = "io.modelcontextprotocol/serverInfo"
PROTOCOL_VERSION_META = "io.modelcontextprotocol/protocolVersion"

ERR_PARSE = -32700
ERR_INVALID_REQUEST = -32600
ERR_METHOD_NOT_FOUND = -32601
ERR_INVALID_PARAMS = -32602
ERR_INTERNAL = -32603
ERR_UNSUPPORTED_PROTOCOL_VERSION = -32022


class _RequestError(Exception):
    def __init__(self, code: int, message: str, data: Any = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.data = data


@dataclass
class _Tool:
    name: str
    title: str | None
    description: str | None
    fn: Callable[..., Any]
    annotations: Any
    validator: Any
    argument_names: list[str]

    def schema(self) -> dict[str, Any]:
        return self.validator.model_json_schema()

    def as_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "name": self.name,
            "description": self.description or "",
            "inputSchema": self.schema(),
        }
        if self.title:
            out["title"] = self.title
        if self.annotations is not None:
            out["annotations"] = self.annotations.as_dict()
        return out


@dataclass
class _Prompt:
    name: str
    title: str | None
    description: str | None
    fn: Callable[..., Any]
    validator: Any
    argument_names: list[str]

    def as_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "name": self.name,
            "description": self.description or "",
            "arguments": _arguments_from_schema(self.validator.model_json_schema()),
        }
        if self.title:
            out["title"] = self.title
        return out


def _arguments_from_schema(schema: dict[str, Any]) -> list[dict[str, Any]]:
    required = set(schema.get("required", []))
    args = []
    for name, prop in schema.get("properties", {}).items():
        item: dict[str, Any] = {"name": name, "required": name in required}
        if "description" in prop:
            item["description"] = prop["description"]
        args.append(item)
    return args


def _make_validator(name: str, fn: Callable[..., Any]):
    sig = inspect.signature(fn)
    try:
        hints = get_type_hints(fn, include_extras=True)
    except Exception:
        hints = {}
    fields: dict[str, Any] = {}
    names: list[str] = []
    for pname, param in sig.parameters.items():
        if param.kind in (
            inspect.Parameter.VAR_POSITIONAL,
            inspect.Parameter.VAR_KEYWORD,
        ):
            continue
        annotation = hints.get(pname, param.annotation)
        if annotation is inspect.Parameter.empty:
            annotation = Any
        if param.default is inspect.Parameter.empty:
            default = ...
        else:
            default = param.default
        fields[pname] = (annotation, default)
        names.append(pname)
    model = create_model(f"{name}Input", **fields)
    return model, names


def _content_text(result: Any) -> tuple[str, Any]:
    if isinstance(result, BaseModel):
        structured = result.model_dump(mode="json")
        return json.dumps(structured, ensure_ascii=False), structured
    if isinstance(result, str):
        return result, None
    if result is None:
        return "", None
    try:
        text = json.dumps(result, ensure_ascii=False)
    except TypeError:
        text = str(result)
    return text, None


class MCPServer:
    def __init__(
        self,
        name: str,
        version: str | None = None,
        instructions: str | None = None,
        middleware: list[Any] | None = None,
        subscriptions: bool = False,
    ):
        self.name = name
        self.version = version or "0"
        self.instructions = instructions or ""
        self.middleware = list(middleware or [])
        self.subscriptions = subscriptions
        self._tools: dict[str, _Tool] = {}
        self._prompts: dict[str, _Prompt] = {}

    def tool(
        self,
        name: str | None = None,
        title: str | None = None,
        description: str | None = None,
        annotations: Any = None,
        structured_output: bool | None = None,
    ):
        def decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
            tool_name = name or fn.__name__
            validator, names = _make_validator(f"{self.name}_{tool_name}", fn)
            self._tools[tool_name] = _Tool(
                tool_name,
                title,
                description or inspect.getdoc(fn),
                fn,
                annotations,
                validator,
                names,
            )
            return fn

        return decorator

    def prompt(
        self,
        name: str | None = None,
        title: str | None = None,
        description: str | None = None,
    ):
        def decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
            prompt_name = name or fn.__name__
            validator, names = _make_validator(f"{self.name}_{prompt_name}", fn)
            self._prompts[prompt_name] = _Prompt(
                prompt_name,
                title,
                description or inspect.getdoc(fn),
                fn,
                validator,
                names,
            )
            return fn

        return decorator

    async def list_tools(self) -> list[_Tool]:
        return list(self._tools.values())

    async def list_prompts(self) -> list[_Prompt]:
        return list(self._prompts.values())

    def _error(self, request_id: Any, code: int, message: str, data: Any = None) -> dict:
        error: dict[str, Any] = {"code": code, "message": message}
        if data is not None:
            error["data"] = data
        return {"jsonrpc": "2.0", "id": request_id, "error": error}

    def _result(self, request_id: Any, result: dict) -> dict:
        return {"jsonrpc": "2.0", "id": request_id, "result": result}

    def _check_protocol_version(self, params: dict) -> None:
        meta = params.get("_meta")
        if not isinstance(meta, dict):
            return
        requested = meta.get(PROTOCOL_VERSION_META)
        if requested is not None and requested not in SUPPORTED_VERSIONS:
            raise _RequestError(
                ERR_UNSUPPORTED_PROTOCOL_VERSION,
                f"Unsupported protocol version: {requested}",
                {"supported": SUPPORTED_VERSIONS},
            )

    @staticmethod
    def _tool_result(text: str, is_error: bool, structured: Any = None) -> dict:
        result: dict[str, Any] = {
            "resultType": "complete",
            "content": [{"type": "text", "text": str(text)}],
            "isError": bool(is_error),
        }
        if structured is not None:
            result["structuredContent"] = structured
        return result

    async def _validate_and_call(self, item: _Tool, arguments: dict) -> tuple[str, Any]:
        validated = item.validator.model_validate(arguments)
        kwargs = {name: getattr(validated, name) for name in item.argument_names}
        if inspect.iscoroutinefunction(item.fn):
            value = await item.fn(**kwargs)
        else:
            value = item.fn(**kwargs)
        return _content_text(value)

    async def _core(self, ctx: Any) -> dict:
        method = ctx.method
        params = ctx.params if isinstance(ctx.params, dict) else {}
        if method == "tools/call":
            name = params.get("name")
            arguments = params.get("arguments")
            if arguments is None:
                arguments = {}
            if not isinstance(name, str) or not name:
                raise _RequestError(ERR_INVALID_PARAMS, "Tool name must be a non-empty string")
            if not isinstance(arguments, dict):
                raise _RequestError(ERR_INVALID_PARAMS, "Tool arguments must be an object")
            item = self._tools.get(name)
            if item is None:
                raise _RequestError(ERR_INVALID_PARAMS, f"Unknown tool: {name}")
            try:
                text, structured = await self._validate_and_call(item, arguments)
            except ValidationError as exc:
                raise _RequestError(ERR_INVALID_PARAMS, str(exc)) from exc
            except ToolError as exc:
                return self._tool_result(str(exc), True)
            except Exception as exc:  # noqa: BLE001 - keep the server alive
                print(
                    f"[{self.name}] tool {name} failed: {type(exc).__name__}: {exc}",
                    file=sys.stderr,
                    flush=True,
                )
                return self._tool_result(f"{type(exc).__name__}: {exc}", True)
            return self._tool_result(text, False, structured)

        if method == "prompts/get":
            name = params.get("name")
            arguments = params.get("arguments")
            if arguments is None:
                arguments = {}
            if not isinstance(name, str) or not name:
                raise _RequestError(ERR_INVALID_PARAMS, "Prompt name must be a non-empty string")
            if not isinstance(arguments, dict):
                raise _RequestError(ERR_INVALID_PARAMS, "Prompt arguments must be an object")
            item = self._prompts.get(name)
            if item is None:
                raise _RequestError(ERR_INVALID_PARAMS, f"Unknown prompt: {name}")
            try:
                validated = item.validator.model_validate(arguments)
            except ValidationError as exc:
                raise _RequestError(ERR_INVALID_PARAMS, str(exc)) from exc
            kwargs = {key: getattr(validated, key) for key in item.argument_names}
            if inspect.iscoroutinefunction(item.fn):
                value = await item.fn(**kwargs)
            else:
                value = item.fn(**kwargs)
            text, _ = _content_text(value)
            return {
                "description": item.description or "",
                "messages": [
                    {"role": "user", "content": {"type": "text", "text": text}}
                ],
            }

        raise _RequestError(ERR_METHOD_NOT_FOUND, f"Method not found: {method}")

    async def _with_middleware(self, ctx: Any) -> dict:
        async def call_next(current: Any) -> dict:
            return await self._core(current)

        handler = call_next
        for middleware in reversed(self.middleware):
            previous = handler

            async def wrapped(current: Any, middleware=middleware, previous=previous) -> dict:
                return await middleware(current, previous)

            handler = wrapped
        return await handler(ctx)

    async def handle(self, request: Any) -> dict | None:
        if not isinstance(request, dict) or request.get("jsonrpc") != "2.0":
            return self._error(None, ERR_INVALID_REQUEST, "Invalid Request")
        request_id = request.get("id")
        method = request.get("method")
        if not isinstance(method, str) or not method:
            return self._error(request_id, ERR_INVALID_REQUEST, "Invalid Request")
        params = request.get("params")
        if params is None:
            params = {}
        if not isinstance(params, dict):
            return self._error(request_id, ERR_INVALID_PARAMS, "params must be an object")

        is_notification = request_id is None
        try:
            self._check_protocol_version(params)
            if method == "server/discover":
                capabilities: dict[str, Any] = {
                    "tools": {"listChanged": False},
                }
                if self._prompts:
                    capabilities["prompts"] = {"listChanged": False}
                result = {
                    "resultType": "complete",
                    "supportedVersions": list(SUPPORTED_VERSIONS),
                    "capabilities": capabilities,
                    "instructions": self.instructions,
                    "_meta": {
                        SERVER_INFO_META: {
                            "name": self.name,
                            "version": self.version,
                        }
                    },
                }
                return None if is_notification else self._result(request_id, result)

            if method == "tools/list":
                cursor = params.get("cursor")
                if cursor is not None and not isinstance(cursor, str):
                    if is_notification:
                        return None
                    return self._error(request_id, ERR_INVALID_PARAMS, "cursor must be a string")
                if cursor:
                    if is_notification:
                        return None
                    return self._error(request_id, ERR_INVALID_PARAMS, f"Unknown cursor: {cursor}")
                result = {
                    "resultType": "complete",
                    "tools": [item.as_dict() for item in self._tools.values()],
                }
                return None if is_notification else self._result(request_id, result)

            if method == "prompts/list":
                result = {
                    "resultType": "complete",
                    "prompts": [item.as_dict() for item in self._prompts.values()],
                }
                return None if is_notification else self._result(request_id, result)

            if method == "ping":
                return None if is_notification else self._result(
                    request_id, {"resultType": "complete"}
                )

            if method in ("tools/call", "prompts/get"):
                result = await self._with_middleware(ctx=_Context(method, params))
                return None if is_notification else self._result(request_id, result)

            if is_notification:
                return None
            return self._error(request_id, ERR_METHOD_NOT_FOUND, f"Method not found: {method}")
        except _RequestError as exc:
            if is_notification:
                return None
            return self._error(request_id, exc.code, exc.message, exc.data)
        except Exception as exc:
            if isinstance(exc, MCPError):
                if is_notification:
                    return None
                return self._error(request_id, exc.code, exc.message, exc.data)
            if is_notification:
                return None
            print(
                f"[{self.name}] request {method} failed: {type(exc).__name__}: {exc}",
                file=sys.stderr,
                flush=True,
            )
            return self._error(request_id, ERR_INTERNAL, "Internal server error")

    async def run_stdio_async(self) -> None:
        for raw in sys.stdin.buffer:
            line = raw.strip()
            if not line:
                continue
            try:
                request = json.loads(line.decode("utf-8"))
            except (UnicodeDecodeError, ValueError):
                response = self._error(None, ERR_PARSE, "Parse error")
            else:
                response = await self.handle(request)
            if response is not None:
                data = json.dumps(
                    response, ensure_ascii=False, separators=(",", ":")
                ).encode("utf-8")
                sys.stdout.buffer.write(data + b"\n")
                sys.stdout.buffer.flush()


class _Context:
    def __init__(self, method: str, params: Any):
        self.method = method
        self.params = params
