import base64
import io
import math
from PIL import Image, ImageOps

DIRS = ["Front", "Side", "Back", "Three-quarter"]


def png(im):
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()


def uri(im):
    return "data:image/png;base64," + base64.b64encode(png(im)).decode()


def decode(value, max_bytes=6_000_000):
    if not isinstance(value, str) or "," not in value or len(value) > max_bytes * 1.4:
        raise ValueError("Invalid image size")
    raw = base64.b64decode(value.split(",", 1)[1], validate=True)
    if len(raw) > max_bytes:
        raise ValueError("Image exceeds size limit")
    try:
        im = Image.open(io.BytesIO(raw))
        if im.format not in ("PNG", "WEBP", "JPEG") or im.width * im.height > 4194304:
            raise ValueError("Use PNG, JPEG or WebP up to 4 megapixels")
        return im.convert("RGBA")
    except (OSError, Image.DecompressionBombError) as exc:
        raise ValueError("Unreadable image") from exc


def normalized(im, size):
    im = ImageOps.contain(im, size, Image.Resampling.NEAREST)
    alpha = im.getchannel("A").point(lambda n: 255 if n >= 128 else 0)
    im.putalpha(alpha)
    out = Image.new("RGBA", size)
    out.alpha_composite(im, ((size[0] - im.width) // 2, size[1] - im.height))
    if not out.getbbox():
        raise ValueError("Generated image is empty")
    return out


def palette(im, n=8):
    colors = im.getcolors(im.width * im.height)
    return ["#%02x%02x%02x" % c[:3] for _, c in sorted(colors, reverse=True) if c[3]][
        :n
    ]


def pack(frames, columns):
    w, h = frames[0].size
    out = Image.new("RGBA", (w * columns, h * math.ceil(len(frames) / columns)))
    for i, im in enumerate(frames):
        out.alpha_composite(im, (i % columns * w, i // columns * h))
    return out


def align_sequence(frames, grounded=False, colors=0):
    """Translate grounded poses onto a common baseline. All frames keep one scale."""
    boxes = [f.getbbox() for f in frames]
    if not all(boxes):
        raise ValueError("Blank frame in sequence")
    baseline = round(sorted(b[3] for b in boxes)[len(boxes) // 2])
    for i, (im, box) in enumerate(zip(frames, boxes)):
        if grounded:
            out = Image.new("RGBA", im.size)
            out.alpha_composite(im, (0, max(-box[1], baseline - box[3])))
            frames[i] = out
    if colors:
        sample = pack(frames, min(8, len(frames))).convert("RGB")
        pal = sample.quantize(colors, method=Image.Quantize.MEDIANCUT)
        for i, im in enumerate(frames):
            rgb = (
                im.convert("RGB")
                .quantize(palette=pal, dither=Image.Dither.NONE)
                .convert("RGBA")
            )
            rgb.putalpha(im.getchannel("A"))
            frames[i] = rgb
    return frames
