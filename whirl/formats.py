"""Format catalogue and content-based detection. No Qt, so it is easy to test."""

from __future__ import annotations

import gzip
import zipfile
import zlib
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Format:
    id: str  # canonical id, also the output extension
    label: str
    category: str
    extensions: tuple[str, ...]
    mime: str  # for theme icons
    text: bool = False  # plain text: verified by decoding, magic bytes cannot tell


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
    Format("m4a", "M4A", "audio", ("m4a",), "audio/mp4"),
    Format("aac", "AAC", "audio", ("aac",), "audio/aac"),
    Format("ogg", "OGG", "audio", ("ogg", "oga"), "audio/ogg"),
    Format("opus", "OPUS", "audio", ("opus",), "audio/ogg"),
    Format("aiff", "AIFF", "audio", ("aiff", "aif"), "audio/x-aiff"),
    Format("wma", "WMA", "audio", ("wma",), "audio/x-ms-wma"),
    Format("wmv", "WMV", "video", ("wmv",), "video/x-ms-wmv"),
    Format("docx", "DOCX", "document", ("docx",),
           "application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
    Format("doc", "DOC", "document", ("doc",), "application/msword"),
    Format("pages", "PAGES", "document", ("pages",), "application/x-iwork-pages-sffpages"),
    Format("rtf", "RTF", "document", ("rtf",), "application/rtf"),
    Format("md", "MD", "document", ("md", "markdown"), "text/markdown", True),
    Format("txt", "TXT", "document", ("txt",), "text/plain", True),
    Format("html", "HTML", "document", ("html", "htm"), "text/html", True),
    Format("epub", "EPUB", "document", ("epub",), "application/epub+zip"),
    Format("pptx", "PPTX", "slides", ("pptx",),
           "application/vnd.openxmlformats-officedocument.presentationml.presentation"),
    Format("ppt", "PPT", "slides", ("ppt",), "application/vnd.ms-powerpoint"),
    Format("xlsx", "XLSX", "sheet", ("xlsx",), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
    Format("xls", "XLS", "sheet", ("xls",), "application/vnd.ms-excel"),
    Format("ods", "ODS", "sheet", ("ods",), "application/vnd.oasis.opendocument.spreadsheet"),
    Format("csv", "CSV", "sheet", ("csv",), "text/csv", True),
    Format("tsv", "TSV", "sheet", ("tsv",), "text/tab-separated-values", True),
    Format("srt", "SRT", "subtitle", ("srt",), "application/x-subrip", True),
    Format("vtt", "VTT", "subtitle", ("vtt",), "text/vtt", True),
    Format("zip", "ZIP", "archive", ("zip",), "application/zip"),
    Format("tar", "TAR", "archive", ("tar",), "application/x-tar"),
    Format("gz", "TAR.GZ", "archive", ("tar.gz", "tgz"), "application/x-compressed-tar"),
    Format("rar", "RAR", "archive", ("rar",), "application/vnd.rar"),
]}
# Containers whose magic bytes fit several formats; the extension picks the member.
FAMILY = {"asf": ("wmv", "wma"), "ole": ("doc", "xls", "ppt"), "iwork": ("pages",)}
_BY_EXT = {e: f for f in FORMATS.values() for e in f.extensions}


def by_extension(path: str | Path) -> Format | None:
    if Path(path).name.lower().endswith(".tar.gz"):
        return FORMATS["gz"]
    return _BY_EXT.get(Path(path).suffix.lower().lstrip("."))


def out_name(path: Path) -> str:
    """File name without its format extension ("a.tar.gz" -> "a")."""
    name = path.name
    return name[:-7] if name.lower().endswith(".tar.gz") else path.stem


def _zip_kind(path) -> str:
    try:
        with zipfile.ZipFile(path) as z:
            names = set(z.namelist())
            mime = z.read("mimetype")[:64] if "mimetype" in names else b""
    except (zipfile.BadZipFile, OSError, KeyError, RuntimeError):
        return "zip"
    if mime.startswith(b"application/epub+zip"):
        return "epub"
    if b"opendocument.spreadsheet" in mime:
        return "ods"
    for marker, kind in (("word/document.xml", "docx"), ("xl/workbook.xml", "xlsx"),
                         ("ppt/presentation.xml", "pptx"), ("Index/Document.iwa", "iwork"), ("index.xml", "iwork")):
        if marker in names:
            return kind
    return "zip"


def _is_tar_header(block: bytes) -> bool:
    if len(block) < 512:
        return False
    if block[257:262] == b"ustar":
        return True
    if block[0] == 0:
        return False
    raw = block[148:156].rstrip(b"\0 ").strip()
    if not raw:
        return False
    try:
        expected = int(raw, 8)
    except ValueError:
        return False
    actual = sum(block[:148]) + 8 * 32 + sum(block[156:512])
    return actual == expected


def _is_tar_gz(path: str | Path) -> bool:
    try:
        with gzip.open(path, "rb") as gz:
            block = gz.read(512)
    except (OSError, EOFError, zlib.error, gzip.BadGzipFile):
        return False
    return _is_tar_header(block)


def sniff(path: str | Path) -> str | None:
    """Format id from the magic bytes, None if unknown or unreadable."""
    try:
        with open(path, "rb") as fh:
            head = fh.read(4096)
    except OSError:
        return None
    h = head[:16]
    if h[:4] == b"PK\x03\x04":
        return _zip_kind(path)
    if h[:8] == bytes.fromhex("d0cf11e0a1b11ae1"):
        return "ole"
    if h == bytes.fromhex("3026b2758e66cf11a6d900aa0062ce6c"):
        return "asf"
    if h[:7] == b"Rar!\x1a\x07":
        return "rar"
    if h[:2] == b"\x1f\x8b":
        return "gz" if _is_tar_gz(path) else None
    if head[257:262] == b"ustar":
        return "tar"
    if h[:5] == b"{\\rtf":
        return "rtf"
    if h[:4] == b"FORM" and h[8:12] in (b"AIFF", b"AIFC"):
        return "aiff"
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
            return "m4a"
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
    ext = by_extension(path)
    if sniffed in FAMILY:
        family = FAMILY[sniffed]
        return ext if ext and ext.id in family else FORMATS[family[0]]
    if sniffed:
        return FORMATS[sniffed]
    return ext


def _text(head: bytes) -> str | None:
    if b"\x00" in head:
        return None
    try:
        return head.decode("utf-8-sig")
    except UnicodeDecodeError as exc:  # a multi-byte character cut at the 4 KiB edge is fine
        return head[:exc.start].decode("utf-8-sig") if exc.start > len(head) - 4 else None


def verify(path: str | Path, fmt: str) -> bool:
    """Does this freshly written file really hold `fmt`?"""
    got = sniff(path)
    if got == fmt or fmt in FAMILY.get(got, ()):
        return True
    if not FORMATS[fmt].text or got is not None:
        return False
    try:
        with open(path, "rb") as fh:
            text = _text(fh.read(4096))
    except OSError:
        return False
    if text is None:
        return False
    if fmt == "vtt":
        return text.startswith("WEBVTT")
    if fmt == "html":
        return "<" in text
    return True
