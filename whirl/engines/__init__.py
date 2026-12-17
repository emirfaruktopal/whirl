"""Engines in priority order: the first available one that can do a conversion wins.

Add a tool: subclass Engine in its own module, append an instance here, add a test.
"""

from whirl.engines.base import Engine
from whirl.engines.ffmpeg import FFmpeg
from whirl.engines.imagemagick import ImageMagick, ImageMagickPdf
from whirl.engines.rsvg import Rsvg

ENGINES: list[Engine] = [Rsvg(), ImageMagick(), ImageMagickPdf(), FFmpeg()]

__all__ = ["ENGINES", "Engine"]
