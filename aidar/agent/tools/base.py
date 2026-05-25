"""Base class for agent tools."""
from __future__ import annotations

import typing
from abc import ABC, abstractmethod
from collections.abc import Callable
from copy import deepcopy
from typing import Any, TypeVar

if typing.TYPE_CHECKING:
    from pydantic import BaseModel

    from aidar.agent.tools.context import ToolContext
#我返回的具体类型，就是调用我的那个子类
_ToolT = TypeVar("_ToolT", bound="Tool")

#将 JSON Schema 中的类型名称映射到对应的 Python 类型。
#dict[str, type | tuple[type, ...]]是键是 str（字符串）
#值是 type | tuple[type, ...]，意思是值可以是一个 Python 类型（如 str、int），
#也可以是一个包含类型的元组（如 (int, float)）

_JSON_TYPE_MAP: dict[str, type | tuple[type, ...]] = {
    "string": str,
    "integer": int,
    "number": (int, float),
    "boolean": bool,
    "array": list,
    "object": dict,
}

#你要加校验规则，重写 validate_value；你要改 schema 定义，重写 to_json_schema。递归引擎本身不用动。
class Schema(ABC):
    """抽象基类，用于描述工具参数的 JSON Schema 片段。
    mod:aidar.agent.tools.schema 模块中
    meth:to_json_schema 和 :meth:validate_value 方法。
    类方法 :meth:validate_json_schema_value 和 :meth:fragment 是共享的校验与规范化入口。
    """

    @staticmethod
    def resolve_json_schema_type(t: Any) -> str | None:
        """从 JSON Schema 联合类型（如 ``['string', 'null']``）中选择第一个非 null 类型。"""
        if isinstance(t, list):
            return next((x for x in t if x != "null"), None)
        return t  # type: ignore[return-value]

    @staticmethod
    def subpath(path: str, key: str) -> str:
        #用于在错误消息中定位具体是哪个字段出了问题。
        return f"{path}.{key}" if path else key

    @staticmethod
    #递归校验时不走实例方法，走的是静态方法。
    def validate_json_schema_value(val: Any, schema: dict[str, Any], path: str = "") -> list[str]:
        """Validate ``val`` against a JSON Schema fragment; returns error messages (empty means valid).

        Used by :class:`Tool` and each concrete Schema's :meth:`validate_value`.
        """
        raw_type = schema.get("type")
        nullable = (isinstance(raw_type, list) and "null" in raw_type) or schema.get("nullable", False)
        t = Schema.resolve_json_schema_type(raw_type)
        label = path or "parameter"

        if nullable and val is None:
            return []
        # JSON Schema 的 integer 类型不允许布尔值，但 bool 是 int 的子类，所以需要额外检查
        if t == "integer" and (not isinstance(val, int) or isinstance(val, bool)):
            return [f"{label} should be integer"]
        if t == "number" and (
            not isinstance(val, _JSON_TYPE_MAP["number"]) or isinstance(val, bool)
        ):
            return [f"{label} should be number"]
        #处理 string、boolean、array、object 这四种类型。
        if t in _JSON_TYPE_MAP and t not in ("integer", "number") and not isinstance(val, _JSON_TYPE_MAP[t]):
            return [f"{label} should be {t}"]

        errors: list[str] = []
        #枚举约束：如果 schema 中定义了 enum，检查 val 是否在 enum 列表中。
        if "enum" in schema and val not in schema["enum"]:
            errors.append(f"{label} must be one of {schema['enum']}")
        if t in ("integer", "number"):
            if "minimum" in schema and val < schema["minimum"]:
                errors.append(f"{label} must be >= {schema['minimum']}")
            if "maximum" in schema and val > schema["maximum"]:
                errors.append(f"{label} must be <= {schema['maximum']}")
        if t == "string":
            if "minLength" in schema and len(val) < schema["minLength"]:
                errors.append(f"{label} must be at least {schema['minLength']} chars")
            if "maxLength" in schema and len(val) > schema["maxLength"]:
                errors.append(f"{label} must be at most {schema['maxLength']} chars")
        #先查缺了谁，再查传了什么。
        if t == "object":
            #有些 schema 可能没有 properties 定义，可能没有 required 定义，所以都要用 get 方法提供默认值。
            props = schema.get("properties", {})
            for k in schema.get("required", []):
                if k not in val:
                    errors.append(f"missing required {Schema.subpath(path, k)}")
            #递归验证对象属性：如果 val 是一个对象，并且 schema 定义了 properties，那么对 val 中的每个键值对进行验证。
            for k, v in val.items():
                if k in props:
                    errors.extend(Schema.validate_json_schema_value(v, props[k], Schema.subpath(path, k)))
                                  # ↑ 硬编码调类方法        ↑ props[k] 是 dict，不是 Schema 实例
        if t == "array":
            if "minItems" in schema and len(val) < schema["minItems"]:
                errors.append(f"{label} must have at least {schema['minItems']} items")
            if "maxItems" in schema and len(val) > schema["maxItems"]:
                errors.append(f"{label} must be at most {schema['maxItems']} items")
            #校验 array 类型时，对每个元素递归校验。用索引来构建错误路径，以便定位具体哪个元素出了问题。
            if "items" in schema:
                prefix = f"{path}[{{}}]" if path else "[{}]"
                for i, item in enumerate(val):
                    errors.extend(
                        Schema.validate_json_schema_value(item, schema["items"], prefix.format(i))
                    )
        return errors
    #调用时不传实例，挂在类上只是个命名空间。只看你会不会干这个活，不看你专业是什么。
    @staticmethod
    # 统一转成 dict
    def fragment(value: Any) -> dict[str, Any]:
        """Normalize a Schema instance or an existing JSON Schema dict to a fragment dict."""
        # Try to_json_schema first: Schema instances must be distinguished from dicts that are already JSON Schema
        #安全的属性查找 —— 有就返回，没有返回 None
        to_js = getattr(value, "to_json_schema", None)
        #检查一个对象是否可以当函数调用，用来确认取到的东西确实是个方法，不是同名的非函数属性。
        if callable(to_js):
            #确认是个方法后，执行它拿到结果
            return to_js()
        if isinstance(value, dict):
            return value
        raise TypeError(f"Expected schema object or dict, got {type(value).__name__}")

    @abstractmethod
    #强制子类必须实现这个方法，不实现就报错。
    def to_json_schema(self) -> dict[str, Any]:
        """Return a fragment dict compatible with :meth:`validate_json_schema_value`."""
        ...
    #validate_json_schema_value 是通用引擎，只认标准 JSON Schema 约束（type、enum、minLength 这些）
    # 但是子类可能有额外的校验逻辑，标准 JSON Schema 表达不了。
    def validate_value(self, value: Any, path: str = "") -> list[str]:
        """Validate a single value; returns error messages (empty means pass). Subclasses may override for extra rules."""
        return Schema.validate_json_schema_value(value, self.to_json_schema(), path)


