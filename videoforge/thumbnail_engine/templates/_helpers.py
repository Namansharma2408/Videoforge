"""Shared drawing helpers for templates."""
from __future__ import annotations
from PIL import Image, ImageDraw
from ..core import color as C
from ..core import typography as T


def draw_headline_block(draw, canvas, lines, x, y, w, h, size=90, fill="#FFFFFF", accent="#FF244F", align="left"):
    font = T.load_font("Anton", size)
    cy = y
    for ln in lines:
        tw, th = T.measure_text(draw, ln, font)
        if align == "center":
            dx = x + (w - tw)//2
        else:
            dx = x
        draw.text((dx, cy), ln, font=font, fill=C.to_rgb(fill))
        cy += th + 8


def draw_badge(draw, x, y, text, accent="#FF244F"):
    font = T.load_font("Montserrat", 22)
    tw, th = T.measure_text(draw, text, font)
    pad = 12
    draw.rounded_rectangle([x, y, x+tw+pad*2, y+th+pad], radius=8, fill=C.to_rgb(accent))
    draw.text((x+pad, y+pad//2), text, font=font, fill=(255,255,255))


def draw_code_editor(canvas, x, y, w, h, code, accent="#FF244F", highlight=()):
    from PIL import Image, ImageDraw, ImageFilter
    # shadow
    shadow = Image.new("RGBA", canvas.rgba.size, (0,0,0,0))
    sd = ImageDraw.Draw(shadow)
    sd.rounded_rectangle((x+8, y+12, x+w+8, y+h+12), radius=20, fill=(0,0,0,170))
    shadow = shadow.filter(ImageFilter.GaussianBlur(15))
    canvas.rgba.alpha_composite(shadow)
    d = ImageDraw.Draw(canvas.rgba)
    d.rounded_rectangle((x,y,x+w,y+h), radius=20, fill=(19,23,34), outline=(58,66,83), width=2)
    d.rounded_rectangle((x,y,x+w,y+55), radius=20, fill=(37,44,58))
    d.rectangle((x,y+30,x+w,y+55), fill=(37,44,58))
    for i,c in enumerate(["#FF5F57","#FEBC2E","#28C840"]):
        d.ellipse((x+20+i*28, y+18, x+37+i*28, y+35), fill=c)
    font = T.load_font("DejaVuSansMono", 16)
    d.text((x+w-115, y+15), "PYTHON", font=font, fill=(160,167,181))
    visible = code[:max(1,(h-85)//39)]
    for i,line in enumerate(visible):
        yy = y+75+i*39
        if i in highlight:
            d.rounded_rectangle((x+12,yy-4,x+w-12,yy+31),radius=5,fill=(74,23,40))
        fnum = T.load_font("DejaVuSansMono",16)
        d.text((x+20,yy), str(i+1).zfill(2), font=fnum, fill=(104,117,138))
        color=(255,255,255)
        if "print" in line: color=(255,36,79)
        elif "def " in line or "import " in line: color=(56,217,255)
        elif "=" in line: color=(255,200,87)
        fcode = T.load_font("DejaVuSansMono",19)
        d.text((x+68,yy), line, font=fcode, fill=color)


def draw_matrix(canvas, x, y, matrix, cell=60, accent="#FF244F"):
    from PIL import ImageDraw
    rows = len(matrix); cols = len(matrix[0]) if rows else 0
    layer = Image.new("RGBA", (cols*cell+20, rows*cell+20), (0,0,0,0))
    d = ImageDraw.Draw(layer)
    font = T.load_font("JetBrains Mono", 24) if False else T.load_font("DejaVuSansMono", 24)
    for r in range(rows):
        for c in range(cols):
            xx = 10 + c*cell; yy = 10 + r*cell
            d.rounded_rectangle([xx, yy, xx+cell-6, yy+cell-6], radius=8, fill=(23,27,39,220), outline=C.to_rgb(accent))
            d.text((xx+cell//3, yy+cell//4), str(matrix[r][c]), font=font, fill=(255,255,255))
    canvas.rgba.alpha_composite(layer, (x, y))
