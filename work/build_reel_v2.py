import sys, os, subprocess
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance, ImageOps, ImageChops

UP, OUT, FONTFILE, MUSIC = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
MODE = sys.argv[5] if len(sys.argv) > 5 else "video"

W, H = 1080, 1920
PH = 1350                      # photo area height (4:5)
FPS = 30
XF = 0.22                      # crossfade seconds
RED = (236, 46, 46)
PANEL = (12, 12, 14)
FB, FBOLD, FM = 900, 700, 500


def font(weight, size):
    f = ImageFont.truetype(FONTFILE, size)
    f.set_variation_by_axes([weight])
    return f


import json
SCENES = json.load(open(os.path.join(UP, "scenes.json"), encoding="utf-8"))
END = SCENES["end"]
# tuple layout kept: (_, label, caption, seconds, _, _, motion)
S = [(None, x.get("label"), x.get("caption"), x["sec"], None, None, tuple(x["motion"])) for x in SCENES["scenes"]]


def grade(im):
    im = ImageOps.autocontrast(im, cutoff=(0.15, 0.15))
    im = ImageEnhance.Contrast(im).enhance(1.04)
    im = ImageEnhance.Color(im).enhance(1.06)
    return im


def prep(i):
    im = Image.open(os.path.join(UP, "s%02d.jpg" % i)).convert("RGB")
    im = grade(im)
    M = 1.12
    im = im.resize((int(W * M), int(PH * M)), Image.LANCZOS)
    return im


def make_overlays():
    # vignette + bottom gradient into panel (RGBA overlay for photo area)
    ov = Image.new("L", (W, PH), 0)
    d = ImageDraw.Draw(ov)
    for y in range(PH):
        a = 0
        if y < 260:                         # top shade for brand legibility
            a = int(120 * (1 - y / 260) ** 1.6)
        if y > PH - 300:                    # fade to panel
            a = max(a, int(255 * ((y - (PH - 300)) / 300) ** 1.5))
        d.line([(0, y), (W, y)], fill=a)
    return ov


OV = make_overlays()


def text_line(d, xy, s, fnt, fill, shadow=False):
    if shadow:
        d.text((xy[0], xy[1] + 3), s, font=fnt, fill=(0, 0, 0))
    d.text(xy, s, font=fnt, fill=fill)


def panel(label, caption, prog):
    """Static layer for a scene: brand, label, caption, progress."""
    L = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(L)
    # brand top-left
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(sh).text((84, 228), "삼성모터스정비공장", font=font(FBOLD, 40), fill=(0, 0, 0, 230))
    sh = sh.filter(ImageFilter.GaussianBlur(7))
    L.alpha_composite(sh)
    d = ImageDraw.Draw(L)
    d.rectangle((60, 232, 68, 276), fill=RED)
    text_line(d, (84, 226), "삼성모터스정비공장", font(FBOLD, 40), (255, 255, 255))
    if caption is None:
        # end card
        d.rectangle((60, 1180, 150, 1188), fill=RED)
        text_line(d, (60, 1215), "삼성모터스정비공장", font(FB, 92), (255, 255, 255))
        y = 1340
        for ln in END.get("lines") or [END.get("line", "")]:
            text_line(d, (62, y), ln, font(FM, 42), (215, 215, 215))
            y += 60
        text_line(d, (62, y + 14), END["phone"], font(FBOLD, 56), (255, 255, 255))
        return L
    y = 1215
    text_line(d, (60, y), label, font(FBOLD, 40), RED)
    y += 72
    for ln in caption.split("\n"):
        text_line(d, (58, y), ln, font(FB, 88), (255, 255, 255))
        y += 112
    # progress bar
    bx0, bx1, by = 60, W - 60, 1590
    d.rectangle((bx0, by, bx1, by + 5), fill=(60, 60, 64))
    d.rectangle((bx0, by, bx0 + int((bx1 - bx0) * prog), by + 5), fill=RED)
    return L


def ease(t):
    return t * t * (3 - 2 * t)


def frame(src, layer, motion, t):
    z0, z1, dx, dy = motion
    e = ease(max(0.0, min(1.0, t)))
    z = z0 + (z1 - z0) * e
    cw, ch = W / z * (src.width / (W * 1.12)) * 1.12, PH / z * (src.height / (PH * 1.12)) * 1.12
    # crop window size in working-copy pixels for zoom z (z=1 shows W x PH region scaled 1.12 -> full working copy would be z=1/1.12)
    cw, ch = src.width / (1.12 * z) * 1.0 * 1.0, src.height / (1.12 * z)
    cw, ch = min(src.width, cw * 1.0), min(src.height, ch * 1.0)
    mx, my = (src.width - cw) / 2, (src.height - ch) / 2
    ox = mx + mx * dx * (e * 2 - 1)
    oy = my + my * dy * (e * 2 - 1)
    ph = src.crop((int(ox), int(oy), int(ox + cw), int(oy + ch))).resize((W, PH), Image.BILINEAR)
    base = Image.new("RGB", (W, H), PANEL)
    ph = Image.composite(Image.new("RGB", (W, PH), PANEL), ph, OV)
    base.paste(ph, (0, 0))
    base.paste(layer, (0, 0), layer)
    return base


def main():
    n = len(S)
    srcs = [prep(i) for i in range(n)]
    layers = [panel(lab, cap, (i + 1) / (n - 1)) for i, (_, lab, cap, *_r) in enumerate(S)]
    durs = [s[3] for s in S]
    starts = [0.0]
    for dval in durs[:-1]:
        starts.append(starts[-1] + dval - XF)
    total = starts[-1] + durs[-1]

    def at(t):
        i = max(k for k in range(n) if starts[k] <= t)
        fr = frame(srcs[i], layers[i], S[i][6], (t - starts[i]) / durs[i])
        if i > 0 and t < starts[i] + XF:
            p = i - 1
            prev = frame(srcs[p], layers[p], S[p][6], (t - starts[p]) / durs[p])
            fr = Image.blend(prev, fr, ease((t - starts[i]) / XF))
        return fr

    if MODE == "sheet":
        sheet = Image.new("RGB", (270 * 5, 480 * 2))
        for i in range(n):
            sheet.paste(at(starts[i] + durs[i] * 0.6).resize((270, 480), Image.LANCZOS), ((i % 5) * 270, (i // 5) * 480))
        sheet.save(OUT, quality=92)
        return
    if MODE == "still":
        at(float(sys.argv[6])).save(OUT, quality=80)
        return
    p = subprocess.Popen([
        "ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
        "-r", str(FPS), "-i", "-", "-i", MUSIC,
        "-af", "afade=t=in:st=0:d=0.3,afade=t=out:st=%.2f:d=1.2,loudnorm=I=-15:TP=-1.5" % (total - 1.2), "-t", "%.2f" % total, "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", OUT], stdin=subprocess.PIPE)
    nf = int(total * FPS)
    for k in range(nf):
        fr = at(k / FPS)
        # fade in/out
        if k < 6:
            fr = Image.blend(Image.new("RGB", (W, H), (0, 0, 0)), fr, k / 6)
        p.stdin.write(fr.tobytes())
    p.stdin.close()
    p.wait()
    print("seconds", total)


main()
