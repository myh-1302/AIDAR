"""Message bus module for decoupled channel-agent communication."""

from aidar.bus.events import InboundMessage, OutboundMessage
from aidar.bus.queue import MessageBus

__all__ = ["MessageBus", "InboundMessage", "OutboundMessage"]
