"""Try every conversion and tool the wheels offer, on real sample files.

    python tests/matrix.py [OUT_DIR]

Prints one line per attempt and a summary. Samples are made with the same tools
Whirl uses; a sample that cannot be made (e.g. no LibreOffice) is reported, not hidden.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from whirl import convert, formats  # noqa: E402
from whirl.registry import targets_for  # noqa: E402
from whirl.tools import TOOLS, tools_for  # noqa: E402


def sh(*argv: str) -> None:
    subprocess.run(argv, check=True, capture_output=True, timeout=180)


def lo(src: Path, ext: str, out: Path) -> Path:
    """Sample made by LibreOffice (only for formats nothing else writes)."""
    with tempfile.TemporaryDirectory() as tmp:
        sh("soffice", f"-env:UserInstallation=file://{tmp}/p", "--headless", "--convert-to", ext,
           "--outdir", tmp, str(src))
        made = Path(tmp, f"{src.stem}.{ext}")
        dst = out / f"ornek.{ext}"
        shutil.move(made, dst)
        return dst


def samples(d: Path) -> dict[str, Path]:
    s: dict[str, Path] = {}

    def make(fmt, fn):
        try:
            s[fmt] = fn()
        except (subprocess.SubprocessError, OSError) as exc:
            print(f"ÖRNEK YOK  {fmt:6} {exc}")

    p = d / "ornek.png"
    sh("magick", "-size", "120x80", "gradient:teal-white", str(p))
    s["png"] = p
    for f in ("jpg", "webp", "avif", "tiff", "gif", "bmp", "ico", "heic"):
        make(f, lambda f=f: (sh("magick", str(p), f"{f.upper()}:{d / ('ornek.' + f)}"), d / f"ornek.{f}")[1])
    svg = d / "ornek.svg"
    svg.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="40" height="30"><rect width="40" height="30" fill="teal"/></svg>')
    s["svg"] = svg
    ps = d / "p.ps"
    ps.write_text("%!PS\n/Helvetica findfont 24 scalefont setfont\n72 700 moveto (Birinci sayfa) show showpage\n"
                  "72 700 moveto (Ikinci sayfa) show showpage\n")
    make("pdf", lambda: (sh("gs", "-q", "-dSAFER", "-dBATCH", "-dNOPAUSE", "-sDEVICE=pdfwrite",
                            f"-sOutputFile={d / 'ornek.pdf'}", str(ps)), d / "ornek.pdf")[1])

    mp4 = d / "ornek.mp4"
    sh("ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=d=3:s=320x240", "-f", "lavfi", "-i", "sine=d=3",
       "-shortest", "-pix_fmt", "yuv420p", str(mp4))
    s["mp4"] = mp4
    for f in ("mkv", "mov", "webm", "avi", "wmv"):
        make(f, lambda f=f: (sh("ffmpeg", "-loglevel", "error", "-i", str(mp4), str(d / f"ornek.{f}")), d / f"ornek.{f}")[1])
    for f, extra in (("mp3", []), ("m4a", []), ("wav", []), ("flac", []), ("aac", []), ("ogg", ["-c:a", "libvorbis"]),
                     ("opus", []), ("aiff", []), ("wma", [])):
        make(f, lambda f=f, extra=extra: (sh("ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "sine=d=3", *extra,
                                             str(d / f"ornek.{f}")), d / f"ornek.{f}")[1])

    md = d / "ornek.md"
    md.write_text("# Başlık\n\nBir **paragraf** ve [bağlantı](https://example.org).\n\n- madde 1\n- madde 2\n")
    s["md"] = md
    (d / "ornek.txt").write_text("Düz metin.\n\nİkinci paragraf.\n")
    s["txt"] = d / "ornek.txt"
    (d / "ornek.html").write_text("<!doctype html><html><body><h1>Başlık</h1><p>Paragraf.</p></body></html>")
    s["html"] = d / "ornek.html"
    (d / "ornek.rtf").write_text("{\\rtf1\\ansi{\\fonttbl\\f0 Helvetica;}\\f0 Merhaba RTF\\par}")
    s["rtf"] = d / "ornek.rtf"
    make("docx", lambda: (sh("pandoc", str(md), "-o", str(d / "ornek.docx")), d / "ornek.docx")[1])
    make("epub", lambda: (sh("pandoc", str(md), "--metadata", "title=Ornek", "-o", str(d / "ornek.epub")),
                          d / "ornek.epub")[1])
    make("pptx", lambda: (sh("pandoc", str(md), "-o", str(d / "ornek.pptx")), d / "ornek.pptx")[1])
    make("doc", lambda: lo(s["docx"], "doc", d))
    make("ppt", lambda: lo(s["pptx"], "ppt", d))

    (d / "ornek.csv").write_text('ad,not\n"Ali, Veli",90\nAyşe,85\n')
    s["csv"] = d / "ornek.csv"
    (d / "ornek.tsv").write_text("ad\tnot\nAli\t90\n")
    s["tsv"] = d / "ornek.tsv"
    make("xlsx", lambda: lo(s["csv"], "xlsx", d))
    make("ods", lambda: lo(s["csv"], "ods", d))
    make("xls", lambda: lo(s["csv"], "xls", d))

    (d / "ornek.srt").write_text("1\n00:00:01,000 --> 00:00:02,000\nMerhaba\n")
    s["srt"] = d / "ornek.srt"
    (d / "ornek.vtt").write_text("WEBVTT\n\n00:01.000 --> 00:02.000\nMerhaba\n")
    s["vtt"] = d / "ornek.vtt"
    with zipfile.ZipFile(d / "ornek.zip", "w") as z:
        z.writestr("ic/a.txt", "merhaba")
    s["zip"] = d / "ornek.zip"
    make("tar", lambda: (sh("bsdtar", "-cf", str(d / "ornek.tar"), "-C", str(d), "ornek.txt"), d / "ornek.tar")[1])
    make("gz", lambda: (sh("bsdtar", "-czf", str(d / "ornek.tar.gz"), "-C", str(d), "ornek.txt"), d / "ornek.tar.gz")[1])
    make("rar", lambda: (sh("rar", "a", "-idq", str(d / "ornek.rar"), str(d / "ornek.txt")), d / "ornek.rar")[1])
    return s


def main() -> int:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(tempfile.mkdtemp(prefix="whirl-matrix-"))
    out.mkdir(parents=True, exist_ok=True)
    src_dir = out / "ornekler"
    src_dir.mkdir(exist_ok=True)
    s = samples(src_dir)
    for f in formats.FORMATS:
        if f not in s:
            print(f"ÖRNEK YOK  {f}")
    ok = fail = blocked = 0
    failures = []
    for fmt, path in s.items():
        work = out / fmt
        work.mkdir(exist_ok=True)
        src = work / path.name
        shutil.copy2(path, src)
        jobs = [(t.fmt, t.missing) for t in targets_for({fmt})] + [(t.fmt, t.missing) for t in tools_for([fmt])]
        jobs += [(t.fmt, t.missing) for t in tools_for([fmt, fmt]) if TOOLS[t.fmt].min_files > 1] + [("tool:zip", "")]
        for job, missing in jobs:
            label = f"{fmt:5} → {job}"
            if missing:
                blocked += 1
                print(f"EKSİK      {label}  ({missing})")
                continue
            srcs = [src, src] if job in TOOLS and TOOLS[job].min_files > 1 else src
            t = time.monotonic()
            r = convert.convert(srcs, job)
            took = time.monotonic() - t
            if r.status == "ok":
                ok += 1
                print(f"OK         {label}  {r.output.name}  {took:.1f}s")
            else:
                fail += 1
                failures.append(f"{label}: {r.message}")
                print(f"HATA       {label}  {r.message}")
    print(f"\n{ok} başarılı, {fail} hatalı, {blocked} eksik araç. Çıktılar: {out}")
    for f in failures:
        print("  -", f)
    return 1 if fail else 0


if __name__ == "__main__":
    sys.exit(main())
