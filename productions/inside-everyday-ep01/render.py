import cairo, math, json, sys, subprocess, random, os
BASE = os.path.dirname(os.path.abspath(__file__))
WORK = os.environ.get('EP_WORK', os.path.join(BASE, 'work'))
FONT = os.environ.get('EP_FONT', 'Segoe UI' if os.name == 'nt' else 'Inter')
MONO = os.environ.get('EP_MONO', 'Consolas' if os.name == 'nt' else 'DejaVu Sans Mono')
FFMPEG = os.environ.get('FFMPEG', 'ffmpeg')
W, H, FPS = 1920, 1080, 30
TL = json.load(open(os.path.join(WORK, 'timeline.json')))

def hexc(h, a=1.0):
    h = h.lstrip('#'); return (int(h[0:2],16)/255, int(h[2:4],16)/255, int(h[4:6],16)/255, a)
BG='#0e1726'; PANEL='#17253d'; CREAM='#f4ecdf'; AMBER='#ffb547'; TEAL='#3fd0b8'; CORAL='#ff6f61'; MUTED='#8a9bb3'; BLUE='#4da3ff'

def ease(x):
    x = max(0.0, min(1.0, x)); return x*x*(3-2*x)
def prog(t, t0, d=0.6): return ease((t-t0)/d)

def col(cr, c, a=1.0):
    r,g,b,aa = hexc(c); cr.set_source_rgba(r,g,b,a*aa)

def text(cr, s, x, y, size, c=CREAM, a=1.0, weight='bold', align='left', font=None):
    font = font or FONT
    if a <= 0: return 0
    cr.select_font_face(font, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if weight=='bold' else cairo.FONT_WEIGHT_NORMAL)
    cr.set_font_size(size)
    ext = cr.text_extents(s)
    if align == 'center': x = x - ext.x_advance/2
    elif align == 'right': x = x - ext.x_advance
    col(cr, c, a); cr.move_to(x, y); cr.show_text(s)
    return ext.x_advance

def twidth(cr, s, size, weight='bold'):
    cr.select_font_face(FONT, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if weight=='bold' else cairo.FONT_WEIGHT_NORMAL)
    cr.set_font_size(size); return cr.text_extents(s).x_advance

def rrect(cr, x, y, w, h, r):
    cr.new_sub_path(); cr.arc(x+w-r, y+r, r, -math.pi/2, 0); cr.arc(x+w-r, y+h-r, r, 0, math.pi/2)
    cr.arc(x+r, y+h-r, r, math.pi/2, math.pi); cr.arc(x+r, y+r, r, math.pi, 3*math.pi/2); cr.close_path()

def chip(cr, s, x, y, size=34, c=AMBER, a=1.0, fill=PANEL, align='left'):
    if a <= 0: return
    w = twidth(cr, s, size) + size*1.2; h = size*1.8
    if align == 'center': x -= w/2
    cr.save(); cr.translate(0, (1-a)*20)
    rrect(cr, x, y, w, h, h/2); col(cr, fill, 0.95*a); cr.fill_preserve(); col(cr, c, a); cr.set_line_width(3); cr.stroke()
    text(cr, s, x+size*0.6, y+h*0.66, size, CREAM, a)
    cr.restore()
    return w

def circle(cr, x, y, r, c, a=1.0, fill=True, lw=3):
    cr.new_path(); cr.arc(x, y, r, 0, 2*math.pi); col(cr, c, a)
    if fill: cr.fill()
    else: cr.set_line_width(lw); cr.stroke()

random.seed(7)
STARS = [(random.random()*W, random.random()*H, random.random()*1.6+0.4, random.random()) for _ in range(160)]
def background(cr, t, stars=True):
    g = cairo.RadialGradient(W*0.5, H*0.35, 100, W*0.5, H*0.5, 1300)
    g.add_color_stop_rgb(0, *hexc('#16243c')[:3]); g.add_color_stop_rgb(1, *hexc('#0a111d')[:3])
    cr.set_source(g); cr.paint()
    if stars:
        for (x,y,r,p) in STARS:
            a = 0.25 + 0.25*math.sin(t*1.3 + p*6.28)
            circle(cr, x, y, r, CREAM, a)

def brand(cr):
    text(cr, 'INSIDE EVERYDAY', 60, 70, 24, AMBER, 0.9)

def satellite(cr, x, y, s=1.0, c=CREAM, a=1.0, ang=0.0):
    cr.save(); cr.translate(x, y); cr.rotate(ang); cr.scale(s, s)
    col(cr, '#2a4f7a', a); cr.rectangle(-46, -10, 30, 20); cr.fill(); cr.rectangle(16, -10, 30, 20); cr.fill()
    col(cr, TEAL, a*0.8); cr.set_line_width(1.5)
    for xx in (-46, -36, -26, 16, 26, 36): cr.move_to(xx, -10); cr.line_to(xx, 10)
    cr.stroke()
    rrect(cr, -14, -14, 28, 28, 5); col(cr, c, a); cr.fill()
    circle(cr, 0, 0, 5, AMBER, a)
    cr.restore()

