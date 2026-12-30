"""
2048  -  slide numbered tiles and merge them to reach 2048 (pygame)

  ARROWS / WASD   slide all tiles
  R               restart
  ESC             quit
"""
import math
import os
import random

import pygame

pygame.init()

# =========================================================
# SETTINGS
# =========================================================
N = 4                    # board is N x N
SLIDE_T = 0.12           # seconds a slide takes
POP_T = 0.18             # merge / spawn pop duration
FPS = 60
SCORE_FILE = "game2048_highscore.txt"

info = pygame.display.Info()
WIDTH, HEIGHT = info.current_w, info.current_h
screen = pygame.display.set_mode((WIDTH, HEIGHT), pygame.FULLSCREEN)
pygame.display.set_caption("2048")
pygame.mouse.set_visible(False)
clock = pygame.time.Clock()

UI = max(0.75, min(1.4, HEIGHT / 1080))


def S(v):
    return int(v * UI)


# =========================================================
# COLORS / FONTS
# =========================================================
WHITE = (255, 255, 255)
GOLD = (255, 214, 60)
RED_C = (225, 55, 55)
BLUE = (90, 165, 255)
ORANGE = (255, 175, 45)
SOFT = (210, 225, 235)
BOARD_BG = (62, 70, 92)
CELL_BG = (82, 92, 118)

TILE_COLORS = {
    2: (238, 228, 218), 4: (237, 224, 200), 8: (242, 177, 121), 16: (245, 149, 99),
    32: (246, 124, 95), 64: (246, 94, 59), 128: (237, 207, 114), 256: (237, 204, 97),
    512: (237, 200, 80), 1024: (237, 197, 63), 2048: (255, 210, 40),
}

FONT_NAMES = "segoeui,helveticaneue,dejavusans,arial"
_font_cache = {}


def font(size, bold=True):
    key = (size, bold)
    if key not in _font_cache:
        _font_cache[key] = pygame.font.SysFont(FONT_NAMES, max(8, int(size)), bold=bold)
    return _font_cache[key]


F_TITLE = font(S(130))
F_BANNER = font(S(80))
F_XL = font(S(46))
F_L = font(S(30))
F_M = font(S(22))
F_S = font(S(16))


# =========================================================
# HELPERS
# =========================================================
def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def lerp(a, b, t):
    return a + (b - a) * t


def lerp_color(a, b, t):
    t = clamp(t, 0.0, 1.0)
    return (int(a[0] + (b[0] - a[0]) * t), int(a[1] + (b[1] - a[1]) * t), int(a[2] + (b[2] - a[2]) * t))


def lighten(c, amt):
    return lerp_color(c, (255, 255, 255), amt)


def darken(c, amt):
    return lerp_color(c, (0, 0, 0), amt)


def ease_out_cubic(x):
    return 1 - (1 - x) ** 3


def ease_out_back(x):
    c1 = 1.70158
    c3 = c1 + 1
    return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2


def load_best():
    try:
        with open(SCORE_FILE, "r") as f:
            d = f.read().strip()
            if d.isdigit():
                return int(d)
    except OSError:
        pass
    return 0


def save_best(v):
    try:
        with open(SCORE_FILE, "w") as f:
            f.write(str(v))
    except OSError:
        pass


def draw_text(surf, msg, fnt, color, pos, anchor="topleft", shadow=True, alpha=255):
    img = fnt.render(msg, True, color)
    if alpha < 255:
        img.set_alpha(alpha)
    rect = img.get_rect(**{anchor: pos})
    if shadow:
        sh = fnt.render(msg, True, (0, 0, 0))
        sh.set_alpha(min(alpha, 120))
        surf.blit(sh, rect.move(2, 2))
    surf.blit(img, rect)
    return rect


def panel(surf, rect, alpha=150, radius=16, border=(255, 255, 255, 40)):
    s = pygame.Surface(rect.size, pygame.SRCALPHA)
    pygame.draw.rect(s, (10, 16, 30, alpha), s.get_rect(), border_radius=radius)
    if border:
        pygame.draw.rect(s, border, s.get_rect(), 2, border_radius=radius)
    surf.blit(s, rect.topleft)


def key_chip(surf, key, x, y):
    w = S(26) + (len(key) - 1) * S(11)
    r = pygame.Rect(x, y, w, S(26))
    pygame.draw.rect(surf, (235, 240, 235), r, border_radius=6)
    pygame.draw.rect(surf, (140, 150, 140), (r.x, r.bottom - 4, r.w, 4), border_radius=3)
    draw_text(surf, key, F_S, (30, 40, 30), (r.centerx, r.centery - 1), "center", shadow=False)
    return r


