"""Types used by the MCP compatibility layer."""

from __future__ import annotations

from dataclasses import dataclass

INVALID_PARAMS = -32602


@dataclass
class ToolAnnotations:
    read_only_hint: bool | None = None
    destructive_hint: bool | None = None
    idempotent_hint: bool | None = None
    open_world_hint: bool | None = None

    def as_dict(self) -> dict[str, bool]:
        out: dict[str, bool] = {}
        for attr, key in (
            ("read_only_hint", "readOnlyHint"),
            ("destructive_hint", "destructiveHint"),
            ("idempotent_hint", "idempotentHint"),
            ("open_world_hint", "openWorldHint"),
        ):
            value = getattr(self, attr)
            if value is not None:
                out[key] = value
        return out
