"""Documents, slides, spreadsheets, PDF, subtitles and archives."""

from __future__ import annotations

from pathlib import Path

from whirl.engines.base import HELPER, Engine


def _abs(p) -> str:
    return str(Path(p).resolve())  # starts with "/", so never read as an option


class Poppler(Engine):
    name = "Poppler"
    binaries = ("pdftoppm", "pdftotext")
    package = "poppler"
    conversions = {"pdf": frozenset({"jpg", "png", "txt", "md"})}

    def multi(self, src, dst):
        return dst in ("jpg", "png")  # every page, 300 DPI

    def command(self, src, dst, src_fmt, dst_fmt):
        if dst_fmt in ("txt", "md"):  # plain paragraphs; also valid Markdown
            return ["pdftotext", "-enc", "UTF-8", "--", _abs(src), _abs(dst)]
        return HELPER + ["pdftoppm", _abs(src), _abs(dst), dst_fmt, Path(src).stem]


_DOC_IN = ("docx", "doc", "rtf", "pages", "txt", "html")
_SHEET_IN = ("xlsx", "xls", "ods", "csv", "tsv")
_SLIDE_IN = ("pptx", "ppt")
_SPEC = {
    "docx": "docx:MS Word 2007 XML", "pdf": "pdf", "epub": "epub", "html": "html:XHTML Writer File:UTF8",
    "txt": "txt:Text (encoded):UTF8", "xlsx": "xlsx:Calc MS Excel 2007 XML", "ods": "ods",
    "csv": "csv:Text - txt - csv (StarCalc):44,34,76", "tsv": "csv:Text - txt - csv (StarCalc):9,34,76",
    "pptx": "pptx:Impress MS PowerPoint 2007 XML",
}


class LibreOffice(Engine):
    name = "LibreOffice"
    binaries = ("soffice", "pdftoppm")
    package = "libreoffice-fresh"
    conversions = ({s: frozenset({"docx", "pdf", "html", "txt"}) - {s} for s in _DOC_IN}
                   | {s: frozenset({"xlsx", "ods", "csv", "tsv", "pdf"}) - {s} for s in _SHEET_IN}
                   | {s: frozenset({"pptx", "pdf", "jpg", "png"}) - {s} for s in _SLIDE_IN}
                   | {"pdf": frozenset({"docx", "pptx"})})

    def multi(self, src, dst):
        return src in _SLIDE_IN and dst in ("jpg", "png")

    def command(self, src, dst, src_fmt, dst_fmt):
        infilter = {"csv": "CSV:44,34,76,1", "tsv": "CSV:9,34,76,1",
                    "pdf": "writer_pdf_import" if dst_fmt == "docx" else "impress_pdf_import"}.get(src_fmt, "")
        if self.multi(src_fmt, dst_fmt):
            return HELPER + ["soffice", _abs(src), _abs(dst), infilter, "pdf", dst_fmt]
        return HELPER + ["soffice", _abs(src), _abs(dst), infilter, _SPEC[dst_fmt]]


class LibreOfficeEpub(Engine):
    """LibreOffice's own EPUB export fails on RTF and DOC: go through DOCX and Pandoc."""

    name = "LibreOffice + Pandoc"
    binaries = ("soffice", "pandoc")
    package = "libreoffice-fresh pandoc-cli"
    conversions = {s: frozenset({"epub"}) for s in ("doc", "rtf", "pages")}

    def command(self, src, dst, src_fmt, dst_fmt):
        return HELPER + ["lo_epub", _abs(src), _abs(dst), Path(src).stem]


_PANDOC_IN = {"md": "markdown", "txt": "markdown", "html": "html", "docx": "docx", "epub": "epub"}
_PANDOC_OUT = {"md": "gfm", "txt": "plain", "html": "html", "docx": "docx", "epub": "epub"}


class Pandoc(Engine):
    name = "Pandoc"
    binaries = ("pandoc",)
    package = "pandoc-cli"
    conversions = {s: frozenset(_PANDOC_OUT) - {s} for s in _PANDOC_IN}

    def command(self, src, dst, src_fmt, dst_fmt):
        # A title only where pandoc needs one; in Markdown it would add a front-matter block.
        meta = ["--standalone", "--metadata", f"title={Path(src).stem}"] if dst_fmt in ("html", "epub") else []
        return ["pandoc", *meta, "-f", _PANDOC_IN[src_fmt], "-t", _PANDOC_OUT[dst_fmt], "-o", _abs(dst), _abs(src)]


class PdfToEpub(Engine):
    name = "Poppler + Pandoc"
    binaries = ("pdftotext", "pandoc")
    package = "pandoc-cli"
    conversions = {"pdf": frozenset({"epub"})}

    def command(self, src, dst, src_fmt, dst_fmt):
        return HELPER + ["pdf_epub", _abs(src), _abs(dst), Path(src).stem]


class Subtitles(Engine):
    name = "Whirl"
    conversions = {"srt": frozenset({"vtt", "txt"}), "vtt": frozenset({"srt", "txt"})}

    def command(self, src, dst, src_fmt, dst_fmt):
        return HELPER + ["subtitles", _abs(src), _abs(dst), dst_fmt]


class Tables(Engine):
    name = "Whirl"
    conversions = {"csv": frozenset({"tsv"}), "tsv": frozenset({"csv"})}

    def command(self, src, dst, src_fmt, dst_fmt):
        return HELPER + ["table", _abs(src), _abs(dst), dst_fmt]


_ARCHIVES = ("zip", "tar", "gz", "rar")


class Archives(Engine):
    name = "bsdtar"
    binaries = ("bsdtar",)
    package = "libarchive"
    conversions = {s: frozenset({"zip", "tar", "gz"}) - {s} for s in _ARCHIVES}

    def command(self, src, dst, src_fmt, dst_fmt):
        # "@archive" copies the entries of another archive, without unpacking to disk.
        how = {"zip": ["--format", "zip"], "tar": ["--format", "ustar"], "gz": ["-z", "--format", "ustar"]}
        return ["bsdtar", "-c", "-f", _abs(dst), *how[dst_fmt], "@" + _abs(src)]