def tile_color(v):
    if v in TILE_COLORS:
        return TILE_COLORS[v]
    return (60, 58, 50)


# =========================================================
# BACKGROUND
# =========================================================
def make_background():
    bg = pygame.Surface((WIDTH, HEIGHT))
    top, bot = (28, 36, 64), (14, 18, 34)
    for y in range(HEIGHT):
        bg.fill(lerp_color(top, bot, y / HEIGHT), (0, y, WIDTH, 1))
    rng = random.Random(3)
    for _ in range(26):                                   # soft faint numbers
        v = rng.choice([2, 4, 8, 16, 32, 64, 128, 256, 512, 1024, 2048])
        img = font(S(rng.randint(60, 150))).render(str(v), True, (255, 255, 255))
        img.set_alpha(rng.randint(6, 14))
        img = pygame.transform.rotate(img, rng.randint(-25, 25))
        bg.blit(img, (rng.randrange(-50, WIDTH), rng.randrange(-50, HEIGHT)))
    return bg


BACKGROUND = make_background()


# =========================================================
# GAME LOGIC
# =========================================================
DIRS = {"LEFT": (0, -1), "RIGHT": (0, 1), "UP": (-1, 0), "DOWN": (1, 0)}


def lines_for(direction):
    """Lists of cells ordered from the leading edge (where tiles pile up)."""
    out = []
    for i in range(N):
        if direction == "LEFT":
            out.append([(i, c) for c in range(N)])
        elif direction == "RIGHT":
            out.append([(i, c) for c in range(N - 1, -1, -1)])
        elif direction == "UP":
            out.append([(r, i) for r in range(N)])
        else:
            out.append([(r, i) for r in range(N - 1, -1, -1)])
    return out


def compute_move(grid, direction):
    new = [[0] * N for _ in range(N)]
    moves, merged, gained, changed = [], set(), 0, False
    for line in lines_for(direction):
        out = []                                          # [value, merged?, [source cells]]
        for (r, c) in line:
            v = grid[r][c]
            if not v:
                continue
            if out and out[-1][0] == v and not out[-1][1]:
                out[-1][0] = v * 2
                out[-1][1] = True
                out[-1][2].append((r, c))
                gained += v * 2
            else:
                out.append([v, False, [(r, c)]])
        for i, (v, m, srcs) in enumerate(out):
            dest = line[i]
            new[dest[0]][dest[1]] = v
            if m:
                merged.add(dest)
            for s in srcs:
                moves.append((grid[s[0]][s[1]], s, dest))
                if s != dest:
                    changed = True
    return new, moves, merged, gained, changed


def can_move(grid):
    for r in range(N):
        for c in range(N):
            if grid[r][c] == 0:
                return True
            if c + 1 < N and grid[r][c] == grid[r][c + 1]:
                return True
            if r + 1 < N and grid[r][c] == grid[r + 1][c]:
                return True
    return False


