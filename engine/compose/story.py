"""Instagram Story (1080x1920, 15 s) that teases a long-form video and sends viewers to YouTube.

Built from a spec's `story` block (see schema.Story) after the video and thumbnail exist in the
spec's output folder. Stories published through the Graph API cannot carry link stickers, so the
call to action points at the profile link ("link in bio"). Scenes: hook over a photo or code
card -> three teasers from inside the video -> YouTube card + CTA. Everything important sits in
Instagram's safe area (y 250-1600).
"""
from __future__ import annotations

import json
import math
import subprocess
import tempfile
import wave
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from engine.audio import music_gen
from engine.compose import publish, syntax
from engine.compose.schema import ComposeSpec

ROOT = Path(__file__).resolve().parents[2]
W, H, FPS = 1080, 1920, 30
T_A, T_B, T_C, T_END = 0.0, 4.4, 9.2, 15.0   # scene starts / end
XF = 0.28                                    # crossfade between scenes
BEAT = (T_C - T_B) / 3

BG = (10, 10, 14)
WHITE = (242, 242, 245)
MUTED = (165, 165, 175)
RED = (255, 77, 77)
YT_RED = (255, 0, 51)
GREEN = (52, 211, 153)
PANEL = (20, 20, 27)

_CTX: dict = {}   # fonts, photos dir, code language and syntax colours of the story being built


@lru_cache(maxsize=None)
def font(name, size):
    return ImageFont.truetype(_CTX["fonts"][name], size)


# ------------------------------------------------------------------ easing
def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def ease(x):
    x = clamp(x)
    return x * x * (3 - 2 * x)


def ease_out(x):
    x = clamp(x)
    return 1 - (1 - x) ** 3


def back_out(x, s=1.7):
    x = clamp(x) - 1
    return 1 + x * x * ((s + 1) * x + s)


def appear(t, t0, dur=0.45):
    return ease_out((t - t0) / dur)


