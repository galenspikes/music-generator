# Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
# https://github.com/galenspikes/music-generator
"""The music engine: token notations in, MIDI out.

Everything the CLI (``music_generator.py``) and the web app run on, and
everything the browser build ships. Pure Python, so it runs under Pyodide.
The layering is in docs/explanation/architecture.md; ``musicgen.web`` is the
layer the web backend builds on. Import names from the module that defines
them: the package re-exports nothing.
"""
