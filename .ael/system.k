import ael
import ael.impl
import ael.ref

ael.Requirement("lossless_roundtrip") {
    title = "Lossless round trip"
    statement = "Decoding the encoded form of any byte string of up to 2^20 bytes returns the original bytes."
}

ael.Requirement("general_input") {
    title = "Works on unseen data"
    statement = "The codec compresses any kind of input using only what it measures from that input, never knowledge of the course samples."
    description = "The layout, the code tree and the repeats are measured from the data and the model starts empty for every file. Input that does not compress is stored as it is, so the output is at most a few bytes longer than the input."
}

ael.Constraint("time_limit") {
    title = "Five second limit"
    statement = "Encoding plus decoding a 66 KB file finishes within five seconds on a modern laptop, as the course guidelines require."
    category = "resource"
    scope = [ref.component("codec")]
}

ael.Constraint("standard_library_only") {
    title = "Standard library only"
    statement = "The codec imports nothing outside the Python standard library and calls no compression library, because the grader runs plain Python."
    category = "platform"
    scope = [ref.component("codec")]
}

ael.Invariant("decoder_mirrors_encoder") {
    title = "Decoder mirrors encoder"
    statement = "The decoder computes the same prediction as the encoder before every binary decision, so no model state is ever transmitted."
    description = "Both directions run the same loop in predictor.py, the model starts in the same state and takes the same learning steps, and all model arithmetic uses integers so the result does not depend on the machine."
    category = "consistency"
    scope = [ref.component("codec")]
}

ael.Component("codec") {
    title = "Codec"
    statement = "Encodes bytes into the compressed form and decodes them back, using the encoded bytes alone."
    description = "A predictor that learns while it compresses feeds a binary arithmetic coder. Context predictors over the previous one to four bytes, a repeat input that follows the last copy of the recent bytes, and layout inputs for numbers and rows are mixed by one neuron trained by gradient steps on the coding cost. Bytes are coded as paths in an alphabetic code tree measured from the byte counts. The header holds the length, the layout and the tree."
    satisfies = [ref.requirement("lossless_roundtrip"), ref.requirement("general_input")]
    preserves = [ref.invariant("decoder_mirrors_encoder")]
}

ael.Decision("prediction_plus_arithmetic_coding") {
    title = "Prediction plus arithmetic coding"
    statement = "The codec is a learning bit predictor joined to an arithmetic coder, so the output size is the cross-entropy of the model."
    rationale = "An arithmetic coder spends log2(1/p) bits on an outcome of probability p, which turns compression into prediction. Mixing several simple context predictors by one neuron beat every single-context model and pure PPM on all four samples."
    rejected_alternatives = {
        ppm = "Pure byte-level PPM measured larger than the mixing predictor on every sample."
        library_compressors = "Calling zlib, bz2 or lzma is not our own algorithm and is larger than the predictor on the samples."
        language_model = "A pretrained language model needs packages and weights the grader does not have and is far over the time limit."
    }
    motivated_by = [ref.constraint("standard_library_only"), ref.constraint("time_limit")]
    governs = [ref.component("codec")]
}

ael.Decision("submit_code_tree_version") {
    title = "Submit the code tree version"
    statement = "The submitted codec is the code of v0.6.0: mixing predictor, layout detection, repeat input and code tree, without later refinements."
    rationale = "On 26 files that are not the samples, versions 0.5.0 to 0.9.3 are within two percent of each other, so the later steps mostly fit the samples. This version is the fastest on hard files and every part of it maps to course material the team can explain."
    rejected_alternatives = {
        latest_version = "v0.9.3 is one percent smaller on the samples but no smaller on other data, loses on far repeats and 16-bit data, and adds about eight mechanisms."
        best_on_other_data = "v0.8.2 is 1.3 percent smaller on other data but is the slowest version on hard files, close to the time limit on a laptop."
        repeat_input_version = "v0.5.0 is the slowest on program binaries; the code tree removes that risk at no cost in size."
    }
    motivated_by = [ref.requirement("general_input"), ref.constraint("time_limit")]
    governs = [ref.component("codec")]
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
