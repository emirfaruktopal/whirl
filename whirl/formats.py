"""Format catalogue and content-based detection. No Qt, so it is easy to test."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Format:
    id: str  # canonical id, also the output extension
    label: str
    category: str
    extensions: tuple[str, ...]
    mime: str  # for theme icons


FORMATS: dict[str, Format] = {f.id: f for f in [
    Format("png", "PNG", "image", ("png",), "image/png"),
    Format("jpg", "JPG", "image", ("jpg", "jpeg", "jpe", "jfif"), "image/jpeg"),
    Format("webp", "WEBP", "image", ("webp",), "image/webp"),
    Format("avif", "AVIF", "image", ("avif",), "image/avif"),
    Format("tiff", "TIFF", "image", ("tiff", "tif"), "image/tiff"),
    Format("gif", "GIF", "image", ("gif",), "image/gif"),
    Format("bmp", "BMP", "image", ("bmp",), "image/bmp"),
    Format("ico", "ICO", "image", ("ico",), "image/vnd.microsoft.icon"),
    Format("heic", "HEIC", "image", ("heic", "heif"), "image/heif"),
    Format("svg", "SVG", "image", ("svg",), "image/svg+xml"),
    Format("pdf", "PDF", "document", ("pdf",), "application/pdf"),
    Format("mp4", "MP4", "video", ("mp4", "m4v"), "video/mp4"),
    Format("mkv", "MKV", "video", ("mkv",), "video/x-matroska"),
    Format("mov", "MOV", "video", ("mov",), "video/quicktime"),
    Format("webm", "WEBM", "video", ("webm",), "video/webm"),
    Format("avi", "AVI", "video", ("avi",), "video/x-msvideo"),
    Format("mp3", "MP3", "audio", ("mp3",), "audio/mpeg"),
    Format("wav", "WAV", "audio", ("wav",), "audio/x-wav"),
    Format("flac", "FLAC", "audio", ("flac",), "audio/flac"),
    Format("aac", "AAC", "audio", ("aac", "m4a"), "audio/aac"),
    Format("ogg", "OGG", "audio", ("ogg", "oga"), "audio/ogg"),
    Format("opus", "OPUS", "audio", ("opus",), "audio/ogg"),
]}
_BY_EXT = {e: f for f in FORMATS.values() for e in f.extensions}


def by_extension(path: str | Path) -> Format | None:
    return _BY_EXT.get(Path(path).suffix.lower().lstrip("."))


def sniff(path: str | Path) -> str | None:
    """Format id from the magic bytes, None if unknown or unreadable."""
    try:
        with open(path, "rb") as fh:
            head = fh.read(4096)
    except OSError:
        return None
    h = head[:16]
    if h.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if h.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if h[:4] == b"RIFF":
        return {b"WEBP": "webp", b"WAVE": "wav", b"AVI ": "avi"}.get(h[8:12])
    if h[4:8] == b"ftyp":
        brand = h[8:12]
        if brand in (b"avif", b"avis"):
            return "avif"
        if brand in (b"heic", b"heix", b"mif1", b"msf1", b"hevc"):
            return "heic"
        if brand == b"qt  ":
            return "mov"
        if brand in (b"M4A ", b"M4B "):
            return "aac"
        return "mp4"
    if h[:4] in (b"II*\x00", b"MM\x00*"):
        return "tiff"
    if h[:6] in (b"GIF87a", b"GIF89a"):
        return "gif"
    if h[:2] == b"BM":
        return "bmp"
    if h[:4] == b"\x00\x00\x01\x00":
        return "ico"
    if h[:4] == b"%PDF":
        return "pdf"
    if h[:4] == b"\x1a\x45\xdf\xa3":  # EBML: the DocType tells Matroska from WebM
        return "webm" if b"webm" in head else "mkv"
    if h[:4] == b"fLaC":
        return "flac"
    if h[:4] == b"OggS":
        return "opus" if b"OpusHead" in head[:512] else "ogg"
    if h[:3] == b"ID3":
        return "mp3"
    if len(h) > 1 and h[0] == 0xFF and h[1] & 0xE0 == 0xE0:
        # MPEG audio sync word; layer bits 00 mean ADTS AAC.
        return "aac" if h[1] & 0x06 == 0 else "mp3"
    if b"<svg" in head and head.lstrip()[:1] == b"<":
        return "svg"
    return None


def detect(path: str | Path) -> Format | None:
    """Content wins over the extension; a renamed file is still handled right."""
    sniffed = sniff(path)
    return FORMATS[sniffed] if sniffed else by_extension(path)
