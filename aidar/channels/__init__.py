"""Chat channels module with plugin architecture."""

from aidar.channels.base import BaseChannel
from aidar.channels.manager import ChannelManager

__all__ = ["BaseChannel", "ChannelManager"]
