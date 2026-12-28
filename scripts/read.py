"""Fast Reader. Emit bounded JSON Lines, never modify source files."""

import argparse
import errno
import hashlib
import io
import json
import os
import re
import sqlite3
import sys
import time
import zipfile
from pathlib import Path

from cache import Cache

IMAGES = {".jpg", ".jpeg", ".png", ".webp", ".tif", ".tiff", ".bmp", ".gif"}
OFFICE = {".docx", ".pptx", ".xlsx"}
VERSION = "0.1.0"


def emit(**obj):
    try:
        print(json.dumps(obj, ensure_ascii=False), flush=True)
    except OSError as exc:
        # PowerShell may close the pipe after Select-Object -First.
        if exc.errno not in (errno.EPIPE, errno.EINVAL) or sys.stdout.isatty():
            raise
        sys.stdout = open(os.devnull, "w")
        raise SystemExit(0) from None


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def pages(spec, count):
    if not spec:
        return range(1, count + 1)
    chosen = set()
    for token in spec.split(","):
        a, _, b = token.partition("-")
        lo, hi = int(a), int(b or a)
        if not 1 <= lo <= hi <= count:
            raise ValueError(f"page outside 1..{count}")
        chosen.update(range(lo, hi + 1))
    return sorted(chosen)


def readable(text):
    clean = re.sub(r"\s", "", text)
    return (
        bool(clean)
        and clean.count("\ufffd") < max(1, len(clean) * 0.01)
        and any(c.isalnum() for c in clean)
    )


def rectangle(spec):
    coords = tuple(float(v) for v in spec.split(","))
    if len(coords) != 4 or not (
        0 <= coords[0] < coords[2] <= 100 and 0 <= coords[1] < coords[3] <= 100
    ):
        raise argparse.ArgumentTypeError(
            "expected left,top,right,bottom as percentages from 0 to 100"
        )
    return coords


def media(z):
    return [
        name
        for name in z.namelist()
        if name.startswith(("word/media/", "xl/media/", "ppt/media/"))
        and Path(name).suffix.lower() in IMAGES
    ]


def inventory(path, ext):
    """Cheap discovery. Do not start the OCR engine or persist previews."""
    if ext == ".pdf":
        import pymupdf

        with pymupdf.open(path) as doc:
            if doc.needs_pass:
                raise ValueError("encrypted PDF")
            yield (
                "summary",
                f"{len(doc)} pages, {len(doc.get_toc(simple=True))} bookmarks",
            )
            for i, page in enumerate(doc, 1):
                s = page.get_text().strip()
                images = page.get_image_info()
                yield (
                    i,
                    f"{len(s)} chars, {len(images)} images"
                    + ("" if readable(s) else " (check visually or OCR)"),
                )
    elif ext in OFFICE:
        with zipfile.ZipFile(path) as z:
            names = media(z)
            yield "summary", f"{len(names)} embedded raster images"
            for i, name in enumerate(names, 1):
                yield i, f"{name} ({z.getinfo(name).file_size} bytes)"
    elif ext in IMAGES:
        from PIL import Image

        with Image.open(path) as img:
            yield (
                "summary",
                f"{img.width}x{img.height}, {getattr(img, 'n_frames', 1)} frames",
            )
    else:
        yield "summary", f"{path.stat().st_size} bytes"


