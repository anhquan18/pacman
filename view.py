"""描画。重い絵（迷路・キャラクター・光）は先に作っておき、毎コマは貼るだけにする。"""
import math

import pygame

import map as maze
from parameter import (COMBO_STEP, COMBO_WINDOW, DASH_COST, DIRECTIONS, DYING_TIME, LEFT,
                       MAX_MULTIPLIER, RIGHT, UP, black, fruit, game_max_col, game_max_row,
                       ghost_colors, maze_px, panel_px, theme, wall_size, white, win_height,
                       win_width, yellow)

ADD = pygame.BLEND_RGB_ADD
S = 4                       # この倍率で大きく描いて縮め、輪郭をなめらかにする
GLOW_LEVELS = 6             # 曲の拍で迷路が明滅する段階数
HALF = wall_size // 2
ROLE_ORDER = ('chaser', 'ambusher', 'flanker', 'drifter')
JP_FONTS = ('notosanscjkjp', 'notosansjp', 'ipaexgothic', 'ipagothic', 'takaogothic', 'vlgothic',
            'yugothic', 'yugothicui', 'meiryo', 'msgothic', 'hiraginosans', 'hiraginokakugothicpro')
GAUGE_COLOR = (90, 230, 255)
SCENE_COLOR = {'normal': (120, 200, 255), 'tension': (255, 70, 80), 'climax': (255, 170, 60),
               'fever': (255, 110, 220), 'power': (110, 255, 190), 'title': (160, 140, 255)}


def mix(a, b, t):
    return tuple(int(x + (y - x) * t) for x, y in zip(a, b))


def scale(color, k):
    return tuple(max(0, min(255, int(c * k))) for c in color)


def center(pos):
    return pos[0] * wall_size + HALF, pos[1] * wall_size + HALF


def open_window(fullscreen=False):
    size = (win_width, win_height)
    flags = pygame.SCALED | (pygame.FULLSCREEN if fullscreen else pygame.RESIZABLE)
    try:
        return pygame.display.set_mode(size, flags, vsync=1)
    except pygame.error:                    # 拡大表示や垂直同期が使えない環境
        return pygame.display.set_mode(size)


