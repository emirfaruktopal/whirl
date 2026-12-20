"""New formats, folder outputs, tools and copy/move, with the real tools."""

import errno
import gzip
import io
import os
import shutil
import tarfile
import zipfile

import pytest

from whirl import convert, fileops, formats
from whirl.tools import TOOLS, actions_for, tools_for


def ok(r):
    assert r.status == "ok", r.message
    return r.output


def test_sniff_containers(tmp_path):
    def z(name, members):
        p = tmp_path / name
        with zipfile.ZipFile(p, "w") as f:
            for m, data in members.items():
                f.writestr(m, data)
        return p
    assert formats.detect(z("a.bin", {"word/document.xml": "x"})).id == "docx"
    assert formats.detect(z("b.bin", {"xl/workbook.xml": "x"})).id == "xlsx"
    assert formats.detect(z("c.bin", {"ppt/presentation.xml": "x"})).id == "pptx"
    assert formats.detect(z("d.bin", {"mimetype": "application/epub+zip"})).id == "epub"
    assert formats.detect(z("e.bin", {"mimetype": "application/vnd.oasis.opendocument.spreadsheet"})).id == "ods"
    assert formats.detect(z("f.zip", {"a.txt": "x"})).id == "zip"
    ole = tmp_path / "t.xls"
    ole.write_bytes(bytes.fromhex("d0cf11e0a1b11ae1") + b"\0" * 100)
    assert formats.detect(ole).id == "xls"
    assert formats.detect(ole.rename(tmp_path / "t.ppt")).id == "ppt"
    rtf = tmp_path / "r.txt"
    rtf.write_text("{\\rtf1 merhaba}")
    assert formats.detect(rtf).id == "rtf"


def test_text_verify(tmp_path):
    good, bad = tmp_path / "a.vtt", tmp_path / "b.vtt"
    good.write_text("WEBVTT\n\n00:00.000 --> 00:01.000\nçok güzel\n")
    bad.write_bytes(b"\x00\x01binary")
    assert formats.verify(good, "vtt") and formats.verify(good, "txt")
    assert not formats.verify(bad, "txt") and not formats.verify(good, "html")


def test_pdf_pages_become_a_folder(pdf):
    out = ok(convert.convert(pdf, "jpg"))
    assert out.is_dir() and out.name == "rapor JPG"
    pages = sorted(out.iterdir())
    assert len(pages) == 2 and all(formats.sniff(p) == "jpg" for p in pages)
    assert "Birinci sayfa" in ok(convert.convert(pdf, "txt")).read_text()
    again = ok(convert.convert(pdf, "jpg"))
    assert again.name == "rapor JPG (1)"  # never merges into an existing folder


def test_subtitles_round_trip(tmp_path):
    srt = tmp_path / "film.srt"
    srt.write_text("1\n00:00:01,000 --> 00:00:02,500\nMerhaba\n\n2\n00:00:03,000 --> 00:00:04,000\nDünya\n")
    vtt = ok(convert.convert(srt, "vtt"))
    assert vtt.read_text().startswith("WEBVTT\n\n00:00:01.000 --> 00:00:02.500\nMerhaba")
    back = ok(convert.convert(vtt, "srt"))
    assert back.read_text() == srt.read_text()
    assert ok(convert.convert(srt, "txt")).read_text() == "Merhaba\n\nDünya\n"


