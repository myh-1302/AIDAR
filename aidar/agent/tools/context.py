"""Runtime context for tool construction."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Protocol, runtime_checkable


@dataclass(frozen=True)
#每次处理消息时传（频繁，管当前这次请求），不可变的，每次请求新建
class RequestContext:
    """Per-request context injected into tools at message-processing time."""
    channel: str
    chat_id: str
    message_id: str | None = None
    session_key: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

#让 Protocol 支持 isinstance 运行时检查。
@runtime_checkable
#协议：工具想接收 RequestContext 就实现这个，Protocol定义"有这个方法就行"的接口，不绑继承关系，ABC 要求显式继承，Protocol 只看结构（鸭子类型）。
#鸭子类型，运行时检查
class ContextAware(Protocol):
    def set_context(self, ctx: RequestContext) -> None:
        ...


@dataclass
#创建工具时传（一次性，管整个工具生命周期），可变的，创建时一次性注入
class ToolContext:
    config: Any
    workspace: str
    bus: Any | None = None
    subagent_manager: Any | None = None
    cron_service: Any | None = None
    sessions: Any | None = None
    file_state_store: Any = field(default=None)
    provider_snapshot_loader: Callable[[], Any] | None = None
    image_generation_provider_configs: dict[str, Any] | None = None
    timezone: str = "UTC"
#框架按"能力"分发逻辑，工具按需实现，互不污染。