"""Write synthetic JPEGs into the configured inbox (no camera needed)."""
import argparse
import uuid
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from booth import config

p = argparse.ArgumentParser()
p.add_argument("--count", type=int, default=2)
p.add_argument("--config", type=Path, default=Path(__file__).with_name("config.toml"))
args = p.parse_args()
if not 1 <= args.count <= 20:
    p.error("count must be 1–20")
inbox = config(args.config)["inbox"]
inbox.mkdir(parents=True, exist_ok=True)
for i in range(args.count):
    token = uuid.uuid4().hex[:8]
    im = Image.new("RGB", (1800, 1200), "#283c56")
    d = ImageDraw.Draw(im)
    d.text((90, 120), "P-BOOTH TEST PHOTO", font=ImageFont.load_default(size=100), fill="#78f2ca")
    d.text((90, 300), f"SHOT {i+1} / {token}", font=ImageFont.load_default(size=62), fill="white")
    tmp = inbox / f"demo-{token}.tmp"
    im.save(tmp, format="JPEG", quality=95)
    tmp.rename(tmp.with_suffix(".jpg"))
    print(tmp.with_suffix(".jpg"))
