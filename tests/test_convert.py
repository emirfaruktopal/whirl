import hashlib
import os
import threading
import time

import pytest

from whirl import convert, formats


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest(), p.stat().st_mtime_ns


@pytest.mark.parametrize("fmt", ["jpg", "webp", "avif", "tiff", "gif", "bmp", "ico"])
def test_image_output_is_really_that_format_and_original_untouched(png, fmt):
    before = digest(png)
    r = convert.convert(png, fmt)
    assert r.status == "ok", r.message
    assert r.output == png.with_suffix(f".{fmt}") and formats.sniff(r.output) == fmt
    assert digest(png) == before


@pytest.mark.parametrize("fmt", ["mkv", "webm", "avi", "mov", "wmv", "gif", "mp3"])
def test_video_conversions(video, fmt):
    r = convert.convert(video, fmt)
    assert r.status == "ok", r.message
    assert formats.detect(r.output).id == fmt


@pytest.mark.parametrize("fmt", ["m4a", "wav", "flac", "aac", "ogg", "opus", "aiff", "wma"])
def test_audio_conversions(video, fmt):
    mp3 = convert.convert(video, "mp3").output
    r = convert.convert(mp3, fmt)
    assert r.status == "ok", r.message
    assert formats.detect(r.output).id == fmt


def test_never_overwrites(png):
    taken = png.with_suffix(".webp")
    taken.write_bytes(b"benim")
    names = [convert.convert(png, "webp").output.name for _ in range(2)]
    assert taken.read_bytes() == b"benim" and names == ["foto (1).webp", "foto (2).webp"]


def test_failures_leave_nothing_behind(tmp_path, png):
    bad = tmp_path / "bozuk.png"
    bad.write_bytes(b"\x89PNG\r\n\x1a\n" + b"x" * 50)
    r = convert.convert(bad, "jpg")
    assert r.status == "failed" and r.message
    assert convert.convert(tmp_path / "yok.png", "jpg").status == "failed"
    assert convert.convert(png, "png").status == "skipped"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["bozuk.png", "foto.png"]


def test_read_only_folder(png):
    os.chmod(png.parent, 0o555)
    try:
        r = convert.convert(png, "jpg")
    finally:
        os.chmod(png.parent, 0o755)
    assert r.status == "failed" and "Cannot write" in r.message


def test_progress_and_cancel(video):
    seen = []
    assert convert.convert(video, "mkv", on_progress=seen.append).status == "ok"
    assert seen[-1] == 1.0 and all(0 <= x <= 1 for x in seen)
    ev = threading.Event()
    threading.Timer(0.3, ev.set).start()
    t = time.monotonic()
    r = convert.convert(video, "webm", ev)
    assert r.status == "cancelled" and time.monotonic() - t < 5
    assert not video.with_suffix(".webm").exists()
    assert not [p for p in video.parent.iterdir() if p.name.startswith(".")]


def test_undo_guard(png):
    r = convert.convert(png, "jpg")
    assert convert.can_undo(r)
    time.sleep(0.01)
    r.output.write_bytes(b"degisti")
    assert not convert.can_undo(r)


def test_mixed_type_tool_reports_offending_format(png, tmp_path):
    txt = tmp_path / "not.txt"
    txt.write_text("merhaba")
    r = convert.convert([png, txt], "tool:topdf")
    assert r.status == "failed"
    assert "TXT" in r.message and "PNG" not in r.message
