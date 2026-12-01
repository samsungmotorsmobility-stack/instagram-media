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


# file, label, caption, seconds, blur boxes, crop box (4:5), motion (zoom0, zoom1, dx, dy)
S = [
    ("a3fa54e3-image.jpg", "01  입고", "페라리 F8\n앞범퍼·휀더 사고", 2.2, [(700, 200, 800, 262)], (215, 0, 695, 600), (0.94, 1.04, 0.0, 0.2)),
    ("1eef1ab0-image.jpg", "02  진단", "범퍼 탈거 후\n손상 범위 확인", 1.7, [(625, 60, 800, 175)], (215, 0, 695, 600), (1.08, 1.00, 0.3, 0.0)),
    ("925b2e3b-image.jpg", "03  컬러 확인", "순정 컬러코드\nRosso Corsa 322", 1.7, [], (165, 0, 645, 600), (1.00, 1.08, 0.0, 0.0)),
    ("10a26962-image.jpg", "04  조색", "공장 안\n조색실에서", 1.5, [], (230, 0, 710, 600), (1.06, 1.00, -0.3, 0.0)),
    ("bd197bbe-image.jpg", "04  조색", "컬러코드 기준으로\n직접 조색", 1.7, [], (0, 40, 600, 790), (1.00, 1.08, 0.0, 0.4)),
    ("b73be5ea-image.jpg", "05  마스킹", "도장 부위만 남기고\n전체 마스킹", 1.6, [], (150, 0, 630, 600), (1.07, 1.00, 0.0, 0.0)),
    ("7147cb96-image.jpg", "06  밑작업", "범퍼는 떼어서\n따로 작업", 1.6, [], (215, 0, 695, 600), (1.00, 1.07, 0.2, 0.0)),
    ("22b098c3-image.jpg", "07  도장", "휀더 도장", 1.7, [], (270, 0, 750, 600), (1.00, 1.09, 0.3, 0.0)),
    ("37e06298-image.jpg", "07  도장", "범퍼 단독 도장", 1.7, [], (140, 0, 620, 600), (1.09, 1.00, 0.0, 0.0)),
    ("624b2eaf-image.jpg", None, None, 2.4, [(1170, 560, 1320, 660)], (500, 0, 1340, 1050), (1.00, 1.05, 0.0, 0.0)),
]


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
        text_line(d, (62, 1345), "세종 조치원 · 사고수리 · 판금 · 도장", font(FM, 44), (215, 215, 215))
        text_line(d, (62, 1425), "044-864-1234", font(FBOLD, 56), (255, 255, 255))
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
