# Contributing to AuraMachina

## TensorFlow Lite & Type Checking

TensorFlow's `tf.lite` module (containing `TFLiteConverter`, `Optimize`, `OpsSet`, etc.) is
populated dynamically at runtime through TF's lazy-loading module system. The on-disk
`tensorflow/lite/__init__.py` is empty, which causes static type checkers (Pyright, Pyrefly,
mypy) to report false-positive "no attribute" errors. **These are not runtime bugs** — the
code works correctly; the type checker simply cannot see the dynamically-bound API.

This project provides a centralized compatibility shim at
`aura_model_prep/tflite_compat.py` that re-exports `tf.lite` through a single
`Any`-typed binding. Contributors should import from this module
(`from aura_model_prep.tflite_compat import tflite`) rather than using `tf.lite`
directly or adding `# type: ignore` comments. If TensorFlow ever ships proper type
stubs for `tf.lite`, this shim can be removed and all imports updated in one pass.
