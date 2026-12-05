"""로고(흰 바탕)를 투명 바탕 PNG 로 바꾸고, 모노그램만 따로 오려 낸다.

쓰는 법:
    python3 tools/prep_logo.py <원본 로고> <출력 폴더> [--mono x0,y0,x1,y1]

★ 흰 바탕을 «잘라내지» 않고 «풀어낸다»(un-premultiply) — 금색 가장자리의 반투명 픽셀이
  분홍 바탕 위에서 흰 테두리로 남지 않게 한다.
★ 낸 것: logo.png(전체) · logo-mono.png(모노그램) — 템플릿은 이 두 이름만 부른다.
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image


def unwhite(img: Image.Image) -> Image.Image:
    rgb = np.asarray(img.convert("RGB"), dtype=np.float32)
    # 흰색에서 가장 먼 채널이 불투명도다(금색은 파랑이 가장 낮다)
    alpha = ((255.0 - rgb.min(axis=2) - 10.0) / 190.0).clip(0, 1)   # 10 아래는 바탕 잡티
    a = np.maximum(alpha, 1e-4)[..., None]
    color = ((rgb - 255.0 * (1 - a)) / a).clip(0, 255)
    out = np.dstack([color, alpha * 255]).astype(np.uint8)
    im = Image.fromarray(out, "RGBA")
    return im.crop(im.getbbox())


def has_alpha(img: Image.Image) -> bool:
    return img.mode in ("RGBA", "LA", "PA") and img.convert("RGBA").getchannel("A").getextrema()[0] < 250


def clean(img: Image.Image) -> Image.Image:
    """이미 투명한 로고는 투명도를 그대로 두고 여백만 자른다 — 흰 바탕일 때만 풀어낸다."""
    if has_alpha(img):
        im = img.convert("RGBA")
        return im.crop(im.getchannel("A").getbbox())
    return unwhite(img)


def main() -> None:
    src, dst = Path(sys.argv[1]), Path(sys.argv[2])
    dst.mkdir(parents=True, exist_ok=True)
    img = Image.open(src)
    clean(img).save(dst / "logo.png")
    # 모노그램: --mono 영역 > 같은 폴더의 *mono* 파일 > 전체 로고
    # ⚠️ 예전에는 특정 로고에 맞춘 고정 영역(560,150,960,460)을 늘 잘라, 다른 로고에서 새까만 네모가 나왔다(2026-10-29 실측)
    if "--mono" in sys.argv:
        box = tuple(int(v) for v in sys.argv[sys.argv.index("--mono") + 1].split(","))
        mono = clean(img.crop(box))
    else:
        sib = [p for p in sorted(src.parent.glob("*mono*")) if p != src and p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")]
        mono = clean(Image.open(sib[0])) if sib else clean(img)
    mono.save(dst / "logo-mono.png")
    print("logo.png · logo-mono.png →", dst)


if __name__ == "__main__":
    main()