def phone(cr, x, y, s=1.0, a=1.0, screen='#1d3557', dot=True, t=0):
    cr.save(); cr.translate(x, y); cr.scale(s, s)
    rrect(cr, -90, -170, 180, 340, 26); col(cr, '#e9e4da', a); cr.fill()
    rrect(cr, -80, -155, 160, 310, 18); col(cr, screen, a); cr.fill()
    if dot:
        cr.save(); rrect(cr, -80, -155, 160, 310, 18); cr.clip()
        col(cr, '#2c4a73', a); cr.set_line_width(5)
        for i in range(-3, 4):
            cr.move_to(-90, i*55+10); cr.line_to(90, i*55-20); cr.stroke()
            cr.move_to(i*45, -160); cr.line_to(i*45+30, 160); cr.stroke()
        col(cr, '#3f9b6b', a*0.7); rrect(cr, 20, -120, 50, 60, 6); cr.fill()
        pr = (t*0.8) % 1.0
        circle(cr, 0, 10, 14 + 40*pr, BLUE, a*(1-pr)*0.5)
        circle(cr, 0, 10, 16, '#ffffff', a); circle(cr, 0, 10, 11, BLUE, a)
        cr.restore()
    cr.restore()

def earth(cr, x, y, r, a=1.0):
    g = cairo.RadialGradient(x - r*0.35, y - r*0.35, r*0.1, x, y, r)
    g.add_color_stop_rgba(0, 0.25, 0.55, 0.85, a); g.add_color_stop_rgba(1, 0.06, 0.18, 0.38, a)
    cr.new_path(); cr.arc(x, y, r, 0, 2*math.pi); cr.set_source(g); cr.fill()
    cr.save(); cr.new_path(); cr.arc(x, y, r, 0, 2*math.pi); cr.clip()
    col(cr, '#3f9b6b', 0.75*a)
    for (dx, dy, rx, ry) in [(-0.3,-0.25,0.35,0.22),(0.25,0.05,0.28,0.35),(-0.15,0.4,0.2,0.15),(0.45,-0.45,0.18,0.1)]:
        cr.save(); cr.translate(x+dx*r, y+dy*r); cr.scale(rx*r, ry*r); cr.arc(0,0,1,0,2*math.pi); cr.restore(); cr.fill()
    cr.restore()
    circle(cr, x, y, r+6, BLUE, 0.25*a, fill=False, lw=8)

def wrap(cr, s, size, maxw):
    words = s.split(); lines = []; cur = ''
    for w_ in words:
        tst = (cur + ' ' + w_).strip()
        if twidth(cr, tst, size) > maxw and cur: lines.append(cur); cur = w_
        else: cur = tst
    if cur: lines.append(cur)
    return lines

def para(cr, s, x, y, size, maxw, c=CREAM, a=1.0, lh=1.3, align='left'):
    for i, ln in enumerate(wrap(cr, s, size, maxw)):
        text(cr, ln, x, y + i*size*lh, size, c, a, align=align)

# ---------- caption chunks ----------
def build_caps():
    meas = cairo.Context(cairo.ImageSurface(cairo.FORMAT_ARGB32, 10, 10))
    chunks = []
    for sc in TL:
        for (t0, t1, s) in sc['caps']:
            lines = wrap(meas, s, 40, 1300)
            groups = [lines[i:i+2] for i in range(0, len(lines), 2)]
            total = sum(len(' '.join(g)) for g in groups); tt = t0
            for g in groups:
                d = (t1 - t0) * len(' '.join(g)) / total
                chunks.append((tt, tt + d, g)); tt += d
    return chunks
CAPS = build_caps()

def captions(cr, T):
    for (t0, t1, lines) in CAPS:
        if t0 <= T < t1 + 0.12:
            n = len(lines); size = 40; lh = 54
            w = max(twidth(cr, l, size) for l in lines) + 60
            y0 = H - 60 - n*lh
            rrect(cr, W/2 - w/2, y0 - 6, w, n*lh + 22, 14); cr.set_source_rgba(0.03, 0.06, 0.11, 0.78); cr.fill()
            for i, l in enumerate(lines):
                text(cr, l, W/2, y0 + 44 + i*lh, size, '#ffffff', 1.0, align='center')
            return

# ---------- scenes ----------
def S(sc):
    out = []; prev = ''
    for c in sc['caps']:
        if not prev.endswith(':'): out.append(c[0] - sc['start'])
        prev = c[2].strip()
    return out

