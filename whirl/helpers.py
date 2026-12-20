"""Multi-step conversions, run as a child process so convert.py can cancel them.

Standard library only, and of Whirl only i18n.py: engines run it by path
(python helpers.py OP ...), so it works however Whirl itself was started.
Every op writes only to the destination it is given.
"""

from __future__ import annotations

import csv
import html
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

if __package__:
    from whirl.i18n import _
else:  # run by path, as the engines do
    from i18n import _


def run(argv: list[str]) -> None:
    subprocess.run(argv, check=True, stdin=subprocess.DEVNULL, stdout=sys.stderr)


def soffice(src: str, dst: str, infilter: str, spec: str, pages: str = "") -> None:
    """LibreOffice writes `<stem>.<ext>` into a folder of its choice; convert there and
    move the one result to dst. A private profile lets it run while LibreOffice is open.
    pages=png|jpg: export PDF, then every page as an image into the folder dst."""
    with tempfile.TemporaryDirectory(prefix="whirl-lo-") as tmp:
        out = Path(tmp, "out")
        argv = ["soffice", f"-env:UserInstallation=file://{tmp}/profile", "--headless", "--norestore",
                "--convert-to", spec, "--outdir", str(out)]
        run(argv + ([f"--infilter={infilter}"] if infilter else []) + [str(Path(src).resolve())])
        made = list(out.iterdir()) if out.is_dir() else []
        if len(made) != 1:
            sys.exit(_("LibreOffice produced no output"))
        if pages:
            pdftoppm(str(made[0]), dst, pages, Path(src).stem)
        else:
            shutil.move(made[0], dst)


def lo_epub(src: str, dst: str, title: str) -> None:
    with tempfile.TemporaryDirectory(prefix="whirl-epub-") as tmp:
        docx = str(Path(tmp, "ara.docx"))
        soffice(src, docx, "", "docx:MS Word 2007 XML")
        run(["pandoc", "-f", "docx", "-t", "epub", "--metadata", f"title={title}", "-o", dst, docx])


def pdftoppm(src: str, folder: str, fmt: str, stem: str, dpi: str = "300") -> None:
    flag = ["-jpeg", "-jpegopt", "quality=90"] if fmt == "jpg" else ["-png"]
    run(["pdftoppm", "-r", dpi, *flag, "--", src, str(Path(folder, stem))])


def pdf_epub(src: str, dst: str, title: str) -> None:
    text = subprocess.run(["pdftotext", "-enc", "UTF-8", "--", src, "-"], check=True,
                          capture_output=True, text=True).stdout
    paras = [p.strip() for p in re.split(r"\n\s*\n|\f", text) if p.strip()]
    body = "".join(f"<p>{html.escape(p)}</p>\n" for p in paras)
    page = f"<html><head><title>{html.escape(title)}</title></head><body>{body}</body></html>"
    subprocess.run(["pandoc", "-f", "html", "-t", "epub", "--metadata", f"title={title}", "-o", dst],
                   input=page, text=True, check=True, stdout=sys.stderr)


_CUE = re.compile(r"^\s*((?:\d+:)?\d\d:\d\d[,.]\d{3})\s*-->\s*((?:\d+:)?\d\d:\d\d[,.]\d{3})(?:\s.*)?$")


def subtitles(src: str, dst: str, fmt: str) -> None:
    text = Path(src).read_text(encoding="utf-8-sig", errors="replace").replace("\r\n", "\n").replace("\r", "\n")
    out = []
    for block in re.split(r"\n\s*\n", text.strip()):
        lines = block.splitlines()
        first = next((line.strip() for line in lines if line.strip()), "")
        if (first in {"WEBVTT", "NOTE", "STYLE", "REGION"}
                or first.startswith(("WEBVTT ", "WEBVTT\t", "NOTE ", "NOTE\t"))):
            continue
        found = next(((n, m) for n, line in enumerate(lines) if (m := _CUE.match(line))), None)
        if found is None:
            continue
        at, match = found
        words = lines[at + 1:]
        if fmt == "txt":
            out.append("\n".join(words))
        elif fmt == "srt":
            start, end = (_full(t).replace(".", ",") for t in (match.group(1), match.group(2)))
            out.append(f"{len(out) + 1}\n{start} --> {end}\n" + "\n".join(words))
        else:
            start, end = (_full(t).replace(",", ".") for t in (match.group(1), match.group(2)))
            out.append(f"{start} --> {end}\n" + "\n".join(words))
    if not out:
        sys.exit(_("No subtitle lines found"))
    head = "WEBVTT\n\n" if fmt == "vtt" else ""
    Path(dst).write_text(head + "\n\n".join(out) + "\n", encoding="utf-8")


def _full(t: str) -> str:
    return t if t.count(":") == 2 else "00:" + t  # VTT may leave out the hours


def table(src: str, dst: str, fmt: str) -> None:
    with open(src, newline="", encoding="utf-8-sig", errors="replace") as fh:
        rows = list(csv.reader(fh, delimiter="\t" if (src.lower().endswith(".tsv") or fmt == "csv") else ","))
    with open(dst, "w", newline="", encoding="utf-8") as fh:
        csv.writer(fh, delimiter="\t" if fmt == "tsv" else ",").writerows(rows)


def make_zip(dst: str, *srcs: str) -> None:
    used: set[str] = set()
    with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as z:
        for s in srcs:
            name, n = Path(s).name, 1
            while name in used:  # two "a.txt" from different folders
                name = f"{Path(s).stem} ({n}){Path(s).suffix}"
                n += 1
            used.add(name)
            z.write(s, name)


if __name__ == "__main__":
    op, *args = sys.argv[1:]
    try:
        {"soffice": soffice, "lo_epub": lo_epub, "pdf_epub": pdf_epub, "subtitles": subtitles, "table": table,
         "zip": make_zip, "pdftoppm": pdftoppm}[op](*args)
    except subprocess.CalledProcessError as exc:
        sys.exit(_("{program} failed (exit code {code})").format(program=os.path.basename(exc.cmd[0]), code=exc.returncode))
