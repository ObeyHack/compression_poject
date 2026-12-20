# compression-project

A lossless file compressor in Python. It exposes two functions:

```python
def encode(data: bytes) -> bytes: ...
def decode(encoded: bytes) -> bytes: ...
```

`decode(encode(data)) == data` for any input.

## Install

You need [uv](https://docs.astral.sh/uv/). Pick a version from the
[releases page](https://github.com/ObeyHack/compression_poject/releases) and install its wheel:

```sh
uv pip install https://github.com/ObeyHack/compression_poject/releases/download/vX.Y.Z/compression_project-X.Y.Z-py3-none-any.whl
```

For development, clone the repository and run the install script. It sets up the uv
environment, downloads the sample files and installs the project tooling:

```sh
git clone https://github.com/ObeyHack/compression_poject
cd compression_poject
./scripts/install.sh
```

## Use

From Python:

```python
from compression_project import decode, encode

original = open("input.bin", "rb").read()
encoded = encode(original)
assert decode(encoded) == original
```

From the command line:

```sh
compression encode input.bin output.enc
compression decode output.enc restored.bin
```

Inside a source checkout, prefix the commands with `uv run`, for example
`uv run compression encode input.bin output.enc`.

To run a release without installing it:

```sh
uvx --from https://github.com/ObeyHack/compression_poject/releases/download/vX.Y.Z/compression_project-X.Y.Z-py3-none-any.whl compression encode input.bin output.enc
```