def sc_hook(cr, t, D, s):
    background(cr, t, stars=False)
    col(cr, '#13233a'); cr.paint()
    col(cr, '#1c3352'); cr.set_line_width(14)
    for i in range(-6, 14):
        cr.move_to(i*170 - 200, -50); cr.line_to(i*170 + 300, 1150); cr.stroke()
    for j in range(0, 9):
        cr.move_to(-50, j*140 + 30); cr.line_to(2000, j*140 - 120); cr.stroke()
    z = 1.0 + 0.012*t
    phone(cr, W*0.30, H*0.47, 1.25*z, 1.0, t=t)
    text(cr, 'You are here.', W*0.30, H*0.47 + 300, 40, CREAM, prog(t, 0.6), align='center')
    text(cr, 'No address typed.', 1000, 330, 56, CREAM, prog(t, s[2]))
    text(cr, 'Nobody asked.', 1000, 410, 56, CREAM, prog(t, s[3]))
    text(cr, 'So how does it know?', 1000, 520, 70, AMBER, prog(t, s[4]))
    a = prog(t, s[4])
    chip(cr, '~30 satellites', 1000, 600, 32, TEAL, prog(t, s[5]))
    chip(cr, 'the speed of light', 1000, 680, 32, BLUE, prog(t, s[5] + 1.6))
    chip(cr, 'Einstein', 1000, 760, 32, CORAL, prog(t, s[5] + 3.4))

def sc_title(cr, t, D, s):
    background(cr, t)
    a = prog(t, 0.1, 0.8)
    earth(cr, W/2, H + 380, 620, 0.9)
    text(cr, 'INSIDE EVERYDAY  ·  EPISODE 1', W/2, 330, 30, AMBER, a, align='center')
    cr.save(); cr.translate(0, (1-a)*30)
    text(cr, 'How Your Phone Knows', W/2, 460, 96, CREAM, a, align='center')
    text(cr, 'Exactly Where You Are', W/2, 570, 96, CREAM, a, align='center')
    cr.restore()
    for i in range(3):
        ang = t*0.15 + i*2.1
        satellite(cr, W/2 + 800*math.cos(ang), 800 + 120*math.sin(ang), 0.9, a=a*0.9, ang=ang)

def orbit_pts(t, n_planes=6, per=5):
    pts = []
    for p in range(n_planes):
        tilt = math.radians(55); rot = p * math.pi / n_planes * 2
        for k in range(per):
            th = t*0.18 + k*2*math.pi/per + p*0.5
            x3 = math.cos(th); y3 = math.sin(th)*math.cos(tilt); z3 = math.sin(th)*math.sin(tilt)
            xr = x3*math.cos(rot) - z3*math.sin(rot); zr = x3*math.sin(rot) + z3*math.cos(rot)
            pts.append((xr, y3, zr, p))
    return pts

def sc_constellation(cr, t, D, s):
    background(cr, t)
    cx, cy, R, OR = 640, 560, 190, 400
    a = prog(t, 0)
    pts = orbit_pts(t)
    # orbit rings
    for p in range(6):
        tilt = math.radians(55); rot = p*math.pi/6*2
        cr.new_path()
        for i in range(121):
            th = i/120*2*math.pi
            x3 = math.cos(th); y3 = math.sin(th)*math.cos(tilt); z3 = math.sin(th)*math.sin(tilt)
            xr = x3*math.cos(rot) - z3*math.sin(rot)
            X = cx + OR*xr; Y = cy + OR*y3*0.9
            (cr.move_to if i == 0 else cr.line_to)(X, Y)
        col(cr, TEAL, 0.18*a); cr.set_line_width(2); cr.stroke()
    back = [p for p in pts if p[2] < 0]; front = [p for p in pts if p[2] >= 0]
    for (x, y, z, p) in back: circle(cr, cx + OR*x, cy + OR*y*0.9, 7, AMBER, 0.45*a)
    earth(cr, cx, cy, R, a)
    for (x, y, z, p) in front: circle(cr, cx + OR*x, cy + OR*y*0.9, 9, AMBER, a)
    text(cr, 'GPS', 1180, 250, 90, CREAM, prog(t, 0.3))
    text(cr, 'Global Positioning System', 1180, 305, 34, MUTED, prog(t, 0.6), weight='normal')
    items = [('20,200 km above you', 0), ('32 working satellites (late 2026)', 2), ('2 trips around Earth per day', 3), ('6 orbits, 4+ always in view', 3)]
    for i, (lbl, si) in enumerate(items):
        tt = s[min(si, len(s)-1)] + (3.0 if i == 3 else 0)
        chip(cr, lbl, 1180, 380 + i*100, 34, AMBER if i % 2 == 0 else TEAL, prog(t, tt))

def waves(cr, x, y, t, c, a, n=4, spread=0.5, rmax=420, down=True):
    for i in range(n):
        ph = ((t*0.6 + i/n) % 1.0)
        r = 40 + ph*rmax
        cr.new_path()
        base = math.pi/2 if down else -math.pi/2
        cr.arc(x, y, r, base - spread, base + spread)
        col(cr, c, a*(1-ph)*0.8); cr.set_line_width(4); cr.stroke()