def test_vtt_comments_styles_and_cue_settings(tmp_path):
    vtt = tmp_path / "clip.vtt"
    raw = (
        "WEBVTT - Demo\r\n"
        "\r\n"
        "NOTE arrow --> comment\r"
        "00:00.500 --> 00:01.000\r"
        "ignored\r\n"
        "\r\n"
        "STYLE\r\n"
        "::cue { color: yellow; /* 00:00.000 --> 00:01.000 */ }\r\n"
        "\r\n"
        "REGION\r\n"
        "id:r1\r\n"
        "width:40%\r\n"
        "\r\n"
        "NOTE\r\n"
        "00:00.100 --> 00:00.200\r\n"
        "\r\n"
        "00:01.200 --> 00:02.500 align:start position:0%\r\n"
        "A --> B\r"
        "Devam\r\n"
        "\r\n"
        "cue-2\r\n"
        "01:02:03.400 --> 01:02:04.500 line:0%\r\n"
        "Son\r\n"
    )
    vtt.write_bytes(raw.encode("utf-8"))
    srt = ok(convert.convert(vtt, "srt"))
    assert srt.read_text() == (
        "1\n00:00:01,200 --> 00:00:02,500\nA --> B\nDevam\n\n"
        "2\n01:02:03,400 --> 01:02:04,500\nSon\n"
    )
    assert ok(convert.convert(vtt, "txt")).read_text() == "A --> B\nDevam\n\nSon\n"
    empty = tmp_path / "empty.vtt"
    empty.write_text("WEBVTT\n\nNOTE arrow --> only comment\n")
    r = convert.convert(empty, "srt")
    assert r.status == "failed" and "No subtitle lines found" in r.message


def test_tables(tmp_path):
    csv = tmp_path / "t.csv"
    csv.write_text('ad,not\n"Ali, Veli",90\n')
    assert ok(convert.convert(csv, "tsv")).read_text() == 'ad\tnot\nAli, Veli\t90\n'


def test_tables_uppercase_tsv(tmp_path):
    tsv = tmp_path / "DATA.TSV"
    tsv.write_text("ad\tnot\nAli, Veli\t90\n")
    csv_out = ok(convert.convert(tsv, "csv"))
    assert csv_out.read_text() == 'ad,not\n"Ali, Veli",90\n'
    back = ok(convert.convert(csv_out, "tsv"))
    assert back.read_text() == "ad\tnot\nAli, Veli\t90\n"


@pytest.mark.skipif(not shutil.which("bsdtar"), reason="bsdtar yok")
def test_archives(tmp_path):
    src = tmp_path / "paket.zip"
    with zipfile.ZipFile(src, "w") as z:
        z.writestr("ic/a.txt", "merhaba")
    gz = ok(convert.convert(src, "gz"))
    assert gz.name == "paket.tar.gz"
    with tarfile.open(gz) as t:
        assert t.extractfile("ic/a.txt").read() == b"merhaba"
    z2 = ok(convert.convert(gz, "zip"))
    assert z2.name == "paket (1).zip" and zipfile.ZipFile(z2).read("ic/a.txt") == b"merhaba"


def test_svg_to_jpg(tmp_path):
    svg = tmp_path / "logo.svg"
    svg.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20"><rect width="20" height="20" fill="teal"/></svg>')
    assert formats.sniff(ok(convert.convert(svg, "jpg"))) == "jpg"


def test_image_tools(png):
    before = png.read_bytes()
    small = ok(convert.convert(png, "tool:half"))
    assert small.name == "foto (small).png"
    import subprocess
    size = subprocess.run(["magick", "identify", "-format", "%wx%h", str(small)], capture_output=True, text=True).stdout
    assert size == "32x24"
    assert ok(convert.convert(png, "tool:compress")).name == "foto (compressed).png"
    rotated = ok(convert.convert(png, "tool:rotate"))
    assert subprocess.run(["magick", "identify", "-format", "%wx%h", str(rotated)],
                          capture_output=True, text=True).stdout == "48x64"
    out = ok(convert.convert([png, small], "tool:topdf"))
    assert formats.sniff(out) == "pdf" and out.name == "foto (pdf).pdf"
    assert png.read_bytes() == before


def test_pdf_tools(pdf):
    split = ok(convert.convert(pdf, "tool:pdf-split"))
    pages = sorted(split.iterdir())
    assert split.is_dir() and split.name == "rapor (pages)" and len(pages) == 2
    merged = ok(convert.convert(pages, "tool:pdf-merge"))
    assert formats.sniff(merged) == "pdf"
    assert formats.sniff(ok(convert.convert(pdf, "tool:pdf-compress"))) == "pdf"


