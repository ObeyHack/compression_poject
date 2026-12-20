"""Decoder entry point. Baseline: identity (no compression yet)."""


def decode(encoded: bytes) -> bytes:
    """Reconstruct the original bytes from ``encode`` output alone."""
    return bytes(encoded)
