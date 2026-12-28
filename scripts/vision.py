"""Local in-memory preprocessing for printed text."""

import math
from functools import lru_cache

import cv2
import numpy as np
from PIL import Image, ImageOps

cv2.setNumThreads(2)


@lru_cache(maxsize=1)
def engine():
    from pathlib import Path

    import rapidocr

    models = Path(rapidocr.__file__).parent / "models"
    opts = {
        "Global.log_level": "error",
        "EngineConfig.onnxruntime.intra_op_num_threads": 2,
        "EngineConfig.onnxruntime.inter_op_num_threads": 1,
        "Det.limit_type": "max",
        "Det.limit_side_len": 1536,
        "Rec.rec_batch_num": 4,
    }
    for part, pattern in [
        ("Det", "*det_small.onnx"),
        ("Rec", "*rec_small.onnx"),
        ("Cls", "*cls_mobile.onnx"),
    ]:
        opts[part + ".model_path"] = str(next(models.glob(pattern), ""))
        if not opts[part + ".model_path"]:
            raise RuntimeError(
                f"Missing local RapidOCR model {pattern}. Reinstall rapidocr==3.10.1."
            )
    return rapidocr.RapidOCR(params=opts)


def prepare(im, deskew=False):
    # Only trim near-white borders, keeping padding around fine strokes.
    gray = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
    if deskew:
        # Document quadrilateral must occupy most of the frame.
        scale = min(1, 900 / max(gray.shape))
        small = cv2.resize(gray, None, fx=scale, fy=scale)
        contours = cv2.findContours(
            cv2.Canny(cv2.GaussianBlur(small, (5, 5), 0), 40, 130),
            cv2.RETR_EXTERNAL,
            cv2.CHAIN_APPROX_SIMPLE,
        )[0]
        for c in sorted(contours, key=cv2.contourArea, reverse=True)[:4]:
            q = cv2.approxPolyDP(c, 0.025 * cv2.arcLength(c, True), True)
            if (
                len(q) != 4
                or not cv2.isContourConvex(q)
                or cv2.contourArea(q) < 0.48 * small.size
            ):
                continue
            pts = q.reshape(4, 2).astype("float32") / scale
            s, d = pts.sum(1), pts[:, 0] - pts[:, 1]
            a, b, c, e = pts[[s.argmin(), d.argmax(), s.argmax(), d.argmin()]]
            norm = np.linalg.norm
            w, h = (
                int(max(norm(a - b), norm(c - e))),
                int(max(norm(b - c), norm(e - a))),
            )
            if (
                min(w, h) > 100
                and w * h < 1.5 * gray.size
                and len(set(map(tuple, [a, b, c, e]))) == 4
            ):
                mat = cv2.getPerspectiveTransform(
                    np.array([a, b, c, e]),
                    np.float32([[0, 0], [w - 1, 0], [w - 1, h - 1], [0, h - 1]]),
                )
                im = cv2.warpPerspective(im, mat, (w, h))
                gray = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
                break
    x, y, w, h = cv2.boundingRect(cv2.compare(gray, 246, cv2.CMP_LT))
    if w and h:
        im = im[max(0, y - 28) : y + h + 28, max(0, x - 28) : x + w + 28]
    return im


def read_tile(tile, start, stop):
    h, w = tile.shape[:2]
    scale = min(1.0, 1536 / max(h, w))
    if scale < 1:
        tile = cv2.resize(
            tile,
            (max(1, round(w * scale)), max(1, round(h * scale))),
            interpolation=cv2.INTER_AREA,
        )
    y_scale = tile.shape[0] / h
    pad = 0
    if min(tile.shape[:2]) < 48:
        pad = 24
        tile = cv2.copyMakeBorder(
            tile, 24, 24, 24, 24, cv2.BORDER_CONSTANT, value=(255, 255, 255)
        )
    result = engine()(tile)
    lines, scores = [], []
    if result.txts:
        for text, conf, box in zip(result.txts, result.scores, result.boxes):
            y = (float(np.mean(np.asarray(box)[:, 1])) - pad) / y_scale
            if start <= y < stop:
                lines.append(text)
                scores.append(float(conf))
    return lines, scores


def tiles(im, fine):
    h, w = im.shape[:2]
    # Keep whole lines together. Each line belongs to the strip containing its centre.
    step = 1280 if fine else min(2050, max(960, int(w * 1.5)))
    count = math.ceil(h / step) if fine or h > 1.75 * w else 1
    lines, scores = [], []
    for i in range(count):
        first, last = i * h // count, (i + 1) * h // count
        lo = max(0, first - 82)
        new, conf = read_tile(im[lo : last + 82], first - lo, last - lo)
        lines.extend(new)
        scores.extend(conf)
    return "\n".join(lines), min(scores, default=0.0)


def repeated_pass(im):
    # A second look without losing grey strokes to JPEG encoding.
    gray = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
    gray = cv2.createCLAHE(clipLimit=2).apply(gray)
    if max(gray.shape) < 760:
        gray = cv2.resize(gray, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
    return tiles(cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR), True)


def recognize(image, mode, angle, crop=None):
    ImageOps.exif_transpose(image, in_place=True)
    if angle:
        image = image.rotate(-angle, expand=True)
    if crop:
        box = tuple(round(v * dim / 100) for v, dim in zip(crop, image.size * 2))
        if box[2] <= box[0] or box[3] <= box[1]:
            raise ValueError("selected region is too small")
        image = image.crop(box)
    if image.mode in ("RGBA", "LA") or "transparency" in image.info:
        rgba = image.convert("RGBA")
        image = Image.new("RGB", image.size, "white")
        image.paste(rgba, mask=rgba.getchannel("A"))
    if image.width * image.height > 24_000_000:
        # Bound working buffers, leaving headroom for the recognizer.
        factor = (24_000_000 / (image.width * image.height)) ** 0.5
        image.thumbnail(
            (max(1, int(image.width * factor)), max(1, int(image.height * factor))),
            Image.Resampling.LANCZOS,
        )
    raw = cv2.cvtColor(
        np.asarray(image.convert("RGB") if image.mode != "RGB" else image),
        cv2.COLOR_RGB2BGR,
    )
    if raw.min() == raw.max():
        return "", 0.0, False
    im = prepare(raw, mode == "photo")
    text, score = tiles(im, mode == "fine")
    retry = not text or score < 0.85
    if retry:
        if not angle and score < 0.65 and im.shape[0] > im.shape[1]:
            # Sideways phone photos without EXIF metadata.
            alt, quality = tiles(cv2.rotate(im, cv2.ROTATE_90_CLOCKWISE), False)
            if quality > score and len(alt) >= len(text) * 0.7:
                text, score = alt, quality
            if score >= 0.85:
                return text, round(score, 3), True
        if mode == "photo":
            im = raw
        alt, quality = repeated_pass(im)
        if quality * min(len(alt), max(len(text), 1)) > score * len(text):
            text, score = alt, quality
    return text, round(score, 3), retry
