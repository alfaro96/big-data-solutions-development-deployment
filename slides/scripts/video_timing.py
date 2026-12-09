#!/usr/bin/env python3
"""Build the recording schedule of each unit from the speaker notes of its videos.

Every frame's speaker note starts with its duration, e.g. ``\\note{[1,5 min] ...}``.
For each unit, the script writes ``timing.md`` next to its ``videos/`` folder:
one table per video with the minute each slide starts at, its duration and its
title, and the total, so the videos are recorded against the same figures the
notes give. It fails if a frame has no duration.

Usage:
    python slides/scripts/video_timing.py           # every unit
    python slides/scripts/video_timing.py UNIT ...  # only these unit folders
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path

UNITS_DIR = Path(__file__).resolve().parents[1] / "beamer" / "units"
FRAME = re.compile(
    r"\\coverframe\{(?P<cover>.*?)\}\n|\\begin\{frame\}(?P<body>.*?)\\end\{frame\}", re.S
)
FRAME_TITLE = re.compile(r"^(?:<[^>]*>)?(?:\[[^\]]*\])?\{(?P<title>[^{}]*)\}")
DURATION = re.compile(r"\\note\{\[(?P<minutes>\d+(?:[.,]\d+)?) min\]")
COVER_DURATION = re.compile(r"^\[(?P<minutes>\d+(?:[.,]\d+)?) min\]")
DOCUMENT_TITLE = re.compile(r"\\title\{(?P<title>(?:[^{}]|\{(?:[^{}]|\{[^{}]*\})*\})*)\}")
# \texorpdfstring{TeX}{PDF}: the plain-text version is the second argument
PDF_STRING = re.compile(r"\\texorpdfstring\{(?:[^{}]|\{[^{}]*\})*\}\{(?P<text>[^{}]*)\}")
# A frame with no title that holds a statement is named after its sentence
STATEMENT = re.compile(r"\\statement\{(?P<text>(?:[^{}]|\{[^{}]*\})*)\}")
TARGET_MINUTES = 20


class TimingError(Exception):
    """Raised when a frame of a video has no duration in its notes."""


@dataclass(frozen=True)
class Slide:
    """A frame of a video and the minutes its notes give it."""

    title: str
    minutes: float


LATEX_MARKUP = (("\\inserttitle", "Agenda"), ("\\,", " "), ("\\%", "%"), ("~", " "))
LATEX_COMMAND = re.compile(r"\\[a-z]+\{(?P<text>[^{}]*)\}")


def _plain(title: str) -> str:
    title = PDF_STRING.sub(lambda match: match.group("text"), title)
    for markup, text in LATEX_MARKUP:
        title = title.replace(markup, text)
    return LATEX_COMMAND.sub(lambda match: match.group("text"), title)


def _minutes(text: str) -> float:
    return float(text.replace(",", "."))


def _clock(minutes: float) -> str:
    seconds = round(minutes * 60)
    return f"{seconds // 60}:{seconds % 60:02d}"


def read_slides(video: Path) -> list[Slide]:
    """Return the frames of a video, in order, with their durations."""
    source = video.read_text(encoding="utf-8")
    slides: list[Slide] = []
    for number, match in enumerate(FRAME.finditer(source), start=1):
        if match.group("body") is None:
            duration = COVER_DURATION.match(match.group("cover") or "")
            title = "Portada"
        else:
            body = match.group("body").strip()
            duration = DURATION.search(body)
            heading = FRAME_TITLE.match(body)
            statement = STATEMENT.search(body)
            if heading:
                title = _plain(heading.group("title"))
            elif statement:
                title = f"Frase clave: «{_plain(statement.group('text'))}»"
            else:
                title = "(sin título)"
        if duration is None:
            raise TimingError(f"{video.name}: frame {number} ({title}) has no [N min] note")
        slides.append(Slide(title, _minutes(duration.group("minutes"))))
    return slides


def render_unit(unit: Path) -> str:
    """Return the Markdown schedule of every video of a unit."""
    lines = [
        "# Temporización de los vídeos",
        "",
        "> Generado por `slides/scripts/video_timing.py` a partir de las notas del orador; "
        "no se edita a mano.",
    ]
    for video in sorted((unit / "videos").glob("*.tex")):
        source = video.read_text(encoding="utf-8")
        title = DOCUMENT_TITLE.search(source)
        slides = read_slides(video)
        total = sum(slide.minutes for slide in slides)
        lines += [
            "",
            f"## {video.stem} · {_plain(title.group('title')) if title else video.stem}",
            "",
            "| # | Empieza | Duración | Diapositiva |",
            "|---|---|---|---|",
        ]
        elapsed = 0.0
        for number, slide in enumerate(slides, start=1):
            start, duration = _clock(elapsed), _clock(slide.minutes)
            lines.append(f"| {number} | {start} | {duration} | {slide.title} |")
            elapsed += slide.minutes
        lines += ["", f"Total: {_clock(total)} (objetivo: unos {TARGET_MINUTES} min)."]
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("units", nargs="*", help="unit folders (default: all)")
    args = parser.parse_args()
    units = [Path(name).resolve() for name in args.units] or sorted(
        path for path in UNITS_DIR.iterdir() if (path / "videos").is_dir()
    )
    for unit in units:
        if not any((unit / "videos").glob("*.tex")):
            continue
        try:
            schedule = render_unit(unit)
        except TimingError as error:
            print(error, file=sys.stderr)
            return 1
        (unit / "timing.md").write_text(schedule, encoding="utf-8")
        print(f"Wrote {(unit / 'timing.md').relative_to(UNITS_DIR.parent.parent)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
