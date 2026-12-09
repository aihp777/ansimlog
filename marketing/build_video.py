"""안심로그 15초 9:16 시연 영상 빌더 (실제 화면 캡처 기반).

입력: marketing/captures/*.png  (shots_demo.py가 만든 실제 화면 + 실제 인쇄 PDF 렌더)
출력: marketing/ansimlog-demo-15s.mp4 (1080x1920 / 30fps / H.264 / 5MB 이하)
      marketing/_preview_demo.png     (프레임 검수 그리드)

사용: python3 build_video.py [crf]
"""
import math, subprocess, sys, pathlib
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

BASE = pathlib.Path('/workspace/work/ansimlog-site/marketing')
CAP = BASE / 'captures'
VF = '/workspace/work/wideguard-reels/fonts/PretendardVariable.ttf'

W, H = 1080, 1920
FPS = 30
CRF = sys.argv[1] if len(sys.argv) > 1 else '24'

_fc = {}
def font(size, weight=800):
    key = (int(size), int(weight))
    if key not in _fc:
        f = ImageFont.truetype(VF, int(size))
        try:
            f.set_variation_by_axes([weight])
        except Exception:
            pass
        _fc[key] = f
    return _fc[key]

_m = ImageDraw.Draw(Image.new('RGB', (8, 8)))
def tw(s, f):
    return _m.textlength(s, font=f)

NAVY_D = (6, 15, 29)
NAVY_L = (17, 38, 68)
GOLD = (200, 169, 97, 255)
GOLD_L = (226, 200, 142)

# ------------------------------------------------------------------ assets
def load(name):
    return Image.open(CAP / name).convert('RGB')

shot = {n: load(n) for n in ['s1-top.png', 's2-check.png', 's3-result.png', 's4-timeline.png']}
cover = load('s5-print-cover.png')
plist = load('s6-print-list.png')


def rounded(im, r=18):
    mask = Image.new('L', im.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, im.size[0] - 1, im.size[1] - 1], r, fill=255)
    out = im.convert('RGBA')
    out.putalpha(mask)
    return out


