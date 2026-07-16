"""Build configuration for the native Cython matching engine.

Compiles ``matching/matching_engine.pyx`` into a CPython extension
(``_matching_engine``) using the system C compiler with optimisation
flags tuned for latency (``-O3 -march=native`` on capable toolchains).
"""
from __future__ import annotations

import os

from Cython.Build import cythonize
from setuptools import Extension, setup

SRC = os.path.join("matching", "matching_engine.pyx")

ext = Extension(
    name="matching._matching_engine",
    sources=[SRC],
    # Latency-oriented release flags. ``/O2`` is the MSVC analogue of -O3;
    # ``-march=native`` is GCC/Clang only and is omitted on Windows.
    extra_compile_args=["/O2", "/fp:fast"] if os.name == "nt" else ["-O3", "-march=native", "-ffast-math"],
    extra_link_args=[],
    define_macros=[("NDEBUG", "1")],
)

setup(
    name="quantx-native-matching",
    packages=[],
    ext_modules=cythonize(
        [ext],
        compiler_directives={
            "language_level": "3",
            "boundscheck": False,
            "wraparound": False,
            "cdivision": True,
            "nonecheck": False,
            "optimize.use_switch": True,
        },
    ),
    script_args=["build_ext", "--inplace"],
)