def sc_listen(cr, t, D, s):
    background(cr, t)
    sats = [(360, 210), (960, 150), (1560, 210)]
    for i, (x, y) in enumerate(sats):
        satellite(cr, x, y, 1.1, ang=0.1*math.sin(t+i))
        waves(cr, x, y + 20, t + i*0.3, TEAL, prog(t, s[3]), n=5, spread=0.6, rmax=520)
    phone(cr, 960, 700, 0.8, t=t)
    a = prog(t, s[4])
    text(cr, 'Satellites broadcast.', 300, 560, 52, TEAL, a)
    text(cr, 'Your phone only listens.', 1180, 560, 52, AMBER, prog(t, s[4] + 1.2))
    # crossed out upward arrow
    a1 = prog(t, s[1])
    if a1 > 0:
        cr.save(); col(cr, CORAL, a1); cr.set_line_width(8)
        cr.move_to(1150, 760); cr.line_to(1150, 640); cr.stroke()
        cr.move_to(1125, 670); cr.line_to(1150, 640); cr.line_to(1175, 670); cr.stroke()
        cr.move_to(1110, 680); cr.line_to(1190, 740); cr.stroke(); cr.restore()
        text(cr, 'sends nothing', 1210, 715, 34, CORAL, a1)
    for i, lbl in enumerate(['No mobile signal', 'Middle of the ocean', 'Airplane mode']):
        chip(cr, 'Works with: ' + lbl if i == 0 else lbl, 120 if i == 0 else 0, 0, 0, a=0) if False else None
    labs = ['No mobile signal', 'Middle of the ocean', 'Airplane mode']
    for i, lbl in enumerate(labs):
        chip(cr, lbl, 140, 630 + i*88, 32, TEAL, prog(t, s[5] + i*0.9))
    text(cr, 'GPS still works:', 140, 610, 32, MUTED, prog(t, s[5]), weight='normal')

def sc_message(cr, t, D, s):
    background(cr, t)
    satellite(cr, 330, 520, 2.0, ang=0.05*math.sin(t))
    waves(cr, 470, 520, t, TEAL, 1.0, n=4, spread=0.35, rmax=300, down=True) if False else None
    for i in range(4):
        ph = ((t*0.6 + i/4) % 1.0); r = 60 + ph*260
        cr.new_path(); cr.arc(430, 520, r, -0.4, 0.4); col(cr, TEAL, (1-ph)*0.8); cr.set_line_width(4); cr.stroke()
    x0, y0 = 800, 260
    a = prog(t, s[1])
    rrect(cr, x0, y0, 960, 520, 24); col(cr, PANEL, 0.95*a); cr.fill_preserve(); col(cr, TEAL, a); cr.set_line_width(3); cr.stroke()
    text(cr, 'BROADCAST, ON REPEAT', x0 + 50, y0 + 70, 28, TEAL, a)
    rows = [('Who I am', 'Satellite 17'), ('Where I am', 'precise orbit position'), ('Exact time', '12:00:00.000 000 000')]
    for i, (k, v) in enumerate(rows):
        tt = s[2] + i*1.3
        ai = prog(t, tt)
        text(cr, k, x0 + 50, y0 + 170 + i*100, 36, MUTED, ai, weight='normal')
        text(cr, v, x0 + 340, y0 + 170 + i*100, 40, CREAM if i < 2 else AMBER, ai, font=MONO if i == 2 else FONT)
    chip(cr, 'Position + time. That is all.', x0 + 50, y0 + 410, 34, AMBER, prog(t, s[3]))

def sc_lightspeed(cr, t, D, s):
    background(cr, t)
    sx, sy, px, py = 300, 220, 1500, 760
    satellite(cr, sx, sy, 1.3)
    phone(cr, px, py, 0.65, t=t)
    cr.set_dash([10, 14]); col(cr, MUTED, 0.6); cr.set_line_width(3); cr.move_to(sx+40, sy+30); cr.line_to(px-60, py-100); cr.stroke(); cr.set_dash([])
    cyc = 2.6; ph = (t % cyc) / cyc
    if ph < 0.6:
        f = ph/0.6; x = sx+40 + (px-60-sx-40)*f; y = sy+30 + (py-100-sy-30)*f
        circle(cr, x, y, 16, TEAL, 0.35); circle(cr, x, y, 8, TEAL)
    text(cr, '300,000 km', 760, 300, 64, CREAM, prog(t, 0.3))
    text(cr, 'every second', 760, 360, 38, MUTED, prog(t, 0.5), weight='normal')
    text(cr, 'Travel time:', 1150, 330, 36, MUTED, prog(t, s[1]), weight='normal')
    text(cr, '~0.07 s', 1150, 400, 64, AMBER, prog(t, s[1]))
    a = prog(t, s[2])
    rrect(cr, 220, 800, 820, 150, 20); col(cr, PANEL, 0.95*a); cr.fill()
    text(cr, 'arrived  −  time stamp  =  travel time', 260, 890, 36, CREAM, a)
    a = prog(t, s[min(4, len(s)-1)])
    rrect(cr, 220, 560, 820, 170, 20); col(cr, PANEL, 0.95*a); cr.fill_preserve(); col(cr, AMBER, a); cr.set_line_width(3); cr.stroke()
    text(cr, 'distance =', 260, 630, 40, MUTED, a, weight='normal')
    text(cr, 'travel time × speed of light', 260, 690, 44, AMBER, a)