def with_shadow(card, blur=30, op=120, dy=20):
    pad = blur * 2
    w, h = card.size
    layer = Image.new('RGBA', (w + pad * 2, h + pad * 2), (0, 0, 0, 0))
    sh = Image.new('RGBA', layer.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([pad, pad + dy, pad + w, pad + dy + h], 20, fill=(0, 0, 0, op))
    layer.alpha_composite(sh.filter(ImageFilter.GaussianBlur(blur)))
    layer.alpha_composite(card, (pad, pad))
    return layer, pad


def ease(p):
    return 0.5 - 0.5 * math.cos(math.pi * min(max(p, 0.0), 1.0))


# ------------------------------------------------------------------ backgrounds
_np_bg = np.zeros((H, W, 3), dtype=float)
_ys = np.linspace(0, 1, H)[:, None]
for _c in range(3):
    _np_bg[:, :, _c] = NAVY_D[_c] + (NAVY_L[_c] - NAVY_D[_c]) * (_ys ** 1.2)

def navy_bg():
    """네이비 세로 그라데이션 + 중앙 상단 골드 글로우(경계 없는 가우시안)."""
    ys = np.arange(H)[:, None].astype(float)
    g = np.exp(-((ys - H * 0.26) ** 2) / (2 * (H * 0.30) ** 2))
    arr = _np_bg.copy()
    for c, v in enumerate((200, 169, 97)):
        arr[:, :, c] = np.clip(arr[:, :, c] + g * 26 * (v / 255.0), 0, 255)
    rng = np.random.default_rng(7)
    arr = np.clip(arr + rng.normal(0, 1.6, arr.shape), 0, 255)   # 밴딩 방지용 미세 노이즈
    return Image.fromarray(arr.astype('uint8')).convert('RGBA')

BG = navy_bg()

def scrim():
    layer = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for i in range(560):
        a = int(165 * (i / 560) ** 1.5)
        d.line([(0, H - 560 + i), (W, H - 560 + i)], fill=(4, 10, 20, a))
    return layer

SCRIM = scrim()

def brand_chip():
    text = '안심로그 · ansimlog.kr'
    f = font(28, 700)
    w = tw(text, f)
    layer = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.rounded_rectangle([44, 150, 44 + w + 44, 150 + 58], 29, fill=(10, 26, 47, 130))
    d.text((44 + 22, 150 + 13), text, font=f, fill=(255, 255, 255, 205))
    return layer

CHIP = brand_chip()


# ------------------------------------------------------------------ captions
def caption(lines, sub=None):
    f1, f2 = font(62, 800), font(31, 600)
    pad_x, pad_y = 46, 32
    w1 = max(tw(t, f1) for t in lines)
    w2 = tw(sub, f2) if sub else 0
    bw = max(w1, w2) + pad_x * 2
    bh = pad_y * 2 + len(lines) * 82 + (46 if sub else 0)
    layer = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    x0, y0 = (W - bw) / 2, 1296
    d.rounded_rectangle([x0, y0, x0 + bw, y0 + bh], 26, fill=(8, 18, 34, 216))
    d.rounded_rectangle([x0 + 18, y0 + 26, x0 + 24, y0 + bh - 26], 3, fill=GOLD)
    yy = y0 + pad_y - 8
    for t in lines:
        d.text(((W - tw(t, f1)) / 2, yy), t, font=f1, fill=(255, 255, 255, 255))
        yy += 82
    if sub:
        yy += 12
        d.text(((W - tw(sub, f2)) / 2, yy), sub, font=f2, fill=(226, 200, 142, 255))
    return layer


# ------------------------------------------------------------------ scene builders
def scene_mobile(img, zoom0, zoom1, cy0, cy1, cap, chip=False):
    def render(p):
        e = ease(p)
        z = zoom0 + (zoom1 - zoom0) * e
        cy = cy0 + (cy1 - cy0) * e
        sw, sh = img.size
        cw, ch = sw / z, sh / z
        y = min(max(cy * sh, ch / 2), sh - ch / 2)
        box = (sw / 2 - cw / 2, y - ch / 2, sw / 2 + cw / 2, y + ch / 2)
        frame = img.resize((W, H), Image.LANCZOS, box=box).convert('RGBA')
        frame.alpha_composite(SCRIM)
        frame.alpha_composite(cap)
        if chip:
            frame.alpha_composite(CHIP)
        return frame
    return render


def scene_page(img, crop, cap, card_w=940, center_y=0.42, zoom=1.03):
    part0 = img.crop(crop)
    ar = part0.size[1] / part0.size[0]

    def render(p):
        e = ease(p)
        cw = card_w * (1 + (zoom - 1) * e)
        part = part0.resize((int(cw), int(cw * ar)), Image.LANCZOS)
        # 잘린 밝은 여백이 남지 않도록 상단을 살짝 크롭해 카드로 사용
        card = rounded(part, 16)
        card, pad = with_shadow(card)
        cx = (W - card.size[0]) / 2
        cy = H * center_y - card.size[1] / 2
        frame = BG.copy()
        frame.alpha_composite(card, (int(cx), int(cy)))
        d = ImageDraw.Draw(frame)
        label = '인쇄 → PDF 저장'
        f = font(30, 700)
        lw = tw(label, f)
        ly = cy + pad - 76
        d.rounded_rectangle([(W - lw) / 2 - 28, ly, (W + lw) / 2 + 28, ly + 62], 31, fill=GOLD)
        d.text(((W - lw) / 2, ly + 12), label, font=f, fill=(26, 19, 5, 255))
        frame.alpha_composite(cap)
        return frame
    return render


def scene_end():
    frame = BG.copy()
    d = ImageDraw.Draw(frame)
    cx, cy, s = W / 2, 520, 132
    d.rounded_rectangle([cx - s / 2, cy - s / 2, cx + s / 2, cy + s / 2], 32,
                        fill=(10, 26, 47, 255), outline=(200, 169, 97, 255), width=3)
    pts = [(cx, cy - 38), (cx + 29, cy - 27), (cx + 29, cy + 2), (cx, cy + 30), (cx - 29, cy + 2), (cx - 29, cy - 27)]
    d.line(pts + [pts[0]], fill=GOLD, width=5, joint='curve')
    d.line([(cx - 12, cy - 2), (cx - 3, cy + 8), (cx + 13, cy - 12)], fill=(255, 255, 255, 255), width=5, joint='curve')

    f_brand, f_url = font(98, 800), font(76, 800)
    f_mid, f_small = font(38, 600), font(28, 500)
    d.text(((W - tw('안심로그', f_brand)) / 2, 660), '안심로그', font=f_brand, fill=(255, 255, 255, 255))
    f_en = font(30, 700)
    w_en = sum(tw(c, f_en) for c in 'SAFELOG') + 11 * 6
    xx = (W - w_en) / 2
    for c in 'SAFELOG':
        d.text((xx, 790), c, font=f_en, fill=GOLD)
        xx += tw(c, f_en) + 11
    d.line([(W / 2 - 64, 872), (W / 2 + 64, 872)], fill=GOLD, width=3)
    d.text(((W - tw('ansimlog.kr', f_url)) / 2, 916), 'ansimlog.kr', font=f_url, fill=GOLD_L)
    for i, line in enumerate(['무료 · 설치 없음 · 회원가입 없음',
                              '입력한 내용은 브라우저 안에서만 처리됩니다']):
        d.text(((W - tw(line, f_mid)) / 2, 1062 + i * 62), line, font=f_mid, fill=(226, 232, 242, 238))
    d.line([(140, 1560), (W - 140, 1560)], fill=(200, 169, 97, 110), width=2)
    for i, line in enumerate(['법률 자문·수사 대행이 아닌 기록 정리 보조 도구입니다.',
                              '긴급 상황은 112 · 여성긴급전화 1366(24시간)']):
        d.text(((W - tw(line, f_small)) / 2, 1600 + i * 48), line, font=f_small, fill=(178, 192, 210, 225))
    return frame


# ------------------------------------------------------------------ timeline
def build_timeline():
    return [
        (2.7, scene_mobile(shot['s1-top.png'], 1.07, 1.00, 0.40, 0.32,
                           caption(['카톡·문자·메모로 흩어진 기록', '경찰에 낼 수 있는 형태로'],
                                   sub='입력값 서버 전송 없음 · 기기 저장 없음'), chip=False)),
        (2.2, scene_mobile(shot['s2-check.png'], 1.00, 1.06, 0.30, 0.44,
                           caption(['1분이면 위험 신호 자가점검'], sub='체크 몇 개면 충분합니다'))),
        (1.7, scene_mobile(shot['s3-result.png'], 1.04, 1.00, 0.30, 0.26,
                           caption(['경고 단계에선 대응 가이드까지'], sub='112 · 1366 안내 그대로'))),
        (2.6, scene_mobile(shot['s4-timeline.png'], 1.00, 1.05, 0.26, 0.40,
                           caption(['5분이면 시간순 타임라인'], sub='적기만 하면 자동으로 정렬됩니다'))),
        (1.7, scene_page(cover, (70, 150, 1242, 1175),
                         caption(['경찰 제출용 A4 요약표'], sub='표지에 자가점검 결과·기록 개요'),
                         card_w=900, center_y=0.40)),
        (1.7, scene_page(plist, (70, 140, 1242, 700),
                         caption(['사건 일람표까지 한 장에'], sub='인쇄 대화상자에서 PDF 저장'),
                         card_w=950, center_y=0.37)),
        (2.4, lambda p: scene_end()),
    ]


def render_video():
    scenes = build_timeline()
    total = sum(d for d, _ in scenes)
    F = 0.0            # 장면 전환은 하드 컷 (화면 데모: 겹침·회색 번짐 방지)
    n = int(round(total * FPS))
    print(f'total {total:.2f}s, frames {n}')

    cmd = ['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24',
           '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
           '-an', '-c:v', 'libx264', '-preset', 'slow', '-crf', str(CRF),
           '-profile:v', 'high', '-level', '4.2', '-pix_fmt', 'yuv420p',
           '-movflags', '+faststart', str(BASE / 'ansimlog-demo-15s.mp4')]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)

    starts, acc = [], 0.0
    for d, _ in scenes:
        starts.append(acc)
        acc += d

    for i in range(n):
        t = i / FPS
        # 현재 장면
        si = max(k for k, s0 in enumerate(starts) if s0 <= t + 1e-9)
        d, fn = scenes[si]
        # 전환 구간이면 이전 장면과 세로 푸시
        if F > 0 and si > 0 and t < starts[si] + F:
            p = ease((t - starts[si]) / F)
            frame = Image.blend(scenes[si - 1][1](1.0).convert('RGB'), fn(0.0).convert('RGB'), p)
        else:
            frame = fn(min(max((t - starts[si]) / d, 0.0), 1.0))
        proc.stdin.write(frame.convert('RGB').tobytes())
        if i % 90 == 0:
            print('frame', i, '/', n, flush=True)
    proc.stdin.close()
    proc.wait()
    print('encoded →', BASE / 'ansimlog-demo-15s.mp4')


