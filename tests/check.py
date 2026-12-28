"""Offline acceptance tests with synthetic fixtures only."""

import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import pymupdf
from docx import Document
from openpyxl import Workbook
from PIL import Image, ImageDraw, ImageFont
from pptx import Presentation
from pptx.util import Inches

root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "scripts"))
from cache import Cache  # noqa: E402


def run(*args):
    start = time.perf_counter()
    proc = subprocess.Popen(
        [sys.executable, "-B", str(root / "scripts/read.py"), "--profile", *args],
        stdout=subprocess.PIPE,
        env={**os.environ, "FAST_READER_CACHE_DIR": str(tmp / "FastReader")},
    )
    try:
        out = proc.communicate(timeout=100)[0]
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()
        raise
    if proc.returncode:
        raise ValueError(out.decode())
    rows = [json.loads(line) for line in out.decode().splitlines()]
    data = rows.pop()
    assert not data.get("cache_warning"), data
    print(
        Path(args[0]).name,
        round(time.perf_counter() - start, 2),
        "s",
        data.get("peak_mb"),
        "MB",
        "ocr",
        data.get("ocr_units"),
        "hits",
        data.get("cache_hits"),
        flush=True,
    )
    return "".join(r["text"] for r in rows).replace(" ", ""), data


with tempfile.TemporaryDirectory() as name:
    tmp = Path(name)
    font = ImageFont.load_default(size=48)
    for candidate in [
        "C:/Windows/Fonts/msyh.ttc",
        "/System/Library/Fonts/PingFang.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    ]:
        if Path(candidate).is_file():
            font = ImageFont.truetype(candidate, 48)
            break
    else:
        print("Using Pillow Latin OCR fixtures")

    def label(value):
        return value if Path(candidate).is_file() else "Test " + value.split()[-1]

    image = Image.new("RGB", (1800, 1000), "white")
    ImageDraw.Draw(image).text(
        (100, 200), label("课程报告 2026 测试 12345"), font=font, fill="black"
    )
    pic = tmp / "image.png"
    image.save(pic)
    original = pic.read_bytes()
    tall = Image.new("RGB", (650, 4800), "white")
    for i in range(8):
        ImageDraw.Draw(tall).text(
            (40, i * 600 + 90), label(f"图片识别 202{i}"), font=font, fill="black"
        )
    tall.save(tmp / "long.png")
    exif = Image.Exif()
    exif[274] = 6
    image.transpose(Image.Transpose.ROTATE_90).save(tmp / "rotated.jpg", exif=exif)
    pdf = tmp / "mixed.pdf"
    with pymupdf.open() as doc:
        doc.new_page().insert_text((60, 60), "Searchable content")
        page = doc.new_page(width=900, height=500)
        page.insert_image(page.rect, filename=str(pic))
        doc.save(pdf)
    word = Document()
    word.add_heading("材料", 1)
    word.add_paragraph("甲" * 300 + "循环队列" + "乙" * 300)
    word.add_picture(str(pic))
    path = tmp / "test.docx"
    word.save(path)
    text, stats = run(path, "--find", "循环队列", "--limit", "40", "--no-cache")
    assert "循环队列" in text and not (tmp / "FastReader").exists()
    text, stats = run(
        pic, pic, tmp / "long.png", tmp / "rotated.jpg", pdf, path, "--ocr", "all"
    )
    assert stats["duplicates"] >= 2 and text.count("12345") >= 4
    assert "循环队列" in text
    assert all(f"202{i}" in text for i in range(8))
    assert pic.read_bytes() == original
    assert run(pic)[1]["cache_hits"] == 1
    photo = Image.new("RGB", (2060, 1210), "#303030")
    photo.paste(image, (110, 110))
    photo.save(tmp / "photo.jpg", quality=90)
    assert "12345" in run(tmp / "photo.jpg", "--mode", "photo")[0]
    assert run(pic, "--crop", "0,60,100,90")[0] == ""
    many = Image.new("RGB", (550, 4400), "white")
    for i in range(10):
        ImageDraw.Draw(many).text(
            (40, 100 + 430 * i), label("未通过 12345"), font=font, fill="black"
        )
    many.save(tmp / "similar.png")
    repeat = run(tmp / "similar.png")[0]
    assert repeat.count("12345") == 10, repeat
    assert run(tmp / "similar.png", "--crop", "0,0,100,20")[0].count("12345") == 2
    assert run(tmp / "similar.png", "--inspect")[1]["ocr_units"] == 0
    assert "1embedded" in run(path, "--inspect")[0]
    assert "12345" in run(path, "--media", "1")[0]
    assert run(path, "--outline")[0] == "材料"
    other = Document()
    other.add_heading("其他", 1)
    other.save(tmp / "other.docx")
    assert run(path, tmp / "other.docx", "--outline")[0] == "材料其他"
    assert run(pdf, "--inspect")[1]["ocr_units"] == 0
    assert run(pdf, "--limit", "18", "--no-cache")[1]["ocr_units"] == 0
    wide = Image.new("RGB", (2650, 1890), "white")
    for i in range(4):
        for x, num in [(50, 3000), (2150, 4000)]:
            ImageDraw.Draw(wide).text(
                (x, 80 + i * 500), label(f"测试 {num + i}"), font=font, fill="black"
            )
    wide.save(tmp / "wide.png")
    lines = run(tmp / "wide.png", "--mode", "fine")[0]
    for i in range(3):
        assert (
            lines.index(str(3000 + i))
            < lines.index(str(4000 + i))
            < lines.index(str(3001 + i))
        ), lines
    assert "12345" in run(pdf, "--pages", "2", "--crop", "0,10,80,45")[0]
    blank = Image.new("L", (512, 512), 255)
    blank.save(tmp / "blank.png")
    assert run(tmp / "blank.png")[1]["review_units"] == 1
    ImageDraw.Draw(blank).ellipse((150, 130, 280, 260), fill=180)
    blank.save(tmp / "blank.png")
    assert run(tmp / "blank.png")[1]["retries"] == 1
    text, stats = run(pdf)
    assert "Searchable" in text and "12345" in text and stats["ocr_units"] == 1
    assert run(pdf, "--pages", "1")[1]["ocr_units"] == 0
    run(path)
    assert run(path)[1]["cache_hits"] == 1
    word.add_paragraph("内容已修改")
    word.save(path)
    assert "已修改" in run(path)[0]
    book = Workbook()
    book.active.append(["测试", 123])
    book.save(tmp / "book.xlsx")
    assert "测试" in run(tmp / "book.xlsx")[0]
    content = tmp / "text.txt"
    content.write_text("abc\ndef\nghi", encoding="utf-8")
    batch, s = run(content, "--records", "2")
    assert (
        batch == "abc\ndef\n"
        and run(content, "--offset", str(s["next_offset"]))[0] == "ghi"
    )
    deck = Presentation()
    slide = deck.slides.add_slide(deck.slide_layouts[6])
    slide.shapes.add_textbox(0, 0, Inches(3), Inches(2)).text = "文本检查"
    deck.save(tmp / "slides.pptx")
    assert "文本检查" in run(tmp / "slides.pptx")[0]
    assert run("--clear-cache")[1]["cleared"]
    assert run(path)[1]["cache_hits"] == 0
    store = Cache(True, tmp / "small", 65536)
    for i in range(50):
        store.put(str(i), os.urandom(2000).hex())
    assert store.get("0") is None and store.get("49")
    assert (tmp / "small/text-v1.sqlite").stat().st_size <= 65536
    store.db.execute("UPDATE items SET t=0")
    store.db.close()
    store = Cache(True, tmp / "small", 65536)
    assert store.get("49") is None
    store.db.close()
    print("PASS")