def circ_int(p0, r0, p1, r1):
    d = math.dist(p0, p1); a = (r0*r0 - r1*r1 + d*d)/(2*d); h = math.sqrt(max(0, r0*r0 - a*a))
    xm = p0[0] + a*(p1[0]-p0[0])/d; ym = p0[1] + a*(p1[1]-p0[1])/d
    return [(xm + h*(p1[1]-p0[1])/d, ym - h*(p1[0]-p0[0])/d), (xm - h*(p1[1]-p0[1])/d, ym + h*(p1[0]-p0[0])/d)]

def sc_circles(cr, t, D, s):
    background(cr, t)
    P = (820, 500)
    sats = [(560, 300), (1130, 330), (960, 790)]
    cols = [TEAL, BLUE, CORAL]
    starts = [s[2], s[3], s[4]]
    for i, (q, c, st) in enumerate(zip(sats, cols, starts)):
        a = prog(t, st - 0.5)
        satellite(cr, q[0], q[1], 0.8, a=a)
        r = math.dist(q, P); g = prog(t, st, 1.4)
        if g > 0:
            cr.new_path(); cr.arc(q[0], q[1], r, -math.pi/2, -math.pi/2 + 2*math.pi*g); col(cr, c, 0.85); cr.set_line_width(4); cr.stroke()
    if t > s[3] + 1.4:
        for (x, y) in circ_int(sats[0], math.dist(sats[0], P), sats[1], math.dist(sats[1], P)):
            onep = abs(x-P[0]) < 2 and abs(y-P[1]) < 2
            if t > s[4] + 1.4 and not onep: continue
            circle(cr, x, y, 14, '#ffffff', 0.9)
    if t > s[4] + 1.4:
        pr = (t*0.8) % 1
        circle(cr, P[0], P[1], 18 + 40*pr, AMBER, 0.5*(1-pr)); circle(cr, P[0], P[1], 16, AMBER)
        text(cr, 'You', P[0] + 30, P[1] - 20, 44, AMBER)
    lbls = [('1 distance: a circle', s[2]), ('2 distances: 2 points', s[3]), ('3 distances: 1 point', s[4])]
    for i, (l, tt) in enumerate(lbls):
        text(cr, l, 1460, 620 + i*70, 36, [TEAL, BLUE, CORAL][i], prog(t, tt))
    chip(cr, 'Trilateration', 1460, 840, 38, AMBER, prog(t, s[6]))

def clockface(cr, x, y, r, ang_h, ang_m, c, a=1.0):
    circle(cr, x, y, r, PANEL, a); circle(cr, x, y, r, c, a, fill=False, lw=5)
    for i in range(12):
        an = i*math.pi/6; col(cr, MUTED, a); cr.set_line_width(3)
        cr.move_to(x + (r-14)*math.sin(an), y - (r-14)*math.cos(an)); cr.line_to(x + (r-4)*math.sin(an), y - (r-4)*math.cos(an)); cr.stroke()
    col(cr, CREAM, a); cr.set_line_width(7); cr.move_to(x, y); cr.line_to(x + r*0.5*math.sin(ang_h), y - r*0.5*math.cos(ang_h)); cr.stroke()
    col(cr, c, a); cr.set_line_width(4); cr.move_to(x, y); cr.line_to(x + r*0.8*math.sin(ang_m), y - r*0.8*math.cos(ang_m)); cr.stroke()

def sc_fourth(cr, t, D, s):
    background(cr, t)
    sph = prog(t, 0.2)
    if t < s[5] - 0.3:
        for i, (rr, c) in enumerate([(180, TEAL), (260, BLUE), (330, CORAL)]):
            cr.save(); cr.translate(420, 540); cr.scale(1, 0.35); cr.new_path(); cr.arc(0, 0, rr, 0, 2*math.pi); cr.restore(); col(cr, c, 0.3*sph); cr.set_line_width(3); cr.stroke()
            circle(cr, 420, 540, rr, c, 0.5*sph, fill=False, lw=3)
        text(cr, '3D: spheres, not circles', 420, 950, 36, MUTED, sph, align='center', weight='normal')
        a = prog(t, s[2])
        clockface(cr, 1100, 450, 150, t*0.05, t*0.6, TEAL, a)
        text(cr, 'Satellite', 1100, 670, 40, CREAM, a, align='center')
        text(cr, 'atomic clock', 1100, 720, 32, TEAL, a, align='center', weight='normal')
        wob = 0.25*math.sin(t*1.7)
        clockface(cr, 1550, 450, 150, t*0.05 + wob*0.1, t*0.6 + wob, CORAL, a)
        text(cr, 'Phone', 1550, 670, 40, CREAM, a, align='center')
        text(cr, 'cheap clock, drifts', 1550, 720, 32, CORAL, a, align='center', weight='normal')
    else:
        a = prog(t, s[5] - 0.3)
        P = (560, 700)
        for i, q in enumerate([(220, 220), (560, 160), (900, 230), (380, 380)]):
            ai = prog(t, s[5] + i*0.4)
            cr.set_dash([8, 10]); col(cr, AMBER, 0.7*ai); cr.set_line_width(3); cr.move_to(*q); cr.line_to(*P); cr.stroke(); cr.set_dash([])
            satellite(cr, q[0], q[1], 0.8, a=ai)
        phone(cr, P[0], P[1] + 80, 0.55, a, t=t)
        text(cr, '4 satellites  →  4 unknowns', 1100, 280, 50, CREAM, prog(t, s[6]))
        for i, (lbl, c) in enumerate([('East – west', TEAL), ('North – south', TEAL), ('Height', TEAL), ('Exact time', AMBER)]):
            chip(cr, lbl, 1100, 360 + i*105, 38, c, prog(t, s[6] + 0.8 + i*0.7))
        chip(cr, 'Your phone fixes its own clock', 1100, 800, 34, AMBER, prog(t, s[7]))

