"""Lossless compressor: ``encode(data: bytes) -> bytes`` and ``decode(encoded: bytes) -> bytes``."""

from compression_project.decode import decode
from compression_project.encode import encode

__all__ = ["decode", "encode"]