def test_pdf_split_percent_in_name(pdf):
    src = pdf.rename(pdf.parent / "50% rapor.pdf")
    split = ok(convert.convert(src, "tool:pdf-split"))
    pages = sorted(split.iterdir())
    assert split.is_dir() and split.name == "50% rapor (pages)"
    assert [p.name for p in pages] == ["50% rapor-1.pdf", "50% rapor-2.pdf"]
    assert all(formats.sniff(p) == "pdf" for p in pages)


@pytest.mark.parametrize("tool,fmt", [("tool:mute", "mp4"), ("tool:frame", "png"), ("tool:video-rotate", "mp4"),
                                      ("tool:video-compress", "mp4")])
def test_video_tools(video, tool, fmt):
    assert formats.sniff(ok(convert.convert(video, tool))) == fmt


@pytest.mark.parametrize("tool,fmt", [("tool:normalize", "mp3"), ("tool:strip", "mp3"),
                                      ("tool:audio-compress", "mp3")])
def test_audio_tools(video, tool, fmt):
    mp3 = ok(convert.convert(video, "mp3"))
    assert formats.sniff(ok(convert.convert(mp3, tool))) == fmt


def test_zip_and_menus(png, pdf):
    out = ok(convert.convert([png, pdf], "tool:zip"))
    assert out.name == "Archive.zip" and sorted(zipfile.ZipFile(out).namelist()) == ["foto.png", "rapor.pdf"]
    gz = png.parent / "paket.tar.gz"
    gz.write_bytes(b"\x1f\x8b" + b"\0" * 20)
    assert ok(convert.convert([gz], "tool:zip")).name == "paket.zip"
    assert {t.fmt for t in tools_for(["png"])} == {"tool:compress", "tool:half", "tool:rotate", "tool:topdf"}
    assert "tool:pdf-merge" not in {t.fmt for t in tools_for(["pdf"])}
    assert "tool:pdf-merge" in {t.fmt for t in tools_for(["pdf", "pdf"])}
    assert tools_for(["png", "pdf"]) == []
    assert [a.fmt for a in actions_for(2)][-1] == "tool:zip" and TOOLS["tool:zip"].group