def sc_precision(cr, t, D, s):
    background(cr, t)
    a = prog(t, s[2])
    text(cr, 'Clock off by', 200, 300, 44, MUTED, a, weight='normal')
    text(cr, '1 millionth of a second', 200, 380, 70, CREAM, a)
    text(cr, 'Position off by', 200, 520, 44, MUTED, prog(t, s[2] + 1.5), weight='normal')
    text(cr, '300 metres', 200, 610, 100, CORAL, prog(t, s[2] + 1.5))
    g = prog(t, s[2] + 1.8, 1.5)
    rrect(cr, 200, 660, 1500*g + 1, 30, 15); col(cr, CORAL, 0.8); cr.fill()
    text(cr, '≈ 3 football pitches', 200 + 1500*g - 360, 740, 34, MUTED, g, weight='normal')
    chip(cr, 'Needed: 20–30 nanoseconds', 200, 790, 40, AMBER, prog(t, s[4]))
    text(cr, '(billionths of a second)', 960, 845, 34, MUTED, prog(t, s[4]), weight='normal')

def sc_einstein(cr, t, D, s):
    background(cr, t)
    base = 680; sc_ = 7.5
    bars = [('Moving fast', 'special relativity', -7, CORAL, s[2]), ('Weaker gravity', 'general relativity', 45, TEAL, s[4]), ('Net effect', 'per day', 38, AMBER, s[min(5, len(s)-1)])]
    col(cr, MUTED, 0.6); cr.set_line_width(2); cr.move_to(240, base); cr.line_to(1680, base); cr.stroke()
    text(cr, 'Satellite clock vs. clock on the ground, microseconds per day', 240, 130, 34, MUTED, prog(t, 0.3), weight='normal')
    for i, (l1, l2, v, c, tt) in enumerate(bars):
        g = prog(t, tt, 1.0); x = 360 + i*460
        h = v*sc_*g
        if g > 0:
            if v > 0: cr.rectangle(x, base - h, 220, h)
            else: cr.rectangle(x, base, 220, -h)
            col(cr, c, 0.9); cr.fill()
            lbl = ('+' if v > 0 else '−') + f'{abs(v)} µs'
            text(cr, lbl, x + 110, (base - h - 25) if v > 0 else (base - h + 55), 52, c, g, align='center')
        text(cr, l1, x + 110, base + 175 if v < 0 else base + 60, 38, CREAM, prog(t, tt), align='center')
        text(cr, l2, x + 110, base + (215 if v < 0 else 100), 30, MUTED, prog(t, tt), align='center', weight='normal')
    chip(cr, 'Speed: ~3.9 km per second', 240, 190, 30, CORAL, prog(t, s[1]))

def sc_drift(cr, t, D, s):
    background(cr, t, stars=False)
    col(cr, '#13233a'); cr.paint()
    col(cr, '#1c3352'); cr.set_line_width(10)
    for i in range(-4, 16): cr.move_to(i*150, 0); cr.line_to(i*150 + 200, H); cr.stroke()
    for j in range(0, 10): cr.move_to(0, j*120); cr.line_to(W, j*120 - 80); cr.stroke()
    TX, TY = 520, 560
    circle(cr, TX, TY, 18, '#ffffff'); circle(cr, TX, TY, 12, TEAL)
    text(cr, 'Where you are', TX - 120, TY + 60, 32, TEAL)
    t0 = s[2]; t1 = s[3] + 3.0
    g = prog(t, t0, max(0.5, t1 - t0)); g = max(0, min(1, (t - t0)/(t1 - t0))) if t > t0 else 0
    fixed = t > s[4]
    if fixed: g2 = 1 - prog(t, s[4], 1.5); g = g * g2 + 0
    DX, DY = TX + 1000*g, TY - 330*g
    if g > 0.01:
        cr.set_dash([10, 10]); col(cr, CORAL, 0.8); cr.set_line_width(4); cr.move_to(TX, TY); cr.line_to(DX, DY); cr.stroke(); cr.set_dash([])
        circle(cr, DX, DY, 18, '#ffffff'); circle(cr, DX, DY, 12, CORAL)
        day = 1 + int(6*g)
        text(cr, f'Day {day}: ~{day*10} km off', DX - 140, DY - 40, 40, CORAL)
    rrect(cr, 1180, 700, 640, 230, 20); a = prog(t, s[4]); col(cr, PANEL, 0.95*a); cr.fill_preserve(); col(cr, TEAL, a); cr.set_line_width(3); cr.stroke()
    text(cr, 'The fix', 1220, 770, 40, TEAL, a)
    para(cr, 'Clocks set to tick slightly slower before launch', 1220, 830, 34, 560, CREAM, a)
    chip(cr, 'Without relativity: ~10 km of error per day', 120, 120, 36, CORAL, prog(t, s[2]))
    text(cr, 'Einstein, in your pocket.', W/2, 1000, 44, AMBER, prog(t, s[min(4, len(s)-1)]), align='center') if False else None

