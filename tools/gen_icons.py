#!/usr/bin/env python3
"""자재SOS 앱 아이콘 생성 — amber 바탕에 slate 글자(자재 / SOS).

- icon-192.png · icon-512.png            : 둥근 모서리(any)
- icon-maskable-192/512.png              : 꽉 찬 사각 바탕 + 안전영역(가운데 62%)
- apple-touch-icon.png(180) · favicon-32/16.png · favicon.ico
"""
from PIL import Image, ImageDraw, ImageFont

AMBER = (245, 158, 11, 255)      # #f59e0b
SLATE = (15, 23, 42, 255)        # #0f172a
KR = '/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf'
LAT = '/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf'


def rounded_bg(size, radius_ratio=0.22, bg=AMBER, full=False):
    img = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if full:
        d.rectangle([0, 0, size - 1, size - 1], fill=bg)
    else:
        r = int(size * radius_ratio)
        d.rounded_rectangle([0, 0, size - 1, size - 1], radius=r, fill=bg)
    return img, d


def draw_text_center(d, text, font, cy, size, fill, stroke=0, tracking=0):
    """가운데 정렬 텍스트. tracking(px)은 글자 사이 여백."""
    widths = []
    for ch in text:
        b = d.textbbox((0, 0), ch, font=font, stroke_width=stroke)
        widths.append(b[2] - b[0])
    total = sum(widths) + tracking * (len(text) - 1)
    x = (size - total) / 2
    for ch, w in zip(text, widths):
        b = d.textbbox((0, 0), ch, font=font, stroke_width=stroke)
        d.text((x - b[0], cy - (b[3] + b[1]) / 2), ch, font=font, fill=fill,
               stroke_width=stroke, stroke_fill=fill)
        x += w + tracking


def make(size, full=False, scale=1.0):
    img, d = rounded_bg(size, full=full)
    S = size * scale
    top = size * 0.5 - S * 0.30
    # 자재 — 크고 굵게
    kr_font = ImageFont.truetype(KR, int(S * 0.46))
    draw_text_center(d, '자재', kr_font, top + S * 0.22, size, SLATE,
                     stroke=max(1, int(S * 0.012)), tracking=int(S * 0.01))
    # 밑줄 대신 여백, 그 아래 SOS
    lat_font = ImageFont.truetype(LAT, int(S * 0.20))
    draw_text_center(d, 'SOS', lat_font, top + S * 0.55, size, SLATE,
                     tracking=int(S * 0.03))
    return img


def main():
    out = '../'
    # any — 둥근 모서리
    make(512).resize((512, 512), Image.LANCZOS).save(out + 'icon-512.png')
    make(192).resize((192, 192), Image.LANCZOS).save(out + 'icon-192.png')
    # maskable — 꽉 찬 사각 + 안전영역 안쪽에 내용
    make(512, full=True, scale=0.78).save(out + 'icon-maskable-512.png')
    make(192, full=True, scale=0.78).save(out + 'icon-maskable-192.png')
    # iOS 홈화면(애플이 알아서 둥글게 깎는다 → 꽉 찬 사각)
    make(180, full=True).save(out + 'apple-touch-icon.png')
    make(32).save(out + 'favicon-32.png')
    make(16).save(out + 'favicon-16.png')
    make(256).save(out + 'favicon.ico', sizes=[(16, 16), (32, 32), (48, 48), (256, 256)])
    print('icons done')


if __name__ == '__main__':
    main()