# ------------------------------------------------------------------ sprites
def text_sprite(text, f, fill=WHITE, tracking=0, shadow=0.6, pad=18):
    d = ImageDraw.Draw(Image.new("L", (1, 1)))
    l, t, r, b = d.textbbox((0, 0), text, font=f)
    w = r - l + tracking * max(0, len(text) - 1)
    img = Image.new("RGBA", (w + pad * 2, b - t + pad * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if tracking:
        x = pad - l
        for ch in text:
            d.text((x, pad - t), ch, font=f, fill=fill)
            x += d.textlength(ch, font=f) + tracking
    else:
        d.text((pad - l, pad - t), text, font=f, fill=fill)
    if shadow:
        a = img.getchannel("A").filter(ImageFilter.GaussianBlur(8)).point(lambda v: int(v * shadow))
        sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
        sh.putalpha(a)
        img = Image.alpha_composite(sh, img)
    return img


def fit_text(text, name, size, max_w, **kw):
    """Largest sprite of `text` no wider than max_w, starting from `size`."""
    while True:
        spr = text_sprite(text, font(name, size), **kw)
        if spr.width - 36 <= max_w or size <= 20:
            return spr
        size -= 4


def rrect(size, radius, fill, outline=None, width=0):
    img = Image.new("RGBA", size, (0, 0, 0, 0))
    ImageDraw.Draw(img).rounded_rectangle((0, 0, size[0] - 1, size[1] - 1), radius, fill=fill,
                                          outline=outline, width=width)
    return img


def round_corners(img, radius):
    img = img.convert("RGBA")
    m = Image.new("L", img.size, 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, img.width - 1, img.height - 1), radius, fill=255)
    img.putalpha(Image.composite(img.getchannel("A"), m, m))
    return img


def shadowed(spr, blur=28, alpha=0.65, off=(0, 18)):
    pad = blur * 2
    out = Image.new("RGBA", (spr.width + pad * 2, spr.height + pad * 2 + off[1]), (0, 0, 0, 0))
    a = Image.new("L", out.size, 0)
    a.paste(spr.getchannel("A"), (pad + off[0], pad + off[1]))
    a = a.filter(ImageFilter.GaussianBlur(blur)).point(lambda v: int(v * alpha))
    out.putalpha(a)
    out.alpha_composite(spr, (pad, pad))
    return out


def pill(text, f, bg, fg, padx=34, pady=18, icon=None):
    t = text_sprite(text, f, fg, shadow=0, pad=0)
    iw = 0
    if icon == "play":
        iw = int(t.height * 0.9) + 18
    w, h = t.width + padx * 2 + iw, t.height + pady * 2
    img = rrect((w, h), h // 2, bg)
    if icon == "play":
        s = int(t.height * 0.9)
        x0, y0 = padx, (h - s) // 2
        ImageDraw.Draw(img).polygon([(x0, y0), (x0, y0 + s), (x0 + s * 0.87, y0 + s / 2)], fill=fg)
    img.alpha_composite(t, (padx + iw, pady))
    return img


def put(frame, spr, x, y, a=1.0, anchor="mm", scale=1.0, angle=0.0):
    """Alpha-composite `spr` onto `frame`; anchor 'mm' centres it on (x, y), 'lt' uses the top-left."""
    if a <= 0.004 or spr is None:
        return
    if scale != 1.0:
        spr = spr.resize((max(1, int(spr.width * scale)), max(1, int(spr.height * scale))), Image.BICUBIC)
    if angle:
        spr = spr.rotate(angle, Image.BICUBIC, expand=True)
    if a < 1.0:
        spr = spr.copy()
        spr.putalpha(spr.getchannel("A").point(lambda v: int(v * a)))
    if anchor == "mm":
        x, y = x - spr.width // 2, y - spr.height // 2
    elif anchor == "lm":
        y = y - spr.height // 2
    frame.alpha_composite(spr, (int(x), int(y))) if 0 <= x and 0 <= y and x + spr.width <= W and y + spr.height <= H \
        else _paste_clipped(frame, spr, int(x), int(y))


def _paste_clipped(frame, spr, x, y):
    layer = Image.new("RGBA", frame.size, (0, 0, 0, 0))
    layer.paste(spr, (x, y), spr)
    frame.alpha_composite(layer)


def cover(img, w, h, focus=(0.5, 0.45)):
    s = max(w / img.width, h / img.height)
    img = img.resize((math.ceil(img.width * s), math.ceil(img.height * s)), Image.LANCZOS)
    x = int(clamp(focus[0] * img.width - w / 2, 0, img.width - w))
    y = int(clamp(focus[1] * img.height - h / 2, 0, img.height - h))
    return img.crop((x, y, x + w, y + h))


@lru_cache(maxsize=None)
def photo(key):
    return Image.open(_CTX["photos"] / f"{key}.jpg").convert("RGB")


def code_card(lines, filename, w, h):
    """Editor window (traffic lights, file name, highlighted code) like the quiz thumbnails."""
    img = rrect((w, h), 36, (22, 22, 28, 255), outline=(255, 255, 255, 40), width=3)
    d = ImageDraw.Draw(img)
    for k, col in enumerate(((255, 95, 87), (254, 188, 46), (40, 200, 64))):
        d.ellipse((40 + k * 44, 36, 66 + k * 44, 62), fill=col)
    if filename:
        d.text((w - 40, 49), filename, font=font("mono_bold", 28), fill=MUTED, anchor="rm")
    d.line((0, 96, w, 96), fill=(255, 255, 255, 28), width=2)
    longest = max(len(line) for line in lines)
    size = min(56, int((w - 100) / (0.6 * max(1, longest))), int((h - 150) / (1.45 * len(lines))))
    f = font("mono_bold", size)
    y = 96 + (h - 96 - size * 1.45 * len(lines)) / 2
    for line in lines:
        x = 50
        for tok, col in syntax.tokens(line, _CTX["language"], _CTX["syntax"]):
            d.text((x, y), tok, font=f, fill=syntax.rgb(col))
            x += d.textlength(tok, font=f)
        y += size * 1.45
    return img


def vgrad(w, h, a0, a1, color=(0, 0, 0)):
    a = np.linspace(a0, a1, h, dtype=np.float32)[:, None].repeat(w, 1)
    img = Image.new("RGBA", (w, h), (*color, 0))
    img.putalpha(Image.fromarray((a * 255).astype(np.uint8)))
    return img


@lru_cache(maxsize=None)
def binary_bg(glow):
    """Dark backdrop with a faint grid of binary digits and a warm glow, matching the thumbnail."""
    img = Image.new("RGBA", (W, H), (*BG, 255))
    d = ImageDraw.Draw(img)
    f = font("mono_bold", 22)
    rng = np.random.default_rng(11)
    for y in range(10, H, 38):
        for x in range(12, W, 30):
            d.text((x, y), "01"[rng.integers(2)], font=f, fill=(34, 34, 42))
    g = Image.new("L", (W, H), 0)
    ImageDraw.Draw(g).ellipse((W * 0.5 - 520, H * 0.42 - 520, W * 0.5 + 520, H * 0.42 + 520), fill=70)
    g = g.filter(ImageFilter.GaussianBlur(160))
    layer = Image.new("RGBA", (W, H), (*glow, 0))
    layer.putalpha(g)
    img.alpha_composite(layer)
    return img


def credit(key):
    cf = _CTX["photos"] / "credits.json"
    c = json.loads(cf.read_text(encoding="utf-8")).get(key) if (key and cf.exists()) else None
    if not c:
        return None
    lic = c["license"]
    author = "".join(ch for ch in c["author"] if ord(ch) < 0x2000).strip(" ()") or "Wikimedia Commons"
    c = {**c, "author": author}
    return f"Photo: {c['author']}, {lic}" if lic.lower() != "public domain" else f"Photo: {c['author']} (public domain)"


# ------------------------------------------------------------------ the story
class Story:
    def __init__(self, folder: Path, cfg: dict):
        self.c = cfg
        self.folder = folder
        self.video = next(p for p in sorted(self.folder.glob("*.mp4")) if not p.name.startswith("instagram_story"))
        dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                    str(self.video)], capture_output=True, text=True, check=True).stdout)
        self.duration = f"{int(dur // 60)}:{int(dur % 60):02d}"
        self._prep()

    def _prep(self):
        c = self.c
        self.accent = syntax.rgb(c["accent"])
        # scene A: hook over a full-bleed photo (oversized so it can slowly push in), or a code card
        if c.get("hook_code"):
            bg = binary_bg(self.accent).convert("RGB")
            self.hook_src = bg.resize((int(W * 1.18), int(H * 1.18)), Image.LANCZOS)
            card = code_card(c["hook_code"], c.get("hook_file", ""), 940, 520)
            self.hook_card = shadowed(card, 34, 0.75, (0, 24))
        else:
            self.hook_src = cover(photo(c["hook_photo"]), int(W * 1.18), int(H * 1.18), tuple(c["hook_focus"]))
            self.hook_card = None
        self.hook_shade = vgrad(W, H, 0.35, 0.0)
        bottom = vgrad(W, int(H * 0.62), 0.0, 0.94)
        self.hook_shade.alpha_composite(bottom, (0, H - bottom.height))
        self.badge = pill(c["badge"], font("xbold", 34), YT_RED, (255, 255, 255), icon="play")
        self.date = text_sprite(c["date"], font("mono_bold", 34), MUTED, tracking=4)
        self.hook = [fit_text(line, "black", 132, W - 140) for line in c["hook_lines"]]
        self.big = fit_text(c["big"], "black", 300, W - 100, fill=self.accent, shadow=0.8)
        stamp_t = text_sprite(c["stamp"], font("black", 64), RED, shadow=0, pad=0)
        st = rrect((stamp_t.width + 70, stamp_t.height + 52), 18, (*PANEL, 245), outline=RED, width=7)
        st.alpha_composite(stamp_t, (35, 26))
        self.stamp = shadowed(st, 20, 0.7, (0, 10))
        self.hook_credit = text_sprite(credit(c.get("hook_photo", "")) or "", font("med", 22), (200, 200, 205), shadow=0.8)

        # scene B: three teasers from inside the video
        self.beats_label = text_sprite(c["beats_label"], font("xbold", 34), MUTED, tracking=6, shadow=0)
        self.beats = []
        for i, b in enumerate(c["beats"]):
            if b.get("code"):
                card = code_card(b["code"], b.get("file", ""), 920, 640)
            else:
                card = round_corners(cover(photo(b["photo"]), 920, 640, tuple(b["focus"])), 36)
                ImageDraw.Draw(card).rounded_rectangle((0, 0, 919, 639), 36, outline=(255, 255, 255, 40), width=3)
            self.beats.append(dict(
                card=shadowed(card, 30, 0.7, (0, 22)),
                num=text_sprite(b.get("num") or f"0{i + 1}", font("black", 96), self.accent, shadow=0.5),
                lines=[fit_text(line, "black", 84, W - 150) for line in b["lines"]],
                credit=text_sprite(credit(b.get("photo", "")) or "", font("med", 22), (150, 150, 158), shadow=0),
            ))

        # scene C: YouTube card + call to action
        self.kicker = text_sprite(self.c["cta_kicker"], font("xbold", 40), self.accent, tracking=8, shadow=0.4)
        self.head = fit_text(self.c["cta_head"], "black", 112, W - 120)
        thumb = Image.open(self.folder / "youtube_thumbnail_16x9.png").convert("RGB").resize((960, 540), Image.LANCZOS)
        thumb = round_corners(thumb, 30)
        dur_t = text_sprite(self.duration, font("bold", 30), (255, 255, 255), shadow=0, pad=0)
        badge = rrect((dur_t.width + 24, dur_t.height + 16), 8, (0, 0, 0, 215))
        badge.alpha_composite(dur_t, (12, 8))
        thumb.alpha_composite(badge, (960 - badge.width - 18, 540 - badge.height - 18))
        self.thumb = thumb
        play = rrect((150, 104), 30, (*YT_RED, 255))
        ImageDraw.Draw(play).polygon([(58, 30), (58, 74), (100, 52)], fill=(255, 255, 255))
        self.play = shadowed(play, 16, 0.6, (0, 8))
        self.vtitle = fit_text(self.c["video_title"], "xbold", 60, W - 140)
        self.vsub = fit_text(self.c["video_sub"], "med", 40, W - 160, fill=MUTED, shadow=0)
        self.cta = shadowed(pill(self.c["cta_pill"], font("black", 46), GREEN, (8, 30, 22), padx=48, pady=26,
                                 icon="play"), 22, 0.55, (0, 12))
        self.tap = text_sprite("tap our name for the link", font("bold", 40), WHITE, shadow=0.7)
        arrow = Image.new("RGBA", (90, 90), (0, 0, 0, 0))
        d = ImageDraw.Draw(arrow)
        d.line((78, 78, 18, 18), fill=WHITE, width=9)
        d.polygon([(6, 6), (52, 12), (12, 52)], fill=WHITE)
        self.arrow = arrow

    # ---------------------------------------------------------- scene A: hook
    def scene_a(self, t):
        z = 1.0 + 0.10 * ease(t / 6.0)                     # slow push-in
        cw, ch = int(W * 1.18 / z), int(H * 1.18 / z)
        x0 = (self.hook_src.width - cw) // 2
        y0 = int((self.hook_src.height - ch) * 0.35)
        frame = self.hook_src.crop((x0, y0, x0 + cw, y0 + ch)).resize((W, H), Image.BILINEAR).convert("RGBA")
        if self.hook_card is None:
            frame.alpha_composite(self.hook_shade)
        else:
            p = ease_out((t - 0.15) / 0.55)
            put(frame, self.hook_card, W // 2, 650 + int(70 * (1 - p)) + 6 * math.sin(t * 2.0), p,
                scale=0.94 + 0.06 * p)

        put(frame, self.badge, W // 2, 300, appear(t, 0.1, 0.35), scale=0.85 + 0.15 * back_out((t - 0.1) / 0.4))
        put(frame, self.date, W // 2, 1000, appear(t, 0.25))
        for i, spr in enumerate(self.hook):
            p = appear(t, 0.4 + 0.18 * i, 0.4)
            put(frame, spr, W // 2, 1100 + i * 128 + 40 * (1 - p), p)
        p = clamp((t - 1.75) / 0.32)                         # 11 DAYS slams in on the impact
        if p > 0:
            put(frame, self.big, W // 2, 1440, min(1.0, p * 2), scale=1.0 + 0.45 * (1 - ease_out(p)))
        p = clamp((t - 2.55) / 0.28)
        if p > 0:
            wob = math.sin((t - 2.55) * 9) * math.exp(-(t - 2.55) * 4) * 2
            put(frame, self.stamp, W // 2, 1610 - 30, min(1.0, p * 2), scale=1.0 + 0.6 * (1 - ease_out(p)),
                angle=-4 + wob)
        put(frame, self.hook_credit, W - self.hook_credit.width // 2 - 10, 1690, 0.7)
        return frame

    # ---------------------------------------------------------- scene B: teasers
    def scene_b(self, t):
        frame = binary_bg(self.accent).copy()
        lt = t - T_B
        put(frame, self.beats_label, W // 2, 300, appear(lt, 0.0))
        i = int(clamp(lt // BEAT, 0, 2))
        bt = lt - i * BEAT
        b = self.beats[i]
        # card slides in from the right, out to the left
        pin = ease_out(bt / 0.38)
        pout = ease(clamp((bt - (BEAT - 0.22)) / 0.22)) if i < 2 else 0.0
        x = W // 2 + int(220 * (1 - pin)) - int(260 * pout)
        a = pin * (1 - pout)
        put(frame, b["card"], x, 740, a, scale=1.0 + 0.04 * ease(bt / BEAT))
        put(frame, b["credit"], x, 1080, a * 0.9)
        put(frame, b["num"], W // 2, 1190, appear(bt, 0.08, 0.3) * (1 - pout))
        for k, spr in enumerate(b["lines"]):
            p = appear(bt, 0.16 + 0.1 * k, 0.35)
            put(frame, spr, W // 2 + int(60 * (1 - p)), 1310 + k * 100, p * (1 - pout))
        # progress dots
        for k in range(3):
            on = k <= i
            r = 11 if k == i else 8
            col = (*self.accent, 255) if on else (90, 90, 100, 255)
            ImageDraw.Draw(frame).ellipse((W // 2 - 50 + 50 * k - r, 1540 - r, W // 2 - 50 + 50 * k + r, 1540 + r),
                                          fill=col)
        return frame

    # ---------------------------------------------------------- scene C: CTA
    def scene_c(self, t):
        frame = binary_bg(self.accent).copy()
        lt = t - T_C
        put(frame, self.kicker, W // 2, 420, appear(lt, 0.05))
        p = appear(lt, 0.15, 0.4)
        put(frame, self.head, W // 2, 530 + 30 * (1 - p), p)

        # floating YouTube card
        p = ease_out((lt - 0.3) / 0.55)
        bob = 6 * math.sin(lt * 2.2)
        cy = 900 + int(90 * (1 - p)) + bob
        card = self.thumb.copy()
        prog = ease(clamp((lt - 0.8) / 4.6)) * 0.42      # red watch-progress bar creeping along
        d = ImageDraw.Draw(card)
        d.rectangle((0, 532, 960, 540), fill=(255, 255, 255, 90))
        d.rectangle((0, 532, int(960 * prog), 540), fill=(*YT_RED, 255))
        if prog > 0:
            d.ellipse((int(960 * prog) - 11, 525, int(960 * prog) + 11, 547), fill=(*YT_RED, 255))
        card = round_corners(card, 30)
        put(frame, shadowed(card, 34, 0.75, (0, 24)), W // 2, cy, p, scale=0.92 + 0.08 * p)
        pulse = 1.0 + 0.07 * max(0.0, math.sin((lt - 0.9) * 4.2)) if lt > 0.9 else 1.0
        put(frame, self.play, W // 2, cy - 10, appear(lt, 0.6, 0.3), scale=pulse * (0.6 + 0.4 * back_out((lt - 0.6) / 0.35)))

        p = appear(lt, 0.75)
        put(frame, self.vtitle, W // 2, 1250 + 30 * (1 - p), p)
        put(frame, self.vsub, W // 2, 1322 + 30 * (1 - p), appear(lt, 0.9))

        # green call to action with a gentle heartbeat
        p = clamp((lt - 1.15) / 0.4)
        beat = 1.0 + 0.04 * max(0.0, math.sin((lt - 1.6) * 5.0)) if lt > 1.6 else 1.0
        put(frame, self.cta, W // 2, 1490, min(1, p * 2), scale=beat * (0.7 + 0.3 * back_out(p)))

        # hint pointing at the profile name in the Story header (top-left)
        p = appear(lt, 1.7, 0.4)
        hop = 10 * abs(math.sin(lt * 3.4))
        put(frame, self.arrow, 70 - hop * 0.7, 250 - hop * 0.7, p, anchor="lt")
        put(frame, self.tap, 165, 280, p, anchor="lm")
        return frame

    # ---------------------------------------------------------- timeline
    def frame(self, t, mode="RGB"):
        if t < T_B:
            f = self.scene_a(t)
        elif t < T_C:
            f = self.scene_b(t)
            if t < T_B + XF:
                f = Image.blend(self.scene_a(t), f, ease((t - T_B) / XF))
        else:
            f = self.scene_c(t)
            if t < T_C + XF:
                f = Image.blend(self.scene_b(t), f, ease((t - T_C) / XF))
        return f if mode == "RGBA" else f.convert(mode)

    # ---------------------------------------------------------- audio
    def audio(self, path):
        sr = music_gen.SR
        bed = music_gen.generate(self.c["music"], T_END, drop_at=T_C, seed=self.c["seed"],
                                 intro=0.0)
        hit = music_gen.impact() if hasattr(music_gen, "impact") else music_gen.kick(1.4, 0.8)
        mix = bed * 1.6
        for at, g in ((1.75, 0.55), (2.55, 0.35)):
            i = int(at * sr)
            j = min(len(mix), i + len(hit))
            mix[i:j] += hit[: j - i] * g
        mix = np.tanh(mix * 1.1) / 1.1
        mix *= 0.6 / max(1e-6, float(np.max(np.abs(mix))))
        fo = int(0.6 * sr)
        mix[-fo:] *= np.linspace(1, 0, fo)
        pcm = (np.clip(mix, -1, 1) * 32767).astype(np.int16)
        with wave.open(str(path), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(sr)
            w.writeframes(pcm.tobytes())

    def render(self, out, scale=1.0):
        out.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="vf-story-") as tmp:
            wav = Path(tmp) / "music.wav"
            self.audio(wav)
            ow, oh = int(W * scale) // 2 * 2, int(H * scale) // 2 * 2
            nvenc = publish.use_nvenc(preview=scale != 1.0)
            mode, pixel_format = ("RGBA", "rgba") if nvenc else ("RGB", "rgb24")
            encoder = publish.nvenc_args(FPS, packed_rgb=True) if nvenc else [
                "-c:v", "libx264", "-profile:v", "high", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p"]
            resize = ["-vf", f"scale={ow}:{oh}:flags=lanczos"] if (ow, oh) != (W, H) else []
            cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", pixel_format, "-s", f"{W}x{H}",
                   "-r", str(FPS), "-i", "-", "-i", str(wav), *resize, *encoder,
                   "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest",
                   "-movflags", "+faststart", str(out)]
            proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
            n = int(T_END * FPS)
            for k in range(n):
                proc.stdin.write(self.frame(k / FPS, mode).tobytes())
                if k % 60 == 0:
                    print(f"  frame {k}/{n}", flush=True)
            proc.stdin.close()
            if proc.wait():
                raise SystemExit("ffmpeg failed")
        print(f"wrote {out}")


def build_story(spec: ComposeSpec, root: Path = ROOT, stills: bool = False, preview: bool = False) -> Path:
    """Render the spec's story into its output folder; returns the written file."""
    st = spec.story
    if st is None:
        raise ValueError("spec has no story block")
    _CTX.clear()
    _CTX.update(fonts=spec.brand.font_files(), photos=root / st.photos_dir, language=st.language,
                syntax=spec.brand.syntax_palette())
    font.cache_clear()
    photo.cache_clear()
    binary_bg.cache_clear()
    story = Story(root / spec.output.folder, st.model_dump())
    if stills:
        times = [0.6, 1.95, 3.6, 4.55, 5.6, 7.4, 9.0, 9.5, 10.4, 12.5]
        thumbs = [story.frame(t).resize((360, 640), Image.LANCZOS) for t in times]
        sheet = Image.new("RGB", (360 * 5 + 40, 640 * 2 + 30), (60, 60, 60))
        for k, im in enumerate(thumbs):
            sheet.paste(im, (10 + (k % 5) * 362, 10 + (k // 5) * 650))
        out = story.folder / "instagram_story_stills.jpg"
        sheet.save(out, quality=90)
        return out
    out = story.folder / ("instagram_story_preview.mp4" if preview else "instagram_story.mp4")
    story.render(out, scale=0.5 if preview else 1.0)
    return out
