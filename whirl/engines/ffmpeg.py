from __future__ import annotations

import subprocess

from whirl.engines.base import Engine

_VIDEO = ("mp4", "mkv", "mov", "webm", "avi", "wmv")
_AUDIO = ("mp3", "m4a", "wav", "flac", "aac", "ogg", "opus", "aiff", "wma")
_X264 = ["-c:v", "libx264", "-crf", "23", "-preset", "medium", "-pix_fmt", "yuv420p"]
_ARGS = {
    "mp4": _X264 + ["-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart"],
    "mov": _X264 + ["-c:a", "aac", "-b:a", "192k"],
    "mkv": _X264 + ["-c:a", "libopus", "-b:a", "160k"],
    "webm": ["-c:v", "libvpx-vp9", "-crf", "32", "-b:v", "0", "-row-mt", "1", "-pix_fmt", "yuv420p",
             "-c:a", "libopus", "-b:a", "128k"],
    "avi": ["-c:v", "mpeg4", "-q:v", "4", "-c:a", "libmp3lame", "-q:a", "3"],
    "wmv": ["-c:v", "wmv2", "-b:v", "4M", "-c:a", "wmav2", "-b:a", "192k", "-f", "asf"],
    "gif": ["-vf", "fps=12,scale='min(640,iw)':-2:flags=lanczos,split[a][b];[a]palettegen[p];[b][p]paletteuse", "-an"],
    "mp3": ["-vn", "-c:a", "libmp3lame", "-q:a", "2"],
    "wav": ["-vn", "-c:a", "pcm_s16le"],
    "flac": ["-vn", "-c:a", "flac"],
    "aac": ["-vn", "-c:a", "aac", "-b:a", "192k", "-f", "adts"],
    "m4a": ["-vn", "-c:a", "aac", "-b:a", "192k", "-f", "ipod"],
    "aiff": ["-vn", "-c:a", "pcm_s16be", "-f", "aiff"],
    "wma": ["-vn", "-c:a", "wmav2", "-b:a", "192k", "-f", "asf"],
    "ogg": ["-vn", "-c:a", "libvorbis", "-q:a", "5"],
    "opus": ["-vn", "-c:a", "libopus", "-b:a", "128k"],
}


class FFmpeg(Engine):
    name = "FFmpeg"
    binaries = ("ffmpeg", "ffprobe")
    package = "ffmpeg"
    conversions = {v: frozenset(set(_VIDEO) - {v} | {"gif", "mp3"}) for v in _VIDEO} | {
        a: frozenset(set(_AUDIO) - {a}) for a in _AUDIO
    } | {"gif": frozenset({"mp4", "webm", "mkv", "mov"})}

    def command(self, src, dst, src_fmt, dst_fmt):
        # "file:" stops ffmpeg from reading a name like "a:b.mp4" as a protocol.
        return ["ffmpeg", "-hide_banner", "-nostdin", "-loglevel", "error", "-n",
                "-i", f"file:{src}", "-map_metadata", "0", *_ARGS[dst_fmt],
                "-progress", "pipe:1", "-nostats", f"file:{dst}"]

    def duration(self, src):
        try:
            out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                  "-of", "default=nw=1:nk=1", f"file:{src}"],
                                 capture_output=True, text=True, timeout=15).stdout.strip()
            return float(out)
        except (OSError, ValueError, subprocess.TimeoutExpired):
            return None

    def progress(self, line, duration):
        if line.startswith("out_time_us=") and duration > 0:
            try:
                return min(1.0, max(0.0, int(line[12:]) / 1e6 / duration))
            except ValueError:
                return None
        return None
