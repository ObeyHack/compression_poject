import ael
import ael.impl
import ael.ref

ael.Requirement("lossless_roundtrip") {
    title = "Lossless round trip"
    statement = "Decoding the encoded form of any byte string of up to 2^20 bytes returns the original bytes."
}

ael.Component("codec") {
    title = "Codec"
    statement = "Encodes bytes into the compressed form and decodes them back, using the encoded bytes alone."
    satisfies = [ref.requirement("lossless_roundtrip")]
}

impl.Bind(ref.component("codec")) {
    owns = [impl.glob("src/compression_project/**")]
    code = [impl.symbol("encode", file="src/compression_project/encode.py"), impl.symbol("decode", file="src/compression_project/decode.py")]
    verified_by = [impl.symbol("test_roundtrip", file="tests/test_roundtrip.py")]
}

ael.Component("tooling") {
    title = "Tooling"
    statement = "Developer scripts that measure and package the codec. Not part of the submitted algorithm."
}

impl.Bind(ref.component("tooling")) {
    owns = [impl.glob("scripts/**")]
}
