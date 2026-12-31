#!/usr/bin/env python3
"""Generate what Blackbird ships from the brand engine, and publish the engine.

Blackbird renders itself what it ships: the light vertical lockup its splash screen embeds
(svg/opendap-vertical-light.svg, logo.py's layout) and the product lockups (products/, products.py).
The app icon is app_icon.py's (binary, written to ../../export/brand/). The engine (mark.py,
outline.py, colours.py, logo.py, backdrop.toml) is copied to ../../export/brand/engine/, beside the
published tokens (../../export/tokens/), so the OpenDAP project's own brand generators (the workspace
repository's assets/brand) import it from a pinned Blackbird release, never from these sources.

  generate.py [--plex DIR] [--check]

Without --plex only the engine copy is written or checked; the lockups need IBM Plex Sans 1.1.0
SemiBold and Regular OTFs (fontTools, uharfbuzz). Exit status: 0 current or written, 1 stale.
"""
import argparse
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

# The engine: what the project's generators import, published as-is.
ENGINE = ["mark.py", "outline.py", "colours.py", "logo.py", "backdrop.toml"]
ENGINE_DIR = pathlib.Path("..") / ".." / "export" / "brand" / "engine"
# The one OpenDAP lockup Blackbird embeds (the splash screen, blackbird-ui-splash).
SPLASH = "svg/opendap-vertical-light.svg"


def engine_files():
    """{path relative to this folder: text} of the engine's published copy."""
    return {str(ENGINE_DIR / name): (HERE / name).read_text() for name in ENGINE}


def lockup_files(plex):
    """{path relative to this folder: text} of the lockups Blackbird ships."""
    import logo
    import products

    files = {SPLASH: logo.outputs(plex)[SPLASH]}
    files.update(products.outputs(plex))
    return files


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--plex", help="the ibm-plex-sans fonts/complete/otf folder (IBM Plex Sans 1.1.0)")
    ap.add_argument("--check", action="store_true", help="exit 1 if a committed file differs")
    a = ap.parse_args()
    files = engine_files()
    if a.plex:
        files.update(lockup_files(a.plex))
    stale = [rel for rel, text in files.items()
             if not (HERE / rel).exists() or (HERE / rel).read_text() != text]
    if a.check:
        if stale:
            print("out of date: " + ", ".join(stale), file=sys.stderr)
            sys.exit(1)
        return
    for rel in stale:
        (HERE / rel).parent.mkdir(parents=True, exist_ok=True)
        (HERE / rel).write_text(files[rel])
        print(rel)


if __name__ == "__main__":
    main()