class View(object):
    def __init__(self, screen):
        self.board = pygame.Surface((maze_px, maze_px)).convert()
        self._fonts, self._texts, self._glows = {}, {}, {}
        found = [pygame.font.match_font(n, bold=True) or pygame.font.match_font(n) for n in JP_FONTS]
        found = [f for f in found if f]
        self.japanese = bool(found)
        self.font_file = found[0] if found else None
        self.pac = self._pacman_frames()
        self.ghosts = self._ghost_frames()
        self.fruits = {}
        self.mazes = {}
        self._building = (None, iter(()))
        self.edges = self._edge_shades()
        self.dim = pygame.Surface((win_width, win_height), pygame.SRCALPHA)
        self.dim.fill((4, 4, 14, 178))
        self.danger = 0.0
        self.set_screen(screen)

    def set_screen(self, screen):
        self.screen = screen

    def tr(self, japanese, english):
        """日本語の字形が無い環境では英語で出す。"""
        return japanese if self.japanese else english

    # ---- 文字 ----
    def text(self, string, size, color):
        k = (string, size, color)
        if k not in self._texts:
            if len(self._texts) > 400:
                self._texts.clear()
            if size not in self._fonts:
                self._fonts[size] = pygame.font.Font(self.font_file, size)
            self._texts[k] = self._fonts[size].render(string, True, color).convert_alpha()
        return self._texts[k]

    def write(self, target, string, size, color, pos, anchor='topleft'):
        surface = self.text(string, size, color)
        rect = surface.get_rect(**{anchor: pos})
        target.blit(surface, rect)
        return rect

    # ---- 光 ----
    def glow(self, color, radius):
        """中心ほど明るい丸い光。加算で重ねて使う。"""
        k = (color, radius)
        if k not in self._glows:
            if len(self._glows) > 1500:
                self._glows.clear()
            s = pygame.Surface((radius * 2, radius * 2))
            for r in range(radius, 0, -1):
                pygame.draw.circle(s, scale(color, (1 - r / float(radius + 1)) ** 2), (radius, radius), r)
            self._glows[k] = s.convert()
        return self._glows[k]

    def shine(self, target, color, pos, radius, strength=1.0):
        level = int(max(0, min(1, strength)) * 8)
        if level:
            target.blit(self.glow(scale(color, level / 8.0), radius),
                        (pos[0] - radius, pos[1] - radius), None, ADD)

    # ---- 先に作っておく絵 ----
    def _smooth(self, size, draw):
        big = pygame.Surface((size * S, size * S), pygame.SRCALPHA)
        draw(big)
        return pygame.transform.smoothscale(big, (size, size)).convert_alpha()

    def _pacman_frames(self):
        frames = {}
        for d in DIRECTIONS:
            facing = math.atan2(d[1], d[0])
            for i in range(9):
                half = math.radians(i * 7)

                def draw(big, half=half, facing=facing):
                    c, r = 20 * S, 17 * S
                    pygame.draw.circle(big, yellow, (c, c), r)
                    pygame.draw.circle(big, (255, 244, 150), (c - 4 * S, c - 6 * S), 6 * S)
                    pygame.draw.circle(big, yellow, (c - 3 * S, c - 4 * S), 7 * S)
                    if half > 0:
                        points = [(c - math.cos(facing) * 2 * S, c - math.sin(facing) * 2 * S)]
                        for k in range(-6, 7):
                            a = facing + half * k / 6.0
                            points.append((c + math.cos(a) * r * 1.5, c + math.sin(a) * r * 1.5))
                        pygame.draw.polygon(big, (0, 0, 0, 0), points)
                frames[(d, i)] = self._smooth(40, draw)
        return frames

    def _ghost_frames(self):
        looks = {role: (color, 'eyes') for role, color in ghost_colors.items()}
        looks.update(scared=((44, 70, 255), 'scared'), blink=((236, 240, 255), 'blink'),
                     stunned=((112, 116, 140), 'stunned'), eyes=(None, 'eyes'))
        frames = {}
        for name, (color, face) in looks.items():
            for d in DIRECTIONS:
                for wave in range(2):
                    def draw(big, color=color, face=face, d=d, wave=wave):
                        self._draw_ghost(big, color, face, d, wave)
                    frames[(name, d, wave)] = self._smooth(40, draw)
        return frames

    @staticmethod
    def _draw_ghost(big, color, face, d, wave):
        def box(x, y, w, h):
            return pygame.Rect(int(x * S), int(y * S), int(w * S), int(h * S))
        if color:
            pygame.draw.circle(big, color, (20 * S, 19 * S), 16 * S)
            pygame.draw.rect(big, color, box(4, 19, 32, 13))
            feet = 4 if wave else 3
            width = 32.0 / feet
            for i in range(feet):
                pygame.draw.ellipse(big, color, box(4 + i * width, 27, width, 10))
            pygame.draw.circle(big, mix(color, white, 0.35), (14 * S, 11 * S), 4 * S)
        if face == 'eyes':
            for x in (13, 27):
                pygame.draw.ellipse(big, white, box(x - 5 + d[0] * 1.5, 12 + d[1] * 1.5, 10, 12))
                pygame.draw.circle(big, (30, 40, 140), (int((x + d[0] * 4) * S), int((18 + d[1] * 5) * S)),
                                   int(3.2 * S))
        elif face == 'stunned':
            for x in (13, 27):
                for sign in (-1, 1):
                    pygame.draw.line(big, white, ((x - 4) * S, (18 - 4 * sign) * S),
                                     ((x + 4) * S, (18 + 4 * sign) * S), 2 * S)
        else:
            ink = (255, 210, 190) if face == 'scared' else (230, 40, 50)
            for x in (14, 26):
                pygame.draw.circle(big, ink, (x * S, 17 * S), int(2.6 * S))
            points = [((9 + i * 3.7) * S, (27 if i % 2 else 24) * S) for i in range(7)]
            pygame.draw.lines(big, ink, False, points, 2 * S)

    def fruit_image(self, kind):
        if kind not in self.fruits:
            self.fruits[kind] = self._smooth(40, lambda big: self._draw_fruit(big, kind))
        return self.fruits[kind]

    @staticmethod
    def _draw_fruit(big, kind):
        def ball(color, x, y, r):
            pygame.draw.circle(big, color, (int(x * S), int(y * S)), int(r * S))
            pygame.draw.circle(big, mix(color, white, 0.6), (int((x - r * .35) * S), int((y - r * .4) * S)),
                               int(r * S * 0.22))

        def leaf(x, y):
            pygame.draw.ellipse(big, (70, 210, 90), (int(x * S), int(y * S), 11 * S, 6 * S))
        if kind == 'cherry':
            for x in (13, 26):
                pygame.draw.line(big, (120, 190, 80), (x * S, 25 * S), (24 * S, 7 * S), 2 * S)
            ball((240, 40, 60), 13, 27, 8)
            ball((240, 40, 60), 27, 28, 8)
        elif kind == 'strawberry':
            pygame.draw.polygon(big, (250, 50, 80), [(7 * S, 15 * S), (33 * S, 15 * S), (20 * S, 36 * S)])
            pygame.draw.circle(big, (250, 50, 80), (13 * S, 16 * S), 7 * S)
            pygame.draw.circle(big, (250, 50, 80), (27 * S, 16 * S), 7 * S)
            for x, y in ((13, 18), (20, 17), (27, 18), (17, 24), (24, 24), (20, 30)):
                pygame.draw.circle(big, (255, 235, 150), (x * S, y * S), S)
            leaf(9, 7)
            leaf(20, 7)
        elif kind == 'melon':
            ball((90, 200, 100), 20, 22, 14)
            for x in (13, 20, 27):
                pygame.draw.line(big, (190, 245, 170), (x * S, 11 * S), (x * S, 33 * S), S)
            pygame.draw.line(big, (120, 190, 80), (20 * S, 9 * S), (20 * S, 4 * S), 2 * S)
        elif kind == 'star':
            points = []
            for i in range(10):
                r = (17 if i % 2 == 0 else 7.5) * S
                a = -math.pi / 2 + i * math.pi / 5
                points.append((20 * S + math.cos(a) * r, 21 * S + math.sin(a) * r))
            pygame.draw.polygon(big, (255, 225, 80), points)
        else:
            ball((255, 150, 40) if kind == 'orange' else (235, 50, 50), 20, 23, 13)
            pygame.draw.line(big, (140, 100, 60), (20 * S, 12 * S), (21 * S, 5 * S), 2 * S)
            leaf(21, 5)

    # 迷路の絵は重いので、クリアの演出中などに少しずつ作っておく
    def maze_images(self, level, variant):
        """明るさを変えた迷路の絵。variant='hot' はパワー・フィーバー中の配色。"""
        if (theme(level), variant) not in self.mazes:
            self.prepare(level)
        return self.mazes[(theme(level), variant)]

    def prepare(self, level):
        """そのステージの絵を最後まで作り、ほかのステージの分を捨てる。"""
        while self.prepare_some(level):
            pass
        self.mazes = {k: v for k, v in self.mazes.items() if k[0] == theme(level)}

    def prepare_some(self, level):
        """1コマに収まる分だけ作る。まだ続きがあれば True。"""
        if self._building[0] != theme(level):
            self._building = (theme(level), self._build_mazes(theme(level)))
        if next(self._building[1], None):
            return True
        self._building = (None, iter(()))
        return False

    def _build_mazes(self, colors):
        wall, accent, ground = colors
        for variant, palette in (('cool', colors), ('hot', (accent, white, scale(ground, 1.9)))):
            if (colors, variant) not in self.mazes:
                images = []
                for _ in self._draw_maze(images, *palette):
                    yield True
                self.mazes[(colors, variant)] = images

    def _draw_maze(self, images, wall, accent, ground):
        k = 2
        size = maze_px * k
        line = pygame.Surface((size, size))
        segments = []
        for y in range(game_max_row):
            for x in range(game_max_col):
                if not maze.is_wall((x, y)):
                    continue
                segments.append(((x, y), (x, y)))
                for dx, dy in ((1, 0), (0, 1)):
                    if x + dx < game_max_col and y + dy < game_max_row and maze.is_wall((x + dx, y + dy)):
                        segments.append(((x, y), (x + dx, y + dy)))
        # 太い管 → 少し細い管で中を塗る、の順に描くと、つながった輪郭線だけが残る
        for width, color in ((24, wall), (18, scale(wall, 0.16))):
            for a, b in segments:
                (ax, ay), (bx, by) = center(a), center(b)
                box = pygame.Rect(ax * k, ay * k, (bx - ax) * k, (by - ay) * k)
                pygame.draw.rect(line, color, box.inflate(width * k, width * k), 0, width * k // 2)
            yield
        line = pygame.transform.smoothscale(line, (maze_px, maze_px))
        soft = pygame.transform.smoothscale(line, (maze_px // 6, maze_px // 6))
        soft = pygame.transform.smoothscale(soft, (maze_px, maze_px))
        yield

        base = pygame.Surface((maze_px, maze_px))
        base.fill(ground)
        for tile in maze.ALL_TILES:
            x, y = center(tile)
            pygame.draw.circle(base, mix(ground, wall, 0.12), (x, y), 1)
        dx, dy = center(maze.DOOR)
        for i in range(GLOW_LEVELS):
            image = base.copy()
            strength = int(120 + 135 * i / (GLOW_LEVELS - 1.0))
            halo = soft.copy()
            halo.fill((strength,) * 3, None, pygame.BLEND_RGB_MULT)
            image.blit(halo, (0, 0), None, ADD)
            image.blit(line, (0, 0), None, ADD)
            pygame.draw.rect(image, accent, (dx - HALF, dy - 3, wall_size, 6), 0, 3)
            images.append(image.convert())
            yield

    def _edge_shades(self):
        """危険が迫った時に画面の縁に出す赤い影。濃さ8段階。"""
        shades = []
        depth = 70
        for level in range(9):
            strip = pygame.Surface((maze_px, depth))
            for i in range(depth):
                k = (1 - i / float(depth)) ** 2 * level / 8.0
                pygame.draw.line(strip, (int(190 * k), int(14 * k), int(28 * k)), (0, i), (maze_px, i))
            top = strip.convert()
            side = pygame.transform.rotate(strip, 90).convert()
            shades.append((top, pygame.transform.flip(top, False, True),
                           side, pygame.transform.flip(side, True, False)))
        return shades

    # ---- 迷路の中 ----
    def draw_world(self, world, fx, scene, beat, clock, show_paths, dt):
        board = self.board
        hot = scene in ('power', 'fever')
        pulse = (1 - beat) ** 2
        images = self.maze_images(world.level, 'hot' if hot else 'cool')
        if world.state == 'clear':
            # クリアの点滅は毎秒2回までに抑える
            images = self.maze_images(world.level, 'hot' if int(world.state_timer * 4) % 2 else 'cool')
            pulse = 1.0
        board.blit(images[int(pulse * (GLOW_LEVELS - 1))], (0, 0))
        self._draw_dots(world, clock, pulse)
        if world.fruit_timer > 0 and (world.fruit_timer > 2 or int(clock * 6) % 2):
            x, y = center(maze.FRUIT_TILE)
            y += int(math.sin(clock * 5) * 3)
            self.shine(board, (255, 200, 120), (x, y), 34, 0.6)
            board.blit(self.fruit_image(fruit(world.level)[0]), (x - 20, y - 20))
        if show_paths:
            self._draw_paths(world)
        self._draw_trail(fx)
        if world.state != 'clear':
            for g in world.ghosts:
                self._draw_ghost_at(world, g, clock)
        self._draw_pacman(world, clock)
        self._draw_effects(fx)

        danger = 0.0
        if world.state == 'play' and scene in ('tension', 'climax', 'normal'):
            danger = max(0.0, min(1.0, (7 - world.threat) / 5.0))
        self.danger += (danger - self.danger) * min(1.0, dt * 6)
        level = int(self.danger * (0.6 + 0.4 * pulse) * 8)
        if level:
            top, bottom, left, right = self.edges[level]
            for image, pos in ((top, (0, 0)), (bottom, (0, maze_px - 70)),
                               (left, (0, 0)), (right, (maze_px - 70, 0))):
                board.blit(image, pos, None, ADD)

        if world.state == 'ready':
            self._draw_banner('STAGE %d' % world.level, theme(world.level)[1], 1.0, 300)
            if world.state_timer < 1.2:
                self._draw_banner('READY!', yellow, 1.0, 500)
        if fx.banner:
            word, color, left_time, total = fx.banner
            self._draw_banner(word, color, min(1.0, (total - left_time) / 0.12), 260,
                              min(1.0, left_time / 0.3))
        offset = fx.offset()
        if offset != (0, 0):
            self.screen.fill(black, (0, 0, maze_px, maze_px))
        self.screen.set_clip((0, 0, maze_px, maze_px))
        self.screen.blit(board, offset)
        self.screen.set_clip(None)

    def _draw_banner(self, word, color, grow, y, alpha=1.0):
        image = self.text(word, 64, color)
        shade = self.text(word, 64, (0, 0, 0))
        if grow < 1:
            k = 1.8 - 0.8 * grow
            size = (int(image.get_width() * k), int(image.get_height() * k))
            image = pygame.transform.smoothscale(image, size)
        rect = image.get_rect(center=(maze_px // 2, y))
        if alpha < 1:
            image = image.copy()
            image.set_alpha(int(alpha * 255))
        elif grow >= 1:
            for d in ((-3, 0), (3, 0), (0, -3), (0, 3), (3, 4)):
                self.board.blit(shade, rect.move(d))
        self.board.blit(image, rect)

    def _draw_dots(self, world, clock, pulse):
        color = mix(theme(world.level)[1], white, 0.45)
        small = self._dot_image(color)
        half = small.get_width() // 2
        self.board.blits([(small, (x * wall_size + HALF - half, y * wall_size + HALF - half))
                          for x, y in world.dots if (x, y) not in maze.POWER_DOTS], False)
        for tile in maze.POWER_DOTS:
            if tile in world.dots:
                pos = center(tile)
                self.shine(self.board, color, pos, 34, 0.45 + 0.55 * pulse)
                pygame.draw.circle(self.board, white, pos, int(8 + 3 * pulse))

    def _dot_image(self, color):
        k = ('dot', color)
        if k not in self._glows:
            def draw(big):
                pygame.draw.circle(big, color + (60,), (8 * S, 8 * S), 6 * S)
                pygame.draw.circle(big, color, (8 * S, 8 * S), int(3.6 * S))
            self._glows[k] = self._smooth(16, draw)
        return self._glows[k]

    def _each_side(self, x, y):
        """トンネルの端にいる時は反対側にも描く。"""
        yield x, y
        if x < HALF:
            yield x + maze_px, y
        elif x > maze_px - HALF:
            yield x - maze_px, y
        if y < HALF:
            yield x, y + maze_px
        elif y > maze_px - HALF:
            yield x, y - maze_px

    def _draw_pacman(self, world, clock):
        pac = world.pacman
        x, y = center((pac.pos[0] + pac.slide[0], pac.pos[1] + pac.slide[1]))
        x, y = int(x), int(y)
        if world.state == 'gameover':
            return
        if world.state == 'dying':
            t = 1 - max(0.0, world.state_timer) / DYING_TIME
            if t < 0.25:
                image = self.pac[(pac.dir, 4)]
            else:
                k = max(0.0, 1 - (t - 0.25) / 0.5)
                if k <= 0.02:
                    return
                image = pygame.transform.rotozoom(self.pac[(UP, 8)], t * 720, k)
            for px, py in self._each_side(x, y):
                self.board.blit(image, image.get_rect(center=(px, py)))
            return
        mouth = 3
        if pac.moving and world.state == 'play':
            mouth = int(4 + 4 * math.sin(clock * (44 if world.dash_timer > 0 else 26)))
        dashing = world.dash_timer > 0
        for px, py in self._each_side(x, y):
            self.shine(self.board, GAUGE_COLOR if dashing else yellow, (px, py), 52 if dashing else 38,
                       1.0 if dashing else 0.45)
            self.board.blit(self.pac[(pac.dir, mouth)], (px - 20, py - 20))

    def _draw_ghost_at(self, world, g, clock):
        x, y = center(g.pos)
        if g.mode == 'house':
            y += math.sin(clock * 5 + x) * 4
        x, y = int(x), int(y)
        look, color = g.role, ghost_colors[g.role]
        if g.mode == 'eyes':
            look, color = 'eyes', None
        elif g.fright:
            ending = world.power_timer < 2.0 and int(world.power_timer * 5) % 2
            look = 'blink' if ending else 'scared'
            color = (60, 90, 255)
        elif g.stun > 0 and g.mode == 'hunt':
            look, color = 'stunned', None
            x += int(math.sin(clock * 60) * 2)
        image = self.ghosts[(look, g.dir, int(clock * 7) % 2)]
        for px, py in self._each_side(x, y):
            if color:
                self.shine(self.board, color, (px, py), 38, 0.5)
            self.board.blit(image, (px - 20, py - 20))

    def _draw_paths(self, world):
        """A* が選んだ経路。重なっても見えるよう、役ごとに少しずらす。"""
        for i, g in enumerate(world.ghosts):
            if len(g.path) < 2 or g.mode not in ('hunt', 'leave', 'eyes'):
                continue
            shift = (i - 1.5) * 5
            color = ghost_colors[g.role]
            rest = g.path[g.path.index(g.tile):] if g.tile in g.path else g.path
            rest = [g.pos] + rest[1:]
            for a, b in zip(rest, rest[1:]):
                if abs(a[0] - b[0]) + abs(a[1] - b[1]) > 1.01:      # トンネルの継ぎ目
                    continue
                (ax, ay), (bx, by) = center(a), center(b)
                pygame.draw.line(self.board, color, (ax + shift, ay + shift), (bx + shift, by + shift), 3)
            x, y = center(rest[-1])
            pygame.draw.circle(self.board, color, (int(x + shift), int(y + shift)), 9, 3)

    def _draw_trail(self, fx):
        for x, y, left, total in fx.trail:
            self.shine(self.board, GAUGE_COLOR, (x, y), 30, 0.7 * left / total)

    def _draw_effects(self, fx):
        board = self.board
        sprites = []
        for x, y, _, _, left, total, color, size in fx.particles:
            level = int(8 * left / total) + 1
            radius = size + 3
            sprites.append((self.glow(scale(color, min(1.0, level / 6.0)), radius),
                            (int(x) - radius, int(y) - radius), None, ADD))
        board.blits(sprites, False)
        for x, y, left, total, color, radius in fx.rings:
            k = left / total
            pygame.draw.circle(board, scale(color, 0.4 + 0.6 * k), (int(x), int(y)),
                               max(2, int(radius * (1 - k * k))), max(1, int(6 * k)))
        for x, y, left, _, word, color, size in fx.popups:
            image = self.text(word, size, color)
            rect = image.get_rect(center=(int(x), int(y)))
            rect.clamp_ip(board.get_rect())
            if left < 0.3:
                image = image.copy()
                image.set_alpha(int(255 * left / 0.3))
            else:
                board.blit(self.text(word, size, black), rect.move(2, 2))
            board.blit(image, rect)

    # ---- 右の情報欄 ----
    def draw_panel(self, world, scene, beat, best, sound_mode, show_paths, clock):
        s, x, right = self.screen, maze_px + 24, win_width - 24
        width = right - x
        s.fill((9, 9, 20), (maze_px, 0, panel_px, win_height))
        accent = SCENE_COLOR.get(scene, theme(world.level)[1])
        pygame.draw.line(s, scale(accent, 0.5 + 0.5 * (1 - beat)), (maze_px + 1, 0), (maze_px + 1, win_height), 3)
        gray = (140, 146, 176)

        self.write(s, 'SCORE', 18, gray, (x, 20))
        self.write(s, '{:,}'.format(world.score), 46, white, (right, 36), 'topright')
        self.write(s, 'BEST', 16, gray, (x, 100))
        self.write(s, '{:,}'.format(max(best, world.score)), 22, yellow, (right, 95), 'topright')
        self.write(s, 'STAGE', 16, gray, (x, 136))
        self.write(s, str(world.level), 28, accent, (x + 64, 126))
        for i in range(min(world.lives, 6)):
            s.blit(self.pac[(RIGHT, 4)], (right - 38 - i * 32, 126))

        # コンボ
        y = 188
        m = world.multiplier
        color = GAUGE_COLOR if m < MAX_MULTIPLIER else SCENE_COLOR['fever']
        self.write(s, 'COMBO', 16, gray, (x, y))
        self.write(s, str(world.combo), 26, white, (x, y + 20))
        self.write(s, 'x%d' % m, 52, color if world.combo else (70, 74, 100), (right, y - 8), 'topright')
        self._bar(x, y + 62, width, 8, world.combo_timer / COMBO_WINDOW if world.combo else 0, color)
        for i in range(MAX_MULTIPLIER - 1):
            filled = max(0.0, min(1.0, (world.combo - i * COMBO_STEP) / float(COMBO_STEP)))
            part = (width - 12) // 4
            self._bar(x + i * (part + 4), y + 76, part, 6, filled, color)

        # ダッシュ
        y = 296
        ready = world.gauge >= DASH_COST
        self.write(s, self.tr('ダッシュ', 'DASH'), 18, gray, (x, y))
        note = self.tr('SPACE で発動', 'SPACE!') if ready else self.tr('ためている', 'charging')
        self.write(s, note, 16, GAUGE_COLOR if ready else (90, 94, 120), (right, y + 2), 'topright')
        part = (width - 6) // 2
        for i in range(2):
            filled = max(0.0, min(1.0, (world.gauge - i * DASH_COST) / DASH_COST))
            c = GAUGE_COLOR if filled < 1 else mix(GAUGE_COLOR, white, 0.5 + 0.5 * math.sin(clock * 8))
            self._bar(x + i * (part + 6), y + 30, part, 16, filled, c)

        # ゴースト
        y = 372
        names = {'chaser': self.tr('追跡', 'CHASER'), 'ambusher': self.tr('先回り', 'AMBUSHER'),
                 'flanker': self.tr('挟み撃ち', 'FLANKER'), 'drifter': self.tr('気まぐれ', 'DRIFTER')}
        self.write(s, self.tr('ゴースト', 'GHOSTS'), 18, gray, (x, y))
        for i, g in enumerate(world.ghosts):
            gy = y + 28 + i * 44
            s.blit(self.ghosts[(g.role, RIGHT, int(clock * 4) % 2)], (x - 4, gy))
            self.write(s, names[g.role], 20, ghost_colors[g.role], (x + 44, gy + 6))
            self.write(s, self._status(world, g), 15, gray, (right, gy + 10), 'topright')

        # 曲と操作
        y = 592
        labels = {'normal': self.tr('探索', 'EXPLORE'), 'tension': self.tr('緊張', 'DANGER'),
                  'climax': self.tr('追い込み', 'LAST SPURT'), 'fever': self.tr('フィーバー', 'FEVER'),
                  'power': self.tr('反撃', 'POWER')}
        label = labels.get(scene, '')
        if label:
            pygame.draw.circle(s, scale(accent, 0.35 + 0.65 * (1 - beat)), (x + 9, y + 14), 8)
            self.write(s, label, 24, accent, (x + 28, y - 3))
        if sound_mode != 'all':
            note = self.tr('曲なし', 'no music') if sound_mode == 'effects' else self.tr('無音', 'muted')
            self.write(s, note, 15, gray, (right, y + 5), 'topright')
        y = 652
        pygame.draw.line(s, (40, 42, 66), (x, y - 14), (right, y - 14))
        for k, what in (('←↑↓→', self.tr('移動（早押しOK）', 'move')),
                        ('SPACE', self.tr('ダッシュ・すり抜け', 'dash')),
                        ('A', self.tr('A* の経路を' + ('隠す' if show_paths else '見る'), 'A* paths')),
                        ('M', self.tr('音の切り替え', 'sound')),
                        ('P', self.tr('一時停止', 'pause')),
                        ('F11', self.tr('全画面', 'fullscreen'))):
            if not self.japanese and k[0] == '←':
                k = 'ARROWS'
            self.write(s, k, 15, white, (x, y))
            self.write(s, what, 15, gray, (x + 86, y))
            y += 27

    def _status(self, world, g):
        if g.mode == 'eyes':
            return self.tr('巣へ帰る', 'returning')
        if g.fright:
            return self.tr('逃げる', 'fleeing')
        if g.mode in ('house', 'leave'):
            return self.tr('準備中', 'waiting')
        if g.stun > 0:
            return self.tr('気絶', 'stunned')
        if world.phase == 'scatter' and not (g.role == 'chaser' and world.last_spurt):
            return self.tr('見回り', 'patrol')
        if g.role == 'drifter' and g.wander:
            return self.tr('散歩', 'wandering')
        return self.tr('狩り', 'hunting')

    def _bar(self, x, y, width, height, filled, color):
        pygame.draw.rect(self.screen, (30, 32, 52), (x, y, width, height), 0, height // 2)
        w = int(width * max(0.0, min(1.0, filled)))
        if w > 2:
            pygame.draw.rect(self.screen, color, (x, y, w, height), 0, height // 2)

    # ---- タイトルと重ねる画面 ----
    def _title_glow(self, word):
        """文字をぼかした光。拍に合わせる4段階の明るさ。"""
        if 'title' not in self._glows:
            image = self.text(word, 150, yellow)
            w, h = image.get_width() + 160, image.get_height() + 120
            flat = pygame.Surface((w, h))
            flat.blit(image, (80, 60))
            for k in (4, 10, 16):
                flat = pygame.transform.smoothscale(
                    pygame.transform.smoothscale(flat, (w // k, h // k)), (w, h))
            levels = []
            for i in range(4):
                copy = flat.copy()
                copy.fill((110 + 40 * i,) * 3, None, pygame.BLEND_RGB_MULT)
                levels.append(copy.convert())
            self._glows['title'] = levels
        return self._glows['title']

    def draw_title(self, scores, clock, beat):
        s = self.screen
        s.fill((7, 6, 20))
        cx = win_width // 2
        horizon = 640
        for i in range(-14, 15):                    # 遠近の付いた床
            pygame.draw.line(s, (40, 26, 92), (cx + i * 34, horizon), (cx + i * 190, win_height))
        for i in range(8):
            k = ((i + clock * 0.6) % 8) / 8.0
            y = horizon + int((win_height - horizon) * k * k)
            pygame.draw.line(s, scale((92, 58, 200), 0.3 + 0.7 * k), (0, y), (win_width, y))
        pygame.draw.line(s, (170, 110, 255), (0, horizon), (win_width, horizon), 2)

        word = 'PAC-MAN'
        halo = self._title_glow(word)[int((1 - beat) * 3.99)]
        s.blit(halo, halo.get_rect(center=(cx, 150)), None, ADD)
        self.write(s, word, 150, yellow, (cx, 150), 'center')
        self.write(s, 'ARRANGE  EDITION', 30, (120, 226, 255), (cx, 252), 'center')

        # 追いかけっこ。右へは追われ、左へは追い返す
        span = win_width + 500
        t = (clock * 230) % (span * 2)
        hunted = t < span
        px = int(t - 200) if hunted else int(win_width + 200 - (t - span))
        d = RIGHT if hunted else LEFT
        wave = int(clock * 7) % 2
        for i, role in enumerate(ROLE_ORDER):
            gx = px - 80 - i * 48 if hunted else px - 80 - i * 48
            look = role if hunted else 'scared'
            self.shine(s, ghost_colors[role] if hunted else (60, 90, 255), (gx, 334), 38, 0.5)
            s.blit(self.ghosts[(look, d, wave)], (gx - 20, 314))
        self.shine(s, yellow, (px, 334), 40, 0.6)
        s.blit(self.pac[(d, int(4 + 4 * math.sin(clock * 26)))], (px - 20, 314))

        gray = (164, 168, 200)
        lines = (
            (GAUGE_COLOR, self.tr('途切れず食べてコンボ、最大5倍', 'Chain dots for up to x5')),
            ((255, 150, 210), self.tr('ゴーストとすれすれでボーナス', 'Near misses pay a bonus')),
            ((255, 200, 110), self.tr('SPACE のダッシュで敵をすり抜ける', 'SPACE: dash through ghosts')),
            ((130, 255, 190), self.tr('A で敵の考え（A*の経路）が見える', 'A: see what ghosts plan (A*)')),
        )
        for i, (color, line) in enumerate(lines):
            y = 404 + i * 36
            pygame.draw.circle(s, color, (180, y + 14), 5)
            self.write(s, line, 21, white, (200, y))
        self.write(s, self.tr('記録', 'BEST SCORES'), 20, yellow, (760, 396))
        for i in range(5):
            y = 428 + i * 29
            entry = scores.entries[i] if i < len(scores.entries) else None
            self.write(s, '%d' % (i + 1), 19, gray, (760, y))
            self.write(s, '{:,}'.format(entry['score']) if entry else '---', 19,
                       white if entry else (80, 82, 110), (930, y), 'topright')
            if entry:
                self.write(s, 'STAGE %d' % entry['level'], 15, gray, (950, y + 4))
        glow = 0.62 + 0.38 * math.cos(clock * 4)
        self.write(s, self.tr('ENTER でスタート', 'PRESS ENTER'), 38, scale(white, round(glow, 1)),
                   (cx, 716), 'center')
        self.write(s, self.tr('M 音   F11 全画面   ESC 終了', 'M sound   F11 fullscreen   ESC quit'), 17,
                   gray, (cx, 786), 'center')

    def draw_pause(self):
        self.screen.blit(self.dim, (0, 0))
        cx = win_width // 2
        self.write(self.screen, 'PAUSE', 84, white, (cx, 330), 'center')
        for i, line in enumerate((self.tr('P / ENTER  続ける', 'P / ENTER  resume'),
                                  self.tr('R  最初から', 'R  restart'),
                                  self.tr('Q  タイトルへ', 'Q  title'))):
            self.write(self.screen, line, 24, (200, 204, 230), (cx, 430 + i * 42), 'center')

    def draw_gameover(self, world, rank, clock):
        self.screen.blit(self.dim, (0, 0))
        cx = win_width // 2
        self.write(self.screen, 'GAME OVER', 88, (255, 80, 96), (cx, 230), 'center')
        self.write(self.screen, '{:,}'.format(world.score), 72, white, (cx, 350), 'center')
        if rank == 1:
            self.write(self.screen, self.tr('新記録！', 'NEW RECORD!'), 36, yellow,
                       (cx, 424 + int(4 * math.sin(clock * 6))), 'center')
        elif rank:
            self.write(self.screen, self.tr('歴代 %d 位' % rank, 'RANK %d' % rank), 30, yellow, (cx, 424), 'center')
        self.write(self.screen, self.tr('ステージ %d　　最大コンボ %d', 'STAGE %d    BEST COMBO %d') %
                   (world.level, world.best_combo), 26, (200, 204, 230), (cx, 492), 'center')
        self.write(self.screen, self.tr('ENTER  もう一度　　Q  タイトルへ', 'ENTER  retry    Q  title'), 24,
                   (200, 204, 230), (cx, 590), 'center')
