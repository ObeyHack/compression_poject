"""Encoder entry point. Baseline: identity (no compression yet)."""


def encode(data: bytes) -> bytes:
    """Return the complete compressed file for ``data``."""
    return bytes(data)