def preview_grid():
    scenes = build_timeline()
    total = sum(d for d, _ in scenes)
    picks, labels = [], []
    acc = 0.0
    for d, fn in scenes:
        picks.append(fn(0.5))
        labels.append(f'{acc:0.1f}s')
        acc += d

    cols, rows = 4, 2
    tw_, th_ = 300, 533
    pad, top = 16, 74
    grid = Image.new('RGB', (cols * tw_ + (cols + 1) * pad, rows * (th_ + 44) + top + pad), (18, 26, 38))
    d = ImageDraw.Draw(grid)
    d.text((pad, 20), f'안심로그 15초 시연 — 프레임 검수 (총 {total:.1f}초 / 1080x1920 / 30fps / H.264)',
           font=font(28, 800), fill=(240, 244, 250))
    for k, im in enumerate(picks[:7]):
        c, r = k % cols, k // cols
        x = pad + c * (tw_ + pad)
        y = top + r * (th_ + 44)
        grid.paste(im.convert('RGB').resize((tw_, th_), Image.LANCZOS), (x, y))
        d.rectangle([x, y, x + tw_ - 1, y + th_ - 1], outline=(70, 84, 104))
        d.text((x + 6, y + th_ + 8), labels[k], font=font(26, 700), fill=(200, 169, 97))

    # 8번째 칸: 사양·자막 목록
    x = pad + 3 * (tw_ + pad)
    y = top + (th_ + 44)
    d.rounded_rectangle([x, y, x + tw_ - 1, y + th_ - 1], 10, fill=(12, 20, 32), outline=(70, 84, 104))
    d.text((x + 14, y + 14), '영상 사양 · 자막', font=font(24, 800), fill=(226, 200, 142))
    size_mb = (BASE / 'ansimlog-demo-15s.mp4').stat().st_size / 1e6 if (BASE / 'ansimlog-demo-15s.mp4').exists() else 0
    spec = [f'{total:.1f}초 · 450프레임', '1080×1920 · 30fps', f'H.264 High · {size_mb:.2f}MB']
    yy = y + 54
    for t in spec:
        d.text((x + 14, yy), t, font=font(20, 600), fill=(214, 224, 236)); yy += 28
    yy += 10
    d.text((x + 14, yy), '자막', font=font(21, 800), fill=(226, 200, 142)); yy += 30
    subs = ['카톡·문자·메모로 흩어진 기록', '1분이면 위험 신호 자가점검', '경고 단계엔 대응 가이드까지',
            '5분이면 시간순 타임라인', '경찰 제출용 A4 요약표', '사건 일람표까지 한 장에', '엔드카드 ansimlog.kr']
    for t in subs:
        d.text((x + 14, yy), '· ' + t, font=font(18, 500), fill=(190, 202, 218)); yy += 26
    grid.save(BASE / '_preview_demo.png')
    print('preview →', BASE / '_preview_demo.png', grid.size)


if __name__ == '__main__':
    if len(sys.argv) > 2 and sys.argv[2] == 'preview':
        preview_grid()
    else:
        render_video()
        preview_grid()
