"""Compatibility shim for ``tf.lite`` static analysis.

TensorFlow populates ``tf.lite`` (``TFLiteConverter``, ``Optimize``, ``OpsSet``,
etc.) dynamically at runtime via its lazy-loading module system.  The on-disk
``tensorflow/lite/__init__.py`` is empty, so static type checkers (Pyright,
Pyrefly, mypy) report false-positive "no attribute" errors.

This module re-exports the ``tf.lite`` namespace through an ``Any``-typed
binding so that **one** file absorbs the type-checker limitation rather than
scattering ``# type: ignore`` or ``Any`` annotations across every conversion
script.

Usage in conversion scripts::

    from aura_model_prep.tflite_compat import tflite

    converter = tflite.TFLiteConverter.from_saved_model(path)
    converter.optimizations = [tflite.Optimize.DEFAULT]
"""

from __future__ import annotations

from typing import Any

import tensorflow as tf
import tensorflow.lite  # explicit import — resolves Pyrefly's implicit-load warning

# The ``Any`` annotation tells every static type checker to treat attribute
# accesses on ``tflite`` as unchecked — eliminating false-positive errors on
# ``tflite.TFLiteConverter``, ``tflite.Optimize``, ``tflite.OpsSet``, etc.
# At runtime this is simply ``tf.lite``, so behaviour is unchanged.
tflite: Any = tf.lite
