"""Slash command routing and built-in handlers."""

from aidar.command.builtin import register_builtin_commands
from aidar.command.router import CommandContext, CommandRouter

__all__ = ["CommandContext", "CommandRouter", "register_builtin_commands"]