class Tool(ABC):
    """Agent capability: read files, run commands, etc."""

    _TYPE_MAP = _JSON_TYPE_MAP
    #frozenset 是不可变的集合。用 frozenset 既能保护数据不被误改，又能保持 set 的 O(1) 查找速度。
    _BOOL_TRUE = frozenset(("true", "1", "yes"))
    _BOOL_FALSE = frozenset(("false", "0", "no"))

    @staticmethod
    #名字短，不用每次写 Schema.
    #子类能重写 — 如果某个 Tool 子类想改类型解析逻辑，override _resolve_type 就行
    #依赖清晰 — Tool 对外只暴露自己的方法，不直接暴露依赖 Schema 的细节
    def _resolve_type(t: Any) -> str | None:
        """Pick first non-null type from JSON Schema unions like ``['string','null']``."""
        return Schema.resolve_json_schema_type(t)

    @property
    @abstractmethod
    def name(self) -> str:
        """Tool name used in function calls."""
        ...
    #把方法伪装成属性，调用时不用加括号
    @property
    @abstractmethod
    def description(self) -> str:
        """Description of what the tool does."""
        ...

    @property
    @abstractmethod
    def parameters(self) -> dict[str, Any]:
        """JSON Schema for tool parameters."""
        ...

    @property
    def read_only(self) -> bool:
        """Whether this tool is side-effect free and safe to parallelize."""
        return False
    #只有只读且不独占的工具才允许并发。并发安全的工具可以和其他工具一起运行，而不需要担心状态冲突或资源竞争。
    #agent 想同时调多个工具提速时，先看 concurrency_safe，safe 的可以并行，不 safe 的排队串行。
    @property
    def concurrency_safe(self) -> bool:
        """Whether this tool can run alongside other concurrency-safe tools."""
        return self.read_only and not self.exclusive
    #false 就是默认不独占
    @property
    def exclusive(self) -> bool:
        """Whether this tool should run alone even if concurrency is enabled."""
        return False
    # --- Plugin metadata ---
    config_key: str = ""#配置文件对应的键名
    _plugin_discoverable: bool = True #是否允许被插件发现机制发现，默认 True
    _scopes: set[str] = {"core"} #工具所属的作用域，默认是 "core"
    # 声明自己需要哪些配置项
    @classmethod
    def config_cls(cls) -> type[BaseModel] | None:
        return None
    # 控制工具是否在当前环境下启用
    @classmethod
    def enabled(cls, ctx: ToolContext) -> bool:
        return True
    # 工厂方法：根据上下文创建工具实例
    @classmethod
    def create(cls, ctx: ToolContext) -> Tool:
        return cls()
    #每个工具的核心入口，子类必须实现
    @abstractmethod
    async def execute(self, **kwargs: Any) -> Any:
        """Run the tool; returns a string or list of content blocks."""
        ...
    #把 LLM 传来的值按 schema 声明强制转成正确的 Python 类型。处理obj
    def _cast_object(self, obj: Any, schema: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(obj, dict):
            return obj
        props = schema.get("properties", {})
        return {k: self._cast_value(v, props[k]) if k in props else v for k, v in obj.items()}
    #类型转换的入口方法，在校验之前调。
    def cast_params(self, params: dict[str, Any]) -> dict[str, Any]:
        """Apply safe schema-driven casts before validation."""
        schema = self.parameters or {}
        if schema.get("type", "object") != "object":
            return params
        return self._cast_object(params, schema)

    def _cast_value(self, val: Any, schema: dict[str, Any]) -> Any:
        t = self._resolve_type(schema.get("type"))
        #已经是正确类型 → 直接返回
        if t == "boolean" and isinstance(val, bool):
            return val
        if t == "integer" and isinstance(val, int) and not isinstance(val, bool):
            return val
        if t in self._TYPE_MAP and t not in ("boolean", "integer", "array", "object"):
            expected = self._TYPE_MAP[t]
            if isinstance(val, expected):
                return val
        #值不对，尝试修正
        #字符串数字 → 转成真正的数字
        if isinstance(val, str) and t in ("integer", "number"):
            try:
                return int(val) if t == "integer" else float(val)
            except ValueError:
                return val
        #需要 string，但不是 string → 强转
        if t == "string":
            return val if val is None else str(val)
        #字符串 boolean → 转成真正的 True/False
        if t == "boolean" and isinstance(val, str):
            low = val.lower()
            if low in self._BOOL_TRUE:
                return True
            if low in self._BOOL_FALSE:
                return False
            return val
        #数组 → 递归处理每个元素
        if t == "array" and isinstance(val, list):
            items = schema.get("items")
            return [self._cast_value(x, items) for x in val] if items else val
        ## 对象 → 递归进入 _cast_object（处理 properties）
        if t == "object" and isinstance(val, dict):
            return self._cast_object(val, schema)

        return val # 原样返回，交给后续 validate 去报错

    def validate_params(self, params: dict[str, Any]) -> list[str]:
        """Validate against JSON schema; empty list means valid."""
        if not isinstance(params, dict):
            return [f"parameters must be an object, got {type(params).__name__}"]
        #parameters必须是dict
        schema = self.parameters or {}
        #schema必须是 object 类型
        if schema.get("type", "object") != "object":
            raise ValueError(f"Schema must be object type, got {schema.get('type')!r}")
        return Schema.validate_json_schema_value(params, {**schema, "type": "object"}, "")
    #把工具转成 OpenAI 兼容的 function schema，发给 LLM 让它知道有哪些工具可用、每个工具需要什么参数。
    def to_schema(self) -> dict[str, Any]:
        """OpenAI function schema."""
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }

#一个类装饰器，作用是给 Tool 子类自动装上 parameters 属性并处理抽象方法。
def tool_parameters(schema: dict[str, Any]) -> Callable[[type[_ToolT]], type[_ToolT]]:
    """Class decorator: attach JSON Schema and inject a concrete ``parameters`` property.

    Use on ``Tool`` subclasses instead of writing ``@property def parameters``. The
    schema is stored on the class and returned as a fresh copy on each access.

    Example::

        @tool_parameters({
            "type": "object",
            "properties": {"path": {"type": "string"}},
            "required": ["path"],
        })
        class ReadFileTool(Tool):
            ...
    """

    def decorator(cls: type[_ToolT]) -> type[_ToolT]:
        frozen = deepcopy(schema) # 深拷贝一份，防止外部改动污染原定义

        @property
        def parameters(self: Any) -> dict[str, Any]:
            return deepcopy(frozen) 

        cls.parameters = parameters  # type: ignore[assignment]

        abstract = getattr(cls, "__abstractmethods__", None)
        if abstract is not None and "parameters" in abstract:
            cls.__abstractmethods__ = frozenset(abstract - {"parameters"})  # type: ignore[misc]

        return cls## 返回修改后的类

    return decorator # 返回真正的装饰器
#tool_parameters(schema) 不是装饰器本身，它返回装饰器。这叫"带参数的装饰器"——外层函数收参数，内层函数才是真正的装饰器。