# =========================================================
# GAME
# =========================================================
class Game:
    def __init__(self):
        self.best = load_best()
        self.reset()

    def reset(self):
        self.grid = [[0] * N for _ in range(N)]
        self.score = 0
        self.moves_made = 0
        self.anim_moves = []
        self.anim_t = 1.0
        self.pending = None
        self.queued = None
        self.pops = {}                                    # (r,c) -> age (merge/spawn bounce)
        self.spawns = {}
        self.particles = []
        self.texts = []
        self.t = 0.0
        self.shake = 0.0
        self.won = False
        self.keep_going = False
        self.over = False
        self.over_t = 0.0
        self.win_t = 0.0
        self.record_beaten = False
        self.spawn_tile()
        self.spawn_tile()
        self.spawns.clear()

    # ---------- geometry ----------
    def layout(self):
        size = int(min(HEIGHT * 0.74, WIDTH * 0.46))
        gap = max(6, int(size * 0.026))
        cell = (size - gap * (N + 1)) / N
        x0 = WIDTH // 2 - size // 2
        y0 = HEIGHT // 2 - size // 2 + S(34)
        return x0, y0, size, gap, cell

    def cell_pos(self, r, c):
        x0, y0, size, gap, cell = self.layout()
        return x0 + gap + c * (cell + gap), y0 + gap + r * (cell + gap)

    # ---------- actions ----------
    def spawn_tile(self):
        empty = [(r, c) for r in range(N) for c in range(N) if self.grid[r][c] == 0]
        if not empty:
            return
        r, c = random.choice(empty)
        self.grid[r][c] = 4 if random.random() < 0.1 else 2
        self.spawns[(r, c)] = 0.0

    @property
    def busy(self):
        return self.anim_t < 1.0

    def try_move(self, direction):
        if self.over or (self.won and not self.keep_going):
            return
        if self.busy:
            self.queued = direction
            return
        new, moves, merged, gained, changed = compute_move(self.grid, direction)
        if not changed:
            self.shake = 6
            return
        self.anim_moves = moves
        self.pending = (new, merged, gained)
        self.anim_t = 0.0
        self.moves_made += 1

    def finish_move(self):
        new, merged, gained, = self.pending
        self.grid = new
        self.pending = None
        self.anim_moves = []
        self.anim_t = 1.0
        self.score += gained
        for cell in merged:
            self.pops[cell] = 0.0
            r, c = cell
            x, y = self.cell_pos(r, c)
            cx, cy = x + self.layout()[4] / 2, y + self.layout()[4] / 2
            col = tile_color(self.grid[r][c])
            for _ in range(10):
                a = random.uniform(0, math.tau)
                v = random.uniform(80, 260)
                self.particles.append([cx, cy, math.cos(a) * v, math.sin(a) * v, random.uniform(0.3, 0.7), 0.0,
                                       lighten(col, random.uniform(0, 0.4)), random.uniform(3, 6)])
            if self.grid[r][c] >= 128:
                self.shake = max(self.shake, 4)
        if gained:
            self.texts.append([WIDTH // 2, self.layout()[1] - S(10), f"+{gained}", GOLD, 0.0, 0.9])
        if self.score > self.best:
            self.best = self.score
            self.record_beaten = True
            save_best(self.best)
        self.spawn_tile()
        if not self.won and any(v >= 2048 for row in self.grid for v in row):
            self.won = True
            self.win_t = 0.0
        if not can_move(self.grid):
            self.over = True
            self.over_t = 0.0
        if self.queued and not self.over and not (self.won and not self.keep_going):
            d, self.queued = self.queued, None
            self.try_move(d)
        self.queued = None

    # ---------- update ----------
    def update(self, dt):
        self.t += dt
        self.shake = max(0.0, self.shake - dt * 30)
        if self.busy:
            self.anim_t = min(1.0, self.anim_t + dt / SLIDE_T)
            if self.anim_t >= 1.0:
                self.finish_move()
        for d in (self.pops, self.spawns):
            for k in list(d):
                d[k] += dt
                if d[k] > POP_T:
                    del d[k]
        if self.over:
            self.over_t += dt
        if self.won and not self.keep_going:
            self.win_t += dt
        for p in self.particles:
            p[1] += p[3] * dt + 0
            p[0] += p[2] * dt
            p[3] += 500 * dt
            p[2] *= max(0.0, 1 - 2 * dt)
            p[5] += dt
        self.particles = [p for p in self.particles if p[5] < p[4]]
        for tx in self.texts:
            tx[4] += dt
        self.texts = [tx for tx in self.texts if tx[4] < tx[5]]

    # ---------- drawing ----------
    def draw_tile(self, surf, x, y, size, value, scale=1.0):
        if scale <= 0.02:
            return
        s = size * scale
        r = pygame.Rect(0, 0, s, s)
        r.center = (x + size / 2, y + size / 2)
        col = tile_color(value)
        rad = max(4, int(size * 0.1))
        if value >= 128:                                  # glow for big tiles
            g = pygame.Surface((int(s * 1.5), int(s * 1.5)), pygame.SRCALPHA)
            pygame.draw.rect(g, (*col, int(40 + min(value, 2048) / 2048 * 70)), g.get_rect(), border_radius=rad + 8)
            surf.blit(g, g.get_rect(center=r.center))
        pygame.draw.rect(surf, darken(col, 0.35), r.move(0, max(2, int(s * 0.04))), border_radius=rad)
        pygame.draw.rect(surf, col, r, border_radius=rad)
        pygame.draw.rect(surf, lighten(col, 0.25), (r.x + 3, r.y + 3, r.w - 6, max(2, r.h // 10)), border_radius=rad)
        digits = len(str(value))
        fs = size * (0.46 if digits <= 2 else 0.38 if digits == 3 else 0.3 if digits == 4 else 0.24) * scale
        txt = (119, 110, 101) if value <= 4 else WHITE
        draw_text(surf, str(value), font(fs), txt, r.center, "center", shadow=value > 4)

    def draw(self, surf):
        surf.blit(BACKGROUND, (0, 0))
        x0, y0, size, gap, cell = self.layout()
        ox = oy = 0
        if self.shake > 0.5:
            ox = random.randint(-int(self.shake), int(self.shake))
            oy = random.randint(-int(self.shake), int(self.shake))

        # board
        shadow = pygame.Rect(x0 + ox, y0 + oy + S(8), size, size)
        pygame.draw.rect(surf, (6, 8, 16), shadow, border_radius=S(22))
        pygame.draw.rect(surf, BOARD_BG, (x0 + ox, y0 + oy, size, size), border_radius=S(22))
        for r in range(N):
            for c in range(N):
                px, py = self.cell_pos(r, c)
                pygame.draw.rect(surf, CELL_BG, (px + ox, py + oy, cell, cell), border_radius=max(4, int(cell * 0.1)))

        # tiles
        if self.busy:
            e = ease_out_cubic(self.anim_t)
            for v, (r0, c0), (r1, c1) in self.anim_moves:
                ax, ay = self.cell_pos(r0, c0)
                bx, by = self.cell_pos(r1, c1)
                self.draw_tile(surf, lerp(ax, bx, e) + ox, lerp(ay, by, e) + oy, cell, v)
        else:
            for r in range(N):
                for c in range(N):
                    v = self.grid[r][c]
                    if not v:
                        continue
                    px, py = self.cell_pos(r, c)
                    sc = 1.0
                    if (r, c) in self.spawns:
                        sc = ease_out_back(clamp(self.spawns[(r, c)] / POP_T, 0, 1))
                    elif (r, c) in self.pops:
                        p = self.pops[(r, c)] / POP_T
                        sc = 1 + 0.18 * math.sin(p * math.pi)
                    self.draw_tile(surf, px + ox, py + oy, cell, v, sc)

        for x, y, vx, vy, life, age, col, sz in self.particles:
            rad = sz * (1 - age / life)
            if rad >= 0.8:
                pygame.draw.circle(surf, col, (int(x + ox), int(y + oy)), int(rad + 0.5))
        for x, y, msg, col, age, mx in self.texts:
            p = age / mx
            draw_text(surf, msg, F_L, col, (x, y - p * S(50)), "center", alpha=int(255 * (1 - p) ** 0.6))

        self.draw_ui(surf, x0, y0, size)

    def draw_ui(self, surf, x0, y0, size):
        # title
        draw_text(surf, "2048", font(S(86)), GOLD, (x0, y0 - S(104)))
        draw_text(surf, "Join the tiles, reach 2048!", F_M, SOFT, (x0 + S(4), y0 - S(26)))

        # score panel (left)
        r = pygame.Rect(S(16), S(16), S(260), S(138))
        panel(surf, r)
        draw_text(surf, "SCORE", F_S, (160, 190, 220), (r.x + S(18), r.y + S(12)))
        draw_text(surf, str(self.score), F_XL, WHITE, (r.x + S(18), r.y + S(30)))
        draw_text(surf, "BEST", F_S, (255, 214, 120), (r.x + S(18), r.y + S(86)))
        draw_text(surf, str(self.best), F_L, GOLD, (r.x + S(18), r.y + S(102) - S(10)))
        draw_text(surf, f"MOVES {self.moves_made}", F_S, SOFT, (r.right - S(18), r.y + S(14)), "topright")
        top = max((v for row in self.grid for v in row), default=0)
        draw_text(surf, f"TOP {top}", F_S, tile_color(top), (r.right - S(18), r.y + S(100)), "topright")

        # key hints (right)
        items = [("ARROWS", "Slide"), ("R", "Restart"), ("ESC", "Quit")]
        hr = pygame.Rect(WIDTH - S(16) - S(280), S(16), S(280), S(20) + len(items) * S(36))
        panel(surf, hr)
        for i, (k, d) in enumerate(items):
            y = hr.y + S(12) + i * S(36)
            chip = key_chip(surf, k, hr.x + S(16), y)
            draw_text(surf, d, F_M, SOFT, (hr.x + S(150), y + S(1)))

        if self.won and not self.keep_going:
            self.draw_overlay(surf, "YOU WIN!", GOLD, f"You made the {2048} tile!",
                              "C  Keep going        R  New game", self.win_t)
        elif self.over:
            self.draw_overlay(surf, "GAME OVER", RED_C, f"Score  {self.score}",
                              "R  Restart        ESC  Quit", self.over_t, best=True)

    def draw_overlay(self, surf, title, col, sub, hint, t, best=False):
        d = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        d.fill((0, 0, 0, int(min(170, t * 300))))
        surf.blit(d, (0, 0))
        p = ease_out_back(clamp(t / 0.5, 0, 1))
        w, h = int(S(600) * p), int(S(330) * p)
        if w < 20:
            return
        pr = pygame.Rect(0, 0, w, h)
        pr.center = (WIDTH // 2, HEIGHT // 2)
        panel(surf, pr, 225, border=(*col, 170))
        if t < 0.45:
            return
        cx, cy = WIDTH // 2, HEIGHT // 2
        draw_text(surf, title, F_BANNER, col, (cx, cy - S(95)), "center")
        draw_text(surf, sub, F_XL, WHITE, (cx, cy - S(10)), "center")
        if best:
            draw_text(surf, f"Best  {self.best}", F_L, GOLD, (cx, cy + S(40)), "center")
            if self.record_beaten:
                pulse = int(190 + 65 * math.sin(t * 8))
                draw_text(surf, "NEW RECORD!", F_M, (255, 240, 130), (cx, cy + S(80)), "center", alpha=pulse)
        draw_text(surf, hint, F_M, SOFT, (cx, cy + S(122)), "center")


# =========================================================
# MENU
# =========================================================
def draw_menu(surf, t, best):
    surf.blit(BACKGROUND, (0, 0))
    # floating tiles
    vals = [2, 4, 8, 16, 32, 64, 128, 256, 512, 1024, 2048]
    ts = S(84)
    for i, v in enumerate(vals):
        x = (i * 211 + 60) % (WIDTH - ts)
        y = HEIGHT * 0.5 + math.sin(t * 1.1 + i * 0.9) * HEIGHT * 0.38
        g = Game.__new__(Game)
        s = pygame.Surface((ts + 20, ts + 20), pygame.SRCALPHA)
        Game.draw_tile(g, s, 10, 10, ts, v)
        s.set_alpha(70)
        surf.blit(s, (x, y))

    base = int(HEIGHT * 0.2)
    word = "2048"
    widths = [F_TITLE.size(ch)[0] for ch in word]
    x = WIDTH // 2 - sum(widths) // 2
    for i, ch in enumerate(word):
        y = base + math.sin(t * 2.5 + i * 0.6) * S(10)
        col = lerp_color((246, 150, 100), (255, 226, 110), (math.sin(t * 2 + i) + 1) / 2)
        draw_text(surf, ch, F_TITLE, col, (x, y))
        x += widths[i]
    draw_text(surf, "Slide the tiles. Merge the numbers. Reach 2048.", F_L, SOFT,
              (WIDTH // 2, base + S(160)), "center")

    pr = pygame.Rect(WIDTH // 2 - S(260), int(HEIGHT * 0.5) - S(10), S(520), S(210))
    panel(surf, pr, 170)
    rows = [("ARROWS", "Slide all tiles"), ("R", "Restart"), ("ESC", "Quit")]
    for i, (k, d) in enumerate(rows):
        y = pr.y + S(20) + i * S(44)
        key_chip(surf, k, pr.x + S(28), y)
        draw_text(surf, d, F_M, WHITE, (pr.x + S(190), y + S(1)))

    a = int(170 + 85 * math.sin(t * 4))
    draw_text(surf, "Press  SPACE  to start", F_L, WHITE, (WIDTH // 2, HEIGHT - S(120)), "center", alpha=a)
    draw_text(surf, f"Best score: {best}", F_M, GOLD, (WIDTH // 2, HEIGHT - S(60)), "center")


# =========================================================
# MAIN
# =========================================================
KEYMAP = {
    pygame.K_LEFT: "LEFT", pygame.K_RIGHT: "RIGHT", pygame.K_UP: "UP", pygame.K_DOWN: "DOWN",
    pygame.K_a: "LEFT", pygame.K_d: "RIGHT", pygame.K_w: "UP", pygame.K_s: "DOWN",
}


def quit_game():
    pygame.quit()
    raise SystemExit


def main():
    game = Game()
    state = "MENU"
    menu_t = 0.0

    while True:
        dt = min(clock.tick(FPS) / 1000.0, 0.05)

        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                quit_game()
            if e.type != pygame.KEYDOWN:
                continue
            k = e.key
            if state == "MENU":
                if k in (pygame.K_SPACE, pygame.K_RETURN, pygame.K_KP_ENTER):
                    game.reset()
                    state = "PLAY"
                elif k == pygame.K_ESCAPE:
                    quit_game()
            else:
                if k == pygame.K_ESCAPE:
                    quit_game()
                elif k == pygame.K_r:
                    game.reset()
                elif k == pygame.K_c and game.won and not game.keep_going:
                    game.keep_going = True
                elif k in KEYMAP:
                    game.try_move(KEYMAP[k])

        if state == "MENU":
            menu_t += dt
            draw_menu(screen, menu_t, game.best)
        else:
            game.update(dt)
            game.draw(screen)

        pygame.display.flip()


if __name__ == "__main__":
    main()