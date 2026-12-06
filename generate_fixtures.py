"""Generate original synthetic poster art; no externally sourced photos."""
from __future__ import annotations

import argparse
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter


def poster(width: int = 900, height: int = 1200) -> Image.Image:
    image = Image.new("RGB", (width, height), "#efe5ce")
    d = ImageDraw.Draw(image)
    b = max(2, width // 85)
    def xy(left, top, right, bottom):
        return (int(left * width), int(top * height), int(right * width), int(bottom * height))
    d.rectangle(xy(.07, .0525, .93, .9475), outline="#263938", width=b)
    d.ellipse(xy(.23, .16, .77, .565), fill="#b9553d")
    d.ellipse(xy(.33, .235, .67, .49), fill="#e9ae5e")
    d.rectangle(xy(.21, .61, .79, .8), fill="#263938")
    for i in range(5):
        for j in range(12):
            if (i + j) % 2 == 0:
                x, y = .25 + j * .042, .64 + i * .025
                d.rectangle(xy(x, y, x + .033, y + .021), fill="#f5d891")
    d.line(xy(.27, .86, .73, .86), fill="#263938", width=b)
    return image


def generate(folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    clear = poster(3543, 4724)
    clear.save(folder / 'sharp-poster.png')
    # A visibly degraded sample generated cheaply at quarter-scale, then enlarged.
    low_detail = poster().filter(ImageFilter.GaussianBlur(12))
    low_detail.resize(clear.size, Image.Resampling.BICUBIC).save(folder / 'blurred-poster.png')
    poster(720, 720).save(folder / 'small-square.png')
    Image.new("RGB", (900, 1200), "#ecede9").save(folder / 'flat-art.png')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=Path('fixtures'))
    generate(parser.parse_args().out)