def building(cr, x, w, h, a=1.0):
    cr.rectangle(x, 1000 - h, w, h); col(cr, '#22385a', a); cr.fill()
    col(cr, '#ffd27a', 0.25*a)
    for yy in range(int(1000 - h + 30), 980, 50):
        for xx in range(int(x + 15), int(x + w - 20), 40): cr.rectangle(xx, yy, 18, 24)
    cr.fill()

def sc_assist(cr, t, D, s):
    background(cr, t)
    for (x, w, h) in [(60, 200, 520), (300, 160, 680), (1080, 220, 640), (1340, 180, 480), (1560, 260, 700)]: building(cr, x, w, h)
    satellite(cr, 760, 130, 1.0)
    a = prog(t, s[1])
    # direct path blocked, reflected path
    cr.set_dash([12, 10]); col(cr, CORAL, a); cr.set_line_width(5)
    cr.move_to(760, 160); cr.line_to(1100, 520); cr.line_to(720, 880); cr.stroke(); cr.set_dash([])
    text(cr, 'bounced signal arrives late', 1200, 300, 34, CORAL, a) if False else None
    chip(cr, 'Weak signal: walls block it, buildings bounce it', 560, 980, 32, CORAL, a, align='center') if False else None
    phone(cr, 690, 880, 0.4, t=t)
    chip(cr, 'Signal bounces = dot on the wrong side', 480, 230, 32, CORAL, a)
    a2 = prog(t, s[4])
    # wifi icon
    wx, wy = 920, 760
    for i in range(3):
        cr.new_path(); cr.arc(wx, wy, 30 + i*28, -math.pi*0.75, -math.pi*0.25); col(cr, TEAL, a2); cr.set_line_width(8); cr.stroke()
    circle(cr, wx, wy, 8, TEAL, a2)
    # tower
    col(cr, AMBER, a2); cr.set_line_width(6)
    cr.move_to(240, 400); cr.line_to(210, 480); cr.move_to(240, 400); cr.line_to(270, 480); cr.move_to(240, 380); cr.line_to(240, 400); cr.stroke()
    circle(cr, 240, 378, 10, AMBER, a2)
    for i in range(2):
        cr.new_path(); cr.arc(240, 378, 30 + i*22, -math.pi*0.85, -math.pi*0.15); col(cr, AMBER, a2*0.8); cr.set_line_width(5); cr.stroke()
    a3 = prog(t, s[4] + 1.0)
    rrect(cr, 1240, 140, 600, 220, 20); col(cr, PANEL, 0.95*a3); cr.fill_preserve(); col(cr, TEAL, a3); cr.set_line_width(3); cr.stroke()
    text(cr, 'Assisted GPS', 1280, 210, 44, TEAL, a3)
    para(cr, 'Wi-Fi + mobile towers for a quick first guess', 1280, 265, 30, 520, CREAM, a3)

