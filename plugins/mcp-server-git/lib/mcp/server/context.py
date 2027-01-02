"""Request context passed through the server middleware chain."""

from __future__ import annotations

from typing import Any, Awaitable, Callable, Generic, Protocol, TypeVar

T1 = TypeVar("T1")
T2 = TypeVar("T2")


class ServerRequestContext(Generic[T1, T2]):
    def __init__(self, method: str, params: Any):
        self.method = method
        self.params = params


HandlerResult = Any
CallNext = Callable[[ServerRequestContext[Any, Any]], Awaitable[HandlerResult]]
class ServerMiddleware(Protocol, Generic[T1]):
    def __call__(
        self,
        ctx: ServerRequestContext[Any, Any],
        call_next: CallNext,
    ) -> Awaitable[HandlerResult]: ...
