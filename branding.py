"""Render local event artwork from Lightroom's exported sRGB JPEGs."""
from pathlib import Path
from PIL import Image, ImageOps, ImageDraw, ImageFont

BG = "#101822"
FG = "#f5f8fc"
ACCENT = "#78f2ca"


def font(size):
    return ImageFont.load_default(size=size)


def fit_text(draw, text, xy, max_width, size, fill=FG):
    size = max(12, size)
    f = font(size)
    while size > 12 and draw.textlength(text, font=f) > max_width:
        size -= 2
        f = font(size)
    while text and draw.textlength(text, font=f) > max_width:
        text = text[:-1]
    draw.text(xy, text, font=f, fill=fill)


def place(canvas, image, box):
    x, y, w, h = box
    im = ImageOps.contain(image, (w, h), Image.Resampling.LANCZOS)
    if im.mode == "RGBA":
        canvas.paste(im, (x + (w-im.width)//2, y + (h-im.height)//2), im)
    else:
        canvas.paste(im, (x + (w-im.width)//2, y + (h-im.height)//2))


def logos(canvas, assets, box):
    x, y, w, h = box
    files = sorted(p for p in (assets / "sponsors").glob("*")
                   if p.suffix.lower() in {".jpg", ".jpeg", ".png"} and p.is_file())[:6]
    if not files:
        return
    for i, path in enumerate(files):
        with Image.open(path) as im:
            place(canvas, im.convert("RGBA"), (x+i*w//len(files), y, w//len(files)-12, h))


def render(source: Path, destination: Path, name: str, team: str, label: str,
           event: str, tagline: str, assets: Path, make_card=True):
    """Preserve the supplied JPEG byte-for-byte; only derivatives are recompressed."""
    import shutil
    destination.mkdir(parents=True, exist_ok=True)
    with Image.open(source) as im:
        if im.format != "JPEG":
            raise ValueError("Only exported JPEGs are accepted")
        photo = ImageOps.exif_transpose(im).convert("RGB")
        photo.load()
    # Preserve Lightroom's full-resolution export without recompression.
    shutil.copyfile(source, destination / "clean.jpg")
    canvas = Image.new("RGB", (1080, 1350), BG)
    draw = ImageDraw.Draw(canvas)
    fit_text(draw, event.upper(), (50, 42), 760, 48, ACCENT)
    fit_text(draw, tagline, (50, 108), 760, 24)
    logo = assets / "event-logo.png"
    if logo.is_file():
        with Image.open(logo) as im:
            place(canvas, im.convert("RGBA"), (870, 25, 160, 120))
    draw.rectangle((45, 165, 1035, 1050), fill="#253243")
    place(canvas, photo, (45, 165, 990, 885))
    fit_text(draw, name, (50, 1070), 980, 46)
    fit_text(draw, f"{team}  /  {label.upper()}", (50, 1140), 980, 26, ACCENT)
    logos(canvas, assets, (50, 1220, 980, 90))
    canvas.save(destination / "social.jpg", quality=92, subsampling=0)
    # Landscape photographs stay intact, with typography and sponsor strip
    # occupying the unused vertical space instead of cropping the team.
    story = Image.new("RGB", (1080, 1920), BG)
    draw = ImageDraw.Draw(story)
    draw.rectangle((0, 0, 1080, 18), fill=ACCENT)
    fit_text(draw, event.upper(), (60, 280), 960, 64, ACCENT)
    fit_text(draw, tagline, (60, 365), 960, 30)
    draw.rectangle((40, 540, 1040, 1280), fill="#253243")
    place(story, photo, (40, 540, 1000, 740))
    fit_text(draw, name, (60, 1330), 960, 64)
    fit_text(draw, f"{team} / {label.upper()}", (60, 1435), 960, 30, ACCENT)
    logos(story, assets, (60, 1530, 960, 110))
    story.save(destination / "story.jpg", quality=92, subsampling=0)
    if make_card:
        card = Image.new("RGB", (1600, 1000), BG)
        draw = ImageDraw.Draw(card)
        draw.rectangle((0, 0, 1600, 15), fill=ACCENT)
        fit_text(draw, event.upper() + " / HACKER TEAM ID", (60, 50), 1480, 46, ACCENT)
        draw.rectangle((60, 150, 1540, 750), fill="#253243")
        place(card, photo, (60, 150, 1480, 600))
        fit_text(draw, name, (60, 775), 1480, 60)
        fit_text(draw, team + "  /  " + label.upper(), (60, 865), 1480, 28, ACCENT)
        card.save(destination / "hacker-id.jpg", quality=92, subsampling=0)
