"""Agent core module."""

from aidar.agent.context import ContextBuilder
from aidar.agent.hook import AgentHook, AgentHookContext, CompositeHook
from aidar.agent.loop import AgentLoop
from aidar.agent.memory import Dream, MemoryStore
from aidar.agent.skills import SkillsLoader
from aidar.agent.subagent import SubagentManager

__all__ = [
    "AgentHook",
    "AgentHookContext",
    "AgentLoop",
    "CompositeHook",
    "ContextBuilder",
    "Dream",
    "MemoryStore",
    "SkillsLoader",
    "SubagentManager",
]