def test_copy_and_move_never_overwrite(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    a.mkdir(), b.mkdir()
    f = a / "x.txt"
    f.write_text("yeni")
    (b / "x.txt").write_text("eski")
    assert fileops.copy_to(f, b).name == "x (1).txt"
    moved = fileops.move_to(f, b)
    assert moved.name == "x (2).txt" and not f.exists() and moved.read_text() == "yeni"
    assert (b / "x.txt").read_text() == "eski"


def test_copy_and_move_hardlinkless_and_copystat_denied(tmp_path, monkeypatch):
    a, b = tmp_path / "a", tmp_path / "b"
    a.mkdir(), b.mkdir()
    f = a / "note.txt"
    f.write_bytes(b"hello")

    def fail_link(src, dst):
        raise OSError(errno.EPERM, os.strerror(errno.EPERM))

    def fail_copystat(src, dst, *, follow_symlinks=True):
        raise PermissionError("copystat denied")

    monkeypatch.setattr(os, "link", fail_link)
    monkeypatch.setattr(shutil, "copystat", fail_copystat)

    copied = fileops.copy_to(f, b)
    assert copied.name == "note.txt" and copied.read_bytes() == b"hello"
    moved = fileops.move_to(f, b)
    assert moved.name == "note (1).txt" and moved.read_bytes() == b"hello" and not f.exists()


def test_move_aborts_if_source_changes_during_fallback_copy(tmp_path, monkeypatch):
    a, b = tmp_path / "a", tmp_path / "b"
    a.mkdir(), b.mkdir()
    f = a / "growing.txt"
    f.write_bytes(b"abc")

    def fail_link(src, dst):
        raise OSError(errno.EXDEV, os.strerror(errno.EXDEV))

    def growing_copy(src, folder):
        dst = folder / src.name
        dst.write_bytes(src.read_bytes())
        src.write_bytes(b"abcdef")
        return dst

    monkeypatch.setattr(os, "link", fail_link)
    monkeypatch.setattr(fileops, "copy_to", growing_copy)

    with pytest.raises(OSError, match="incompletely"):
        fileops.move_to(f, b)
    assert f.exists() and f.read_bytes() == b"abcdef"
    assert not (b / "growing.txt").exists()


def test_copy_and_move_compound_tar_gz_collision_name(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    a.mkdir(), b.mkdir()
    f = a / "backup.tar.gz"
    f.write_bytes(b"new-archive")
    (b / "backup.tar.gz").write_bytes(b"old-archive")
    copied = fileops.copy_to(f, b)
    assert copied.name == "backup (1).tar.gz"
    moved = fileops.move_to(f, b)
    assert moved.name == "backup (2).tar.gz" and not f.exists()
    assert (b / "backup.tar.gz").read_bytes() == b"old-archive"


def test_gif_to_webm(tmp_path):
    gif = tmp_path / "anim.gif"
    import subprocess
    subprocess.run(["magick", "-size", "40x40", "xc:red", "xc:blue", "-loop", "0", str(gif)], check=True)
    assert formats.sniff(ok(convert.convert(gif, "webm"))) == "webm"  # gif pixels are gbrap; vp9 needs yuv420p


def test_normalize_wma(video):
    wma = ok(convert.convert(ok(convert.convert(video, "mp3")), "wma"))
    assert formats.detect(ok(convert.convert(wma, "tool:normalize"))).id == "wma"  # loudnorm's 192 kHz


@pytest.mark.skipif(not (shutil.which("soffice") and shutil.which("pandoc")), reason="LibreOffice/Pandoc yok")
def test_rtf_to_epub_and_docx(tmp_path):
    rtf = tmp_path / "not.rtf"
    rtf.write_text("{\\rtf1\\ansi Merhaba RTF\\par}")
    epub = ok(convert.convert(rtf, "epub"))
    assert any("Merhaba RTF" in zipfile.ZipFile(epub).read(n).decode(errors="replace")
               for n in zipfile.ZipFile(epub).namelist() if n.endswith("html"))
    assert formats.sniff(ok(convert.convert(rtf, "docx"))) == "docx"


def _make_tar_gz(path, fmt):
    data = b"merhaba"
    with tarfile.open(path, "w:gz", format=fmt) as tf:
        info = tarfile.TarInfo("ic/a.txt")
        info.size = len(data)
        tf.addfile(info, io.BytesIO(data))
    return path


def test_plain_gzip_is_not_tar_gz(tmp_path):
    plain = tmp_path / "hello.txt.gz"
    plain.write_bytes(gzip.compress(b"hello\n"))
    assert formats.sniff(plain) is None
    assert formats.detect(plain) is None
    assert formats.verify(plain, "gz") is False
    assert formats.by_extension("hello.txt.gz") is None


@pytest.mark.parametrize("tar_fmt", [tarfile.USTAR_FORMAT, tarfile.GNU_FORMAT, tarfile.PAX_FORMAT])
@pytest.mark.parametrize("suffix", [".tar.gz", ".tgz", ".bin"])
def test_valid_tar_gz_detected(tmp_path, tar_fmt, suffix):
    archive = _make_tar_gz(tmp_path / f"paket{suffix}", tar_fmt)
    assert formats.sniff(archive) == "gz"
    assert formats.detect(archive).id == "gz"
    assert formats.verify(archive, "gz") is True


def test_tar_gz_by_extension():
    assert formats.by_extension("archive.tar.gz").id == "gz"
    assert formats.by_extension("ARCHIVE.TAR.GZ").id == "gz"
    assert formats.by_extension("archive.tgz").id == "gz"


def test_corrupt_and_empty_gzip_not_tar_gz(tmp_path):
    corrupt = tmp_path / "bad.gz"
    corrupt.write_bytes(b"\x1f\x8b\x08\x00bad")
    assert formats.sniff(corrupt) is None
    zeros = tmp_path / "zeros.gz"
    zeros.write_bytes(gzip.compress(b"\0" * 512))
    assert formats.sniff(zeros) is None