class Reader:
    def __init__(self, args):
        self.a = args
        self.cache = Cache(not (args.no_cache or args.inspect or args.outline))
        self.seen = {}
        self.ocr_count = self.retries = self.duplicates = 0

    def fetch(self, key, fn):
        if key in self.seen:
            self.duplicates += 1
            return self.seen[key]
        s = self.cache.get(key)
        if s is not None:
            try:
                value = json.loads(s)
                if isinstance(value, dict) and isinstance(value.get("text"), str):
                    return value
            except json.JSONDecodeError:
                pass
        result = fn()
        if result["text"].strip():
            self.cache.put(key, json.dumps(result, ensure_ascii=False))
        if len(self.seen) < 100 and len(result["text"]) < 32000:
            self.seen[key] = result
        return result

    def ocr(self, image):
        import vision

        text, score, retry = vision.recognize(
            image,
            self.a.mode,
            self.a.rotate,
            self.a.crop if self.ext != ".pdf" else None,
        )
        self.ocr_count += 1
        self.retries += int(retry)
        return dict(
            text=text, method="ocr", score=score, retried=retry, review=score < 0.85
        )

    def image(self, source, fingerprint):
        from PIL import Image

        with Image.open(source) as img:
            for i in pages(
                self.a.pages if self.ext in IMAGES else None,
                getattr(img, "n_frames", 1),
            ):

                def frame():
                    img.seek(i - 1)
                    if (
                        img.format == "JPEG"
                        and not self.a.crop
                        and self.a.mode != "fine"
                        and max(img.size) <= 2 * min(img.size)
                    ):
                        img.draft("RGB", (2400, 2400))
                    if img.width * img.height > 40_000_000:
                        raise ValueError(
                            "image over 40 MP: reduce dimensions before OCR"
                        )
                    return self.ocr(img.copy())

                yield i, self.fetch(f"{self.prefix}:image:{fingerprint}:{i}", frame)

    def pdf(self, path):
        import pymupdf
        from PIL import Image

        with pymupdf.open(path) as pdf:
            if pdf.needs_pass:
                raise ValueError("encrypted PDF")
            if self.a.outline:
                toc = pdf.get_toc()
                yield (
                    "outline",
                    dict(
                        text="\n".join(f"{page} {name}" for _, name, page in toc)
                        or f"{len(pdf)} pages, no bookmarks",
                        method="outline",
                    ),
                )
                return
            for i in pages(self.a.pages, len(pdf)):

                def page_text():
                    page = pdf[i - 1]
                    region = page.rect
                    if self.a.crop:
                        region = pymupdf.Rect(
                            *(
                                v * dim / 100
                                for v, dim in zip(
                                    self.a.crop, [region.width, region.height] * 2
                                )
                            )
                        )
                    text = page.get_text(
                        sort=True, clip=region * page.derotation_matrix
                    ).strip()
                    images = page.get_image_info()
                    area = max(
                        (pymupdf.Rect(pic["bbox"]).get_area() for pic in images),
                        default=0.0,
                    )
                    scan = area > 0.55 * page.rect.get_area() and len(text) < 60
                    if self.a.ocr == "off" or (
                        self.a.ocr == "auto"
                        and readable(text)
                        and not scan
                        and not self.a.crop
                    ):
                        return dict(
                            text=text,
                            method="pdf",
                            images=len(images),
                            review=not readable(text),
                        )
                    scale = min(
                        (260 if self.a.mode == "fine" else 195) / 72,
                        (14e6 / max(1, region.get_area())) ** 0.5,
                        10000 / max(1, region.width, region.height),
                    )
                    pix = page.get_pixmap(
                        matrix=pymupdf.Matrix(scale, scale),
                        clip=region,
                        colorspace=pymupdf.csRGB,
                        alpha=False,
                    )
                    img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
                    del pix
                    item = self.ocr(img)
                    if not item["text"] and readable(text):
                        return dict(text=text, method="pdf-fallback", review=True)
                    return item

                yield i, self.fetch(f"{self.key}:page:{i}", page_text)

    def office(self, path):
        if self.ext == ".xlsx" and not self.a.media:
            from openpyxl import load_workbook

            book = load_workbook(path, read_only=True, data_only=True, keep_links=False)
            try:
                for sheet in book:
                    yield sheet.title, dict(text=f"[{sheet.title}]", method="xlsx")
                    if self.a.outline:
                        continue
                    # Limit memory to a block of rows even for large sheets.
                    chunk = []
                    size = 0
                    for row_no, row in enumerate(sheet.values, 1):
                        line = "\t".join(
                            "" if v is None else str(v) for v in row
                        ).rstrip()
                        chunk.append(line)
                        size += len(line)
                        if size >= 32000 or len(chunk) >= 256:
                            yield (
                                f"{sheet.title}!{row_no - len(chunk) + 1}:{row_no}",
                                dict(text="\n".join(chunk) + "\n", method="xlsx"),
                            )
                            chunk = []
                            size = 0
                    if chunk:
                        yield (
                            f"{sheet.title}!{row_no - len(chunk) + 1}:{row_no}",
                            dict(text="\n".join(chunk), method="xlsx"),
                        )
            finally:
                book.close()

        def extract():
            if self.ext == ".docx":
                from docx import Document
                from docx.table import Table

                parts = []
                for p in Document(path).iter_inner_content():
                    if isinstance(p, Table):
                        if not self.a.outline:
                            parts.extend(
                                "\t".join(c.text for c in row.cells) for row in p.rows
                            )
                    elif not self.a.outline or re.match(
                        "Heading|Title|标题", p.style.name, re.I
                    ):
                        parts.append(p.text)
                text = "\n".join(parts)
            elif self.ext == ".pptx":
                from pptx import Presentation

                slides = Presentation(path).slides
                parts = []
                for i in pages(self.a.pages, len(slides)):
                    slide = slides[i - 1]
                    parts.append(f"[slide {i}]")
                    for shape in slide.shapes:
                        if shape.has_text_frame:
                            parts.append(shape.text)
                        if shape.has_table:
                            parts.extend(
                                "\t".join(c.text for c in row.cells)
                                for row in shape.table.rows
                            )
                text = "\n".join(parts)
            return dict(text=text, method=self.ext[1:])

        if not self.a.media and self.ext != ".xlsx":
            if self.a.outline:
                yield "outline", extract()
                return
            yield (
                "body",
                self.fetch(f"{self.key}:{self.a.pages}:{self.a.outline}", extract),
            )
        if self.a.ocr == "all" or self.a.media:
            with zipfile.ZipFile(path) as z:
                names = media(z)
                for index in pages(self.a.media, len(names)):
                    name = names[index - 1]
                    if z.getinfo(name).file_size > 64_000_000:
                        raise ValueError(f"{name} exceeds 64 MB")
                    data = z.read(name)
                    for i, item in self.image(
                        io.BytesIO(data), hashlib.sha256(data).hexdigest()
                    ):
                        yield f"{name}:{i}", item

    def units(self, path):
        self.ext = path.suffix.lower()
        self.prefix = f"{VERSION}:{self.a.mode}:{self.a.rotate}:{self.a.crop}"
        if not path.is_file():
            raise ValueError("expected an existing regular file")
        if self.ext in OFFICE:
            with zipfile.ZipFile(path) as archive:
                entries = archive.infolist()
                if (
                    len(entries) > 20000
                    or sum(i.file_size for i in entries) > 512_000_000
                ):
                    raise ValueError(
                        "Office archive exceeds 20000 entries or 512 MB expanded"
                    )
                if any(i.flag_bits & 1 for i in entries):
                    raise ValueError("encrypted Office archive")
        if self.a.inspect:
            for unit, description in inventory(path, self.ext):
                yield unit, dict(text=description, method="inventory")
            return
        if self.a.media and self.ext not in OFFICE:
            raise ValueError("--media selects Office images only")
        if self.a.crop and self.ext not in IMAGES | {".pdf"} and not self.a.media:
            raise ValueError("--crop requires an image, PDF or Office --media")
        if self.a.pages and self.ext not in IMAGES | {".pdf", ".pptx"}:
            raise ValueError("pages only for PDF, slides or image frames")
        if self.a.outline and self.ext not in {".docx", ".pdf", ".xlsx"}:
            raise ValueError("outline only for DOCX, PDF or XLSX")
        if self.ext in {".txt", ".md", ".csv", ".tsv", ".json"}:
            with path.open("r", encoding="utf-8-sig") as f:
                for i, line in enumerate(f, 1):
                    yield i, dict(text=line, method="text")
            return
        fp = (
            digest(path)
            if not (self.a.outline or self.a.media or self.ext == ".xlsx")
            else ""
        )
        self.key = f"{self.prefix}:{fp}:{self.ext}:{self.a.ocr}"
        if self.ext == ".pdf":
            yield from self.pdf(path)
        elif self.ext in IMAGES:
            if self.a.ocr == "off":
                raise ValueError("image requires OCR")
            yield from self.image(path, fp)
        elif self.ext in OFFICE:
            yield from self.office(path)
        else:
            raise ValueError("unsupported file type")