def sc_accuracy(cr, t, D, s):
    background(cr, t)
    cx, cy = 520, 560
    rings = [(60, TEAL, '~2 m', 'high-quality receiver', s[1]), (130, BLUE, 'a few m', 'phone, open sky', s[2]), (300, CORAL, 'tens of m', 'skyscrapers, indoors', s[3])]
    for (r, c, l1, l2, tt) in reversed(rings):
        g = prog(t, tt)
        circle(cr, cx, cy, r*g, c, 0.12*g); circle(cr, cx, cy, r*g, c, 0.9*g, fill=False, lw=4)
    circle(cr, cx, cy, 10, '#ffffff')
    for i, (r, c, l1, l2, tt) in enumerate(rings):
        a = prog(t, tt)
        text(cr, l1, 960, 300 + i*120, 50, c, a)
        text(cr, l2, 1220, 300 + i*120, 34, MUTED, a, weight='normal')
    tt = s[4]
    text(cr, 'Your phone listens to more than GPS:', 960, 700, 34, CREAM, prog(t, tt), weight='normal')
    for i, (l, c) in enumerate([('GPS (USA)', AMBER), ('Galileo (EU)', TEAL), ('GLONASS (Russia)', BLUE), ('BeiDou (China)', CORAL)]):
        chip(cr, l, 960 + (i % 2)*420, 740 + (i // 2)*90, 32, c, prog(t, tt + 1.0 + i*0.6))

def sc_privacy(cr, t, D, s):
    background(cr, t)
    satellite(cr, 300, 260, 1.1)
    for i in range(4):
        ph = ((t*0.6 + i/4) % 1.0); r = 40 + ph*300
        cr.new_path(); cr.arc(330, 290, r, 0.3, 1.2); col(cr, TEAL, (1-ph)*0.8); cr.set_line_width(4); cr.stroke()
    phone(cr, 760, 640, 0.8, t=t)
    text(cr, 'GPS: one-way', 160, 450, 40, TEAL, prog(t, 0.3))
    a = prog(t, s[2])
    # server
    for i in range(3):
        rrect(cr, 1380, 420 + i*90, 300, 70, 10); col(cr, PANEL, a); cr.fill_preserve(); col(cr, CORAL, a); cr.set_line_width(3); cr.stroke()
        circle(cr, 1420, 455 + i*90, 8, CORAL, a)
    text(cr, 'App servers', 1530, 720, 36, CORAL, a, align='center')
    if a > 0:
        f = ((t - s[2]) % 2.0) / 2.0
        col(cr, CORAL, a); cr.set_line_width(5); cr.move_to(880, 580); cr.line_to(1360, 530); cr.stroke()
        circle(cr, 880 + 480*f, 580 - 50*f, 10, CORAL, a)
        text(cr, 'your location', 1000, 520, 32, CORAL, a)
    chip(cr, 'Settings  ›  Privacy  ›  Location', 960, 790, 38, AMBER, prog(t, s[3]), align='center')

def sc_recap(cr, t, D, s):
    background(cr, t)
    text(cr, 'In three steps', W/2, 180, 60, CREAM, prog(t, 0), align='center')
    items = [('1', 'Satellites broadcast', 'position + exact time', TEAL), ('2', 'Phone measures delay', 'travel time → distance', BLUE), ('3', 'Four distances', 'your position + correct time', AMBER)]
    for i, (n, h1, h2, c) in enumerate(items):
        a = prog(t, s[min(i+1, len(s)-1)]); x = 160 + i*560
        cr.save(); cr.translate(0, (1-a)*30)
        rrect(cr, x, 300, 500, 480, 24); col(cr, PANEL, 0.95*a); cr.fill_preserve(); col(cr, c, a); cr.set_line_width(4); cr.stroke()
        circle(cr, x + 250, 400, 55, c, a); text(cr, n, x + 250, 424, 64, '#0e1726', a, align='center')
        para(cr, h1, x + 250, 560, 44, 420, CREAM, a, align='center')
        para(cr, h2, x + 250, 680, 32, 420, MUTED, a, align='center')
        cr.restore()

def sc_outro(cr, t, D, s):
    background(cr, t)
    tt = s[0]
    text(cr, 'Also running on GPS time:', W/2, 200, 44, MUTED, prog(t, 1.5), align='center', weight='normal')
    for i, l in enumerate(['Banks', 'Power grids', 'Mobile networks']):
        chip(cr, l, 460 + i*440, 250, 40, [AMBER, TEAL, BLUE][i], prog(t, 2.5 + i*0.6))
    a = prog(t, s[2])
    text(cr, 'What should we explain next?', W/2, 520, 64, AMBER, a, align='center')
    text(cr, 'Tell us in the comments.', W/2, 590, 40, CREAM, a, align='center', weight='normal')
    # end-screen zone
    a2 = prog(t, s[3])
    for i in range(2):
        rrect(cr, 330 + i*700, 660, 560, 315, 18); col(cr, PANEL, 0.6*a2); cr.fill_preserve(); col(cr, MUTED, 0.5*a2); cr.set_line_width(2); cr.stroke()

FUN = {k[3:]: v for k, v in globals().items() if k.startswith('sc_')}

def render_scene(idx, out):
    sc = TL[idx]; D = sc['end'] - sc['start']
    if sc['id'] == 'outro': D += 14.0
    s = S(sc); n = int(round(D*FPS))
    surf = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H); cr = cairo.Context(surf)
    ff = subprocess.Popen([FFMPEG, '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgra', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                           '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p', out], stdin=subprocess.PIPE)
    for f in range(n):
        t = f/FPS
        cr.save(); FUN[sc['id']](cr, t, D, s); cr.restore()
        if sc['id'] != 'title': brand(cr)
        # scene fade in/out
        fa = min(1, t/0.35, (D - t)/0.35)
        if fa < 1: cr.set_source_rgba(0.04, 0.07, 0.11, 1 - max(0, fa)); cr.paint()
        captions(cr, sc['start'] + t)
        surf.flush(); ff.stdin.write(bytes(surf.get_data()))
    ff.stdin.close(); ff.wait()

def still(idx, t, out):
    sc = TL[idx]; D = sc['end'] - sc['start']; s = S(sc)
    surf = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H); cr = cairo.Context(surf)
    cr.save(); FUN[sc['id']](cr, t, D, s); cr.restore(); brand(cr); captions(cr, sc['start'] + t)
    surf.write_to_png(out)

if __name__ == '__main__':
    if sys.argv[1] == 'still':
        for i, sc in enumerate(TL):
            D = sc['end'] - sc['start']
            still(i, D*0.85, os.path.join(WORK, 'stills', f'{i:02d}-{sc["id"]}.png'))
    else:
        for i in map(int, sys.argv[2:]):
            render_scene(i, os.path.join(WORK, 'seg', f'{i:02d}.mp4'))
