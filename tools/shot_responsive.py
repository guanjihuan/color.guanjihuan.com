#!/usr/bin/env python3
"""各断点截图：把关键视口的整页首屏存到 .shots/resp/，供人工核对自适应表现。"""
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
URL = (ROOT / "index.html").as_uri()
OUT = ROOT / ".shots" / "resp"

SHOTS = [
    ("320x700", 320, 700, False),
    ("390x844", 390, 844, True),
    ("768x1024", 768, 1024, True),
    ("844x390", 844, 390, True),
    ("1024x768", 1024, 768, False),
    ("1280x800", 1280, 800, False),
    ("1600x1000", 1600, 1000, False),
]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        for name, w, h, touch in SHOTS:
            p = b.new_page(viewport={"width": w, "height": h}, has_touch=touch, is_mobile=touch)
            p.goto(URL)
            p.wait_for_timeout(700)
            p.screenshot(path=str(OUT / f"{name}.png"))
            print("saved", name)
            p.close()
        b.close()


if __name__ == "__main__":
    main()