def snippets(text, term, radius):
    if not term:
        yield 0, text
        return
    start = end = None
    for m in re.finditer(re.escape(term), text, re.I):
        lo = max(0, m.start() - radius)
        if end is not None and lo > end:
            yield start, text[start:end]
            start = None
        if start is None:
            start = lo
        end = m.end() + radius
    if start is not None:
        yield start, text[start:end]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--version", action="version", version=f"Fast Reader {VERSION}")
    p.add_argument("files", nargs="*", type=Path)
    p.add_argument("--pages")
    p.add_argument("--media", help="Office image number(s) from --inspect")
    p.add_argument("--crop", type=rectangle, help="left,top,right,bottom in percent")
    p.add_argument("--find")
    p.add_argument(
        "--context",
        type=int,
        help="characters on each side; explicit values can span batches",
    )
    p.add_argument("--limit", type=int, default=6000)
    p.add_argument(
        "--records", type=int, default=60, help="maximum result rows, excluding status"
    )
    p.add_argument("--offset", type=int, default=0)
    p.add_argument("--mode", choices=["auto", "fine", "photo"], default="auto")
    p.add_argument("--ocr", choices=["auto", "all", "off"], default="auto")
    p.add_argument("--rotate", type=int, choices=[0, 90, 180, 270], default=0)
    for flag in ["no-cache", "clear-cache", "outline", "stats", "inspect", "profile"]:
        p.add_argument("--" + flag, action="store_true")
    a = p.parse_args()
    if a.clear_cache:
        if a.files or a.no_cache:
            p.error("run --clear-cache alone")
        try:
            Cache(True).clear()
        except (RuntimeError, OSError, sqlite3.Error) as exc:
            emit(cleared=False, error=str(exc), errors=1)
            return 1
        emit(cleared=True)
        return
    if a.context is None:
        a.context = min(180, max(0, (a.limit - len(a.find or "")) // 2))
    if not a.files or a.limit < 1 or a.records < 1 or min(a.offset, a.context) < 0:
        p.error("provide files and valid limits")
    if a.find and len(a.find) > a.limit:
        p.error("limit must be at least the query length")
    if a.inspect and (a.pages or a.media or a.crop or a.outline):
        p.error("use --inspect before selecting pages or images")
    if a.media and (a.pages or a.outline or a.ocr == "off"):
        p.error("--media selects image numbers independently of document pages")
    if a.ocr == "all" and (
        a.outline or (a.pages and any(f.suffix.lower() == ".pptx" for f in a.files))
    ):
        p.error("embedded image extraction is document-wide")
    start = time.perf_counter()
    r = Reader(a)
    remaining, skip = a.limit, a.offset
    count = errors = review = total = records = 0
    truncated = False
    for path in a.files:
        if truncated:
            break
        try:
            for unit, item in r.units(path):
                count += 1
                review += int(item.get("review", False))
                total += len(item["text"])
                if a.stats:
                    continue
                radius = a.context
                for pos, value in snippets(item["text"], a.find, radius):
                    if not value:
                        continue
                    if skip and skip >= len(value):
                        skip -= len(value)
                        continue
                    if not remaining:
                        truncated = True
                        break
                    if a.find and records and not skip:
                        first_match = re.search(re.escape(a.find), value, re.I)
                        if first_match and first_match.end() > remaining:
                            truncated = True
                            break
                    part = value[skip : skip + remaining]
                    emit(
                        file=path.name,
                        unit=unit,
                        offset=pos + skip,
                        **{**item, "text": part},
                    )
                    records += 1
                    remaining -= len(part)
                    # A full budget is a conservative continuation flag. Never OCR
                    # an extra page just to determine whether another match exists.
                    truncated = not remaining or records >= a.records
                    skip = 0
                    if truncated:
                        break
                if truncated:
                    break
        except Exception as e:
            emit(file=path.name, error=str(e))
            errors += 1
    metrics = {}
    if a.profile:
        import psutil

        usage = psutil.Process().memory_info()
        if hasattr(usage, "peak_wset"):
            metrics["peak_mb"] = round(usage.peak_wset / 1e6, 1)
        elif sys.platform in ("darwin", "linux"):
            import resource

            peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            metrics["peak_mb"] = round(
                peak * (1 if sys.platform == "darwin" else 1024) / 1e6, 1
            )
    emit(
        units_scanned=count,
        review_units=review,
        chars_scanned=total,
        returned=a.limit - remaining,
        next_offset=a.offset + a.limit - remaining if truncated else None,
        truncated=truncated,
        cache_hits=r.cache.hits,
        cache_warning=r.cache.warning,
        duplicates=r.duplicates,
        ocr_units=r.ocr_count,
        retries=r.retries,
        errors=errors,
        elapsed_ms=round(1000 * (time.perf_counter() - start)),
        **metrics,
    )
    return int(errors > 0)


if __name__ == "__main__":
    sys.exit(main())
