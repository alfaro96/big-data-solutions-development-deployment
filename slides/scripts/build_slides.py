#!/usr/bin/env python3
"""Build the Beamer videos of ``slides/beamer/units/`` into PDFs with Tectonic.

Each video is a standalone ``.tex`` file. The style (``slides/beamer/``) and the
highlighted snippets (``slides/snippets/``) are found through Tectonic search
paths, so the build works from any directory and needs no shell escape. Every
output goes to ``slides/build/``.

Usage:
    python slides/scripts/build_slides.py                # every video
    python slides/scripts/build_slides.py VIDEO.tex ...  # only these videos
    python slides/scripts/build_slides.py --notes        # notes on a second screen
    python slides/scripts/build_slides.py --handout      # for students, no steps
"""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

SLIDES_DIR = Path(__file__).resolve().parents[1]
BEAMER_DIR = SLIDES_DIR / "beamer"
BUILD_DIR = SLIDES_DIR / "build"
VIDEO_GLOB = "beamer/units/*/videos/*.tex"

# Each variant besides the plain slides is the video with some TeX code run
# before it: its name is the suffix of the PDF.
VARIANT_PRETEX = {
    # Speaker notes on a second screen, for pdfpc; \withnotes is read by the theme.
    "notes": "\\def\\withnotes{}",
    # Every overlay step of a frame on one page, to hand out to students.
    "handout": "\\PassOptionsToClass{handout}{beamer}",
}

# A video only counts as built if its log is free of these warnings: content
# overflowing the frame and references LaTeX could not resolve.
LOG_PROBLEMS = re.compile(
    r"^(Overfull \\[hv]box.*|LaTeX Warning: (Reference|Citation) .* undefined.*)$",
    re.MULTILINE,
)


class BuildError(Exception):
    """Raised when a video does not compile cleanly."""


def _tectonic_command(source: Path, video_dir: Path) -> list[str]:
    # The -Z options are flagged as unstable by Tectonic; the search paths
    # play the role of TEXINPUTS. SLIDES_DIR resolves "snippets/<id>.tex" and
    # the unit folder (the parent of videos/) its unit.tex.
    search_paths = (BEAMER_DIR, SLIDES_DIR, video_dir, video_dir.parent)
    return [
        "tectonic",
        *(f"-Zsearch-path={path}" for path in search_paths),
        "--keep-logs",
        "--outdir",
        str(BUILD_DIR),
        str(source),
    ]


def _variant_wrapper(video: Path, variant: str) -> Path:
    # Tectonic has no option to prepend TeX code, so a variant is a wrapper
    # file that runs its code and inputs the video.
    wrapper = BUILD_DIR / f"{video.stem}-{variant}.tex"
    pretex = VARIANT_PRETEX[variant]
    wrapper.write_text(f"{pretex}\n\\input{{{video.stem}}}\n", encoding="utf-8")
    return wrapper


def build_video(video: Path, variant: str | None = None) -> Path:
    """Compile one video, or one of its variants, and return its PDF."""
    source = _variant_wrapper(video, variant) if variant else video
    result = subprocess.run(
        _tectonic_command(source, video.parent),
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        raise BuildError(f"{video.name}: Tectonic failed\n{result.stderr.strip()}")
    log = (BUILD_DIR / f"{source.stem}.log").read_text(encoding="utf-8", errors="replace")
    problems = [match.group(0) for match in LOG_PROBLEMS.finditer(log)]
    if problems:
        details = "\n  ".join(problems)
        raise BuildError(f"{video.name}: compiled with layout problems\n  {details}")
    return BUILD_DIR / f"{source.stem}.pdf"


def _resolve_videos(names: list[str]) -> list[Path]:
    if not names:
        return sorted(SLIDES_DIR.glob(VIDEO_GLOB))
    videos = [Path(name).resolve() for name in names]
    missing = [str(video) for video in videos if not video.is_file()]
    if missing:
        raise BuildError("videos not found: " + ", ".join(missing))
    return videos


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("videos", nargs="*", help="video .tex files (default: all)")
    variants = parser.add_mutually_exclusive_group()
    variants.add_argument(
        "--notes",
        dest="variant",
        action="store_const",
        const="notes",
        help="show the speaker notes on a second screen (for pdfpc)",
    )
    variants.add_argument(
        "--handout",
        dest="variant",
        action="store_const",
        const="handout",
        help="every step of a frame on one page, for students",
    )
    args = parser.parse_args()
    if shutil.which("tectonic") is None:
        print("tectonic not found: activate the environment of slides/environment.yml")
        return 2
    try:
        videos = _resolve_videos(args.videos)
    except BuildError as error:
        print(error, file=sys.stderr)
        return 2
    if not videos:
        print(f"No videos match {VIDEO_GLOB}")
        return 0
    BUILD_DIR.mkdir(exist_ok=True)
    failures = 0
    for video in videos:
        try:
            pdf = build_video(video, args.variant)
        except BuildError as error:
            print(error, file=sys.stderr)
            failures += 1
            continue
        print(f"Built {pdf.relative_to(SLIDES_DIR)}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
