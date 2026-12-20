# Plan

1. **Baseline (v0.0.1)**: repo layout, guidelines, samples, identity codec, round-trip tests.
2. **Working compressor**: adaptive arithmetic coder with an order-2 context model.
3. **Squeeze the samples**: mix context orders (PPM / context mixing) and exploit MAT-file structure,
   within the 5 second limit.
4. **Package and explain**: build `project.zip`, write the algorithm explainer for the presentation.
