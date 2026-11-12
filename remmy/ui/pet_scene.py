"""Animierte Pixel-Szene des Pet Mode.

Die Szene rechnet in Szenen-Pixeln (104 x 58) und wird mit ganzzahligem Faktor
gestochen scharf hochskaliert. Ein kleiner Zustandsautomat steuert das Tier:
herumstehen, laufen, schwimmen, schlafen, spielen, fressen, jubeln.
"""

from __future__ import annotations

import math
import random

from PySide6.QtCore import QElapsedTimer, QPointF, QRect, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (QColor, QFont, QImage, QPainter, QPainterPath, QPen, QRadialGradient)
from PySide6.QtWidgets import QWidget

from ..pet import frames as F
from ..pet.catalog import BY_ID
from ..pet.habitats import (BUTTERFLIES, CLOUDS, DAY, FIREFLIES, FRAMES, H, NIGHT, W,
                            cloud_sprite, habitat_sprite)
from ..pet.layout import ANIMAL_H, ANIMAL_W, FLOOR_Y, REST, Layout, layout
from ..pet.sprites import ANIMALS
from ..pet.state import PetState, deco_kind, is_swimmer
from .theme import theme

B = FLOOR_Y + 1          # Grundlinie (erste Zeile unter den Füßen)
SINK = 8                 # so tief taucht ein schwimmendes Tier ein
STRIP_W = 130            # Breite des Streifens im Hauptmenü (Szenen-Pixel)

SPEED_LAND = {"dog": 16, "cat": 15, "bird": 14, "turtle": 5, "otter": 13}
SPEED_WATER = {"turtle": 9, "otter": 17}
CHASE_TOYS = {"ball", "yarn", "duck", "frisbee", "toy_mouse", "pebbles", "shell", "rope"}

_IMG_CACHE: dict = {}


def qimage(sprite: dict, key=None) -> QImage:
    """Zeichenraster -> QImage (gecacht)."""
    if key is not None and key in _IMG_CACHE:
        return _IMG_CACHE[key]
    rows, pal = sprite["rows"], sprite["palette"]
    h, w = len(rows), len(rows[0])
    img = QImage(w, h, QImage.Format_ARGB32_Premultiplied)
    img.fill(0)
    cols = {k: QColor(v).rgba() for k, v in pal.items()}
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch not in ". ":
                img.setPixel(x, y, cols[ch])
    if key is not None:
        _IMG_CACHE[key] = img
    return img


def item_image(item_id: str) -> QImage:
    return qimage(BY_ID[item_id].art(), ("item", item_id))


class Particle:
    __slots__ = ("img", "text", "x", "y", "vx", "vy", "life", "age", "grav")

    def __init__(self, img=None, x=0.0, y=0.0, vx=0.0, vy=-8.0, life=1.4, text="", grav=0.0):
        self.img, self.text = img, text
        self.x, self.y, self.vx, self.vy = x, y, vx, vy
        self.life, self.age, self.grav = life, 0.0, grav


class Placed:
    __slots__ = ("id", "img", "x", "y", "layer", "bob", "ox", "oy")

    def __init__(self, iid, img, x, y, layer, bob=False):
        self.id, self.img, self.x, self.y, self.layer, self.bob = iid, img, x, y, layer, bob
        self.ox = self.oy = 0.0       # Animations-Versatz (rollen, schaukeln, wippen)


class PetScene(QWidget):
    clicked = Signal()          # Klick neben das Tier
    petted = Signal()

    def __init__(self, pet: PetState, mode: str = "page", scale: int = 4, parent=None):
        super().__init__(parent)
        self.pet = pet
        self.mode = mode            # page | strip | mini
        self.calm = False           # ruhiger Modus (nur Streifen im Hauptmenü)
        self.scale = scale
        self.radius = 0
        self.rng = random.Random()
        self.t = 0.0
        self.night = False
        self.animal = ""
        self.setup = None
        self.items: list[Placed] = []
        self.particles: list[Particle] = []
        self.clouds: list[list] = []
        self.snack = None
        self.action = None
        self.queue: list[dict] = []
        self.blinking = False
        self.setMouseTracking(True)
        self.setCursor(Qt.ArrowCursor)
        self.timer = QTimer(self)
        self.timer.setInterval(50)
        self.timer.timeout.connect(self._tick)
        self.clock = QElapsedTimer()
        self.set_scale(scale)
        self.reload()

    # ------------------------------------------------------------- Aufbau
    @property
    def bare(self) -> bool:
        """Nur das Tier, ohne Lebensraum (Streifen im Hauptmenü, Mini beim Lernen)."""
        return self.mode in ("mini", "strip")

    def scene_size(self) -> tuple[int, int]:
        if self.mode == "mini":
            return (34, 30)
        if self.mode == "strip":
            return (STRIP_W, 30)
        return (W, H)

    def set_scale(self, s: int):
        self.scale = max(1, int(s))
        w, h = self.scene_size()
        self.setFixedSize(w * self.scale, h * self.scale)
        self.update()

    def reload(self):
        """Neu aufbauen (nach Kauf, Tierwechsel, Themenwechsel)."""
        self.night = theme.dark
        self.animal = self.pet.animal
        self.setup = self.pet.setup
        self.items = []
        self.particles = []
        self.snack = None
        self.action = None
        self.queue = []
        if not self.animal or self.setup is None:
            self.update()
            return
        if self.bare:
            self._reload_bare()
            return
        hab = self.setup.habitat
        self.L = layout(hab)
        self.swimmer = is_swimmer(self.animal) and self.L.water is not None
        self.bg = [qimage(habitat_sprite(hab, self.night, f), ("hab", hab, self.night, f))
                   for f in range(FRAMES)]
        self.sky_mask = self._sky_mask(hab)
        self.palette = NIGHT if self.night else DAY
        self.clouds = []
        for y, size in CLOUDS.get(hab, []):
            img = qimage(cloud_sprite(size, self.night), ("cloud", size, self.night))
            self.clouds.append([self.rng.uniform(-10, W), y - img.height() / 2, img, 1.2 + size])
        self._place_items()
        self._animal_frames()
        # Startposition: vor dem Zuhause bzw. mittig
        lo, hi = self.L.land
        self.x = float(min(hi, max(lo, (self.home.x + self.home.img.width() + 2) if self.home else 40)))
        self._reset_motion()

    def _reload_bare(self):
        w, _ = self.scene_size()
        self.L = Layout(land=(2, w - ANIMAL_W - 2), water=None, shore=0, home_x=0, toy_land_x=0,
                        toy_water_x=0, ground_deco=[], water_deco=[], hang_x=0)
        self.swimmer = False
        self.home = self.toy = None
        self.branch = None
        self.clouds = []
        self.palette = NIGHT if self.night else DAY
        self._animal_frames()
        self.x = 5.0 if self.mode == "mini" else float(self.rng.uniform(*self.L.land))
        self._reset_motion()

    def _reset_motion(self):
        self.yoff = 0.0
        self.elev = 0.0
        self.facing = 1
        self.medium = "land"
        self.eyes_closed = False
        self.blink_t = self.rng.uniform(1, 4)
        self.blinking = False
        self.fly = 0.0
        self.squash = False
        self.behind = False
        self.flies = [[self.rng.uniform(0, W), self.rng.uniform(12, 44), self.rng.uniform(0, 6.28)]
                      for _ in range(7)]
        self.update()

    def _sky_mask(self, hab: str) -> QImage:
        rows = habitat_sprite(hab, False, 0)["rows"]
        img = QImage(W, H, QImage.Format_ARGB32_Premultiplied)
        img.fill(0)
        white = QColor(255, 255, 255).rgba()
        for y, row in enumerate(rows):
            for x, ch in enumerate(row):
                if ch in "123zu":
                    img.setPixel(x, y, white)
        return img

    def _place_items(self):
        s, L = self.setup, self.L
        self.home = self.toy = None
        self.branch = None
        water_used: list[tuple[int, int]] = []

        def water_slot(w: int, prefer_right: bool = False) -> int:
            cands = list(range(L.shore + 3, W - w, 2))
            if prefer_right:
                cands.reverse()
            for x in cands:
                if all(x + w <= a or x >= b for a, b in water_used):
                    water_used.append((x, x + w))
                    return x
            return L.shore + 3

        if s.home:
            img = item_image(s.home)
            it = BY_ID[s.home]
            if it.slot == "water" and L.water:
                x = water_slot(img.width(), prefer_right=True)
                self.home = Placed(s.home, img, x, B - img.height() + 2, "water", bob=True)
            else:
                self.home = Placed(s.home, img, L.home_x, B - img.height(), "home")
            self.items.append(self.home)
        if s.toy:
            img = item_image(s.toy)
            it = BY_ID[s.toy]
            if it.slot == "hang":
                self.toy = Placed(s.toy, img, L.hang_x, 2, "hang")
                self.branch = (L.hang_x - 6, W - 1)
            elif it.slot == "water" and L.water:
                self.toy = Placed(s.toy, img, water_slot(img.width()), B - img.height() - 2, "water", bob=True)
            else:
                if L.water:
                    # am Ufer; die Rutsche endet im Wasser
                    x = L.shore - img.width() + (8 if s.toy == "slide" else -1)
                else:
                    x = L.toy_land_x
                self.toy = Placed(s.toy, img, x, B - img.height(), "toy")
            self.items.append(self.toy)
        ground = list(L.ground_deco)
        for d in s.deco:
            it = BY_ID[d]
            img = item_image(d)
            k = deco_kind(it)
            if k == "hang":
                self.items.append(Placed(d, img, 18, 1, "hang"))
            elif k == "wall":
                self.items.append(Placed(d, img, 30, 15, "wall"))
            elif k == "floor":
                self.items.append(Placed(d, img, 28, B - img.height() + 2, "floor"))
            elif k == "water" and L.water:
                self.items.append(Placed(d, img, water_slot(img.width()), B - img.height() - 3, "water", bob=True))
            elif ground:
                gx = ground.pop(0)
                self.items.append(Placed(d, img, gx - img.width() // 2, B - 5 - img.height(), "back"))
        self.items.sort(key=lambda p: ("hang", "wall", "floor", "back", "home", "water", "toy").index(p.layer))

    def _animal_frames(self):
        rows = ANIMALS[self.animal][1]["rows"]
        pal = ANIMALS[self.animal][1]["palette"]
        variants = {
            "n": rows, "b": F.blink(rows), "r": F.breathe(rows), "rb": F.blink(F.breathe(rows)),
            "s": F.squash(rows), "sb": F.blink(F.squash(rows)),
        }
        self.frames = {}
        for k, r in variants.items():
            self.frames[(k, 1)] = qimage({"palette": pal, "rows": r}, ("an", self.animal, k, 1))
            self.frames[(k, -1)] = qimage({"palette": pal, "rows": F.flip(r)}, ("an", self.animal, k, -1))

    # ----------------------------------------------------------- Sichtbarkeit
    def showEvent(self, e):
        super().showEvent(e)
        self.clock.start()
        self.timer.start()

    def hideEvent(self, e):
        super().hideEvent(e)
        self.timer.stop()

    # ---------------------------------------------------------- öffentliche API
    def card_done(self, tokens: int = 0):
        """Kurzer Hüpfer nach einer bearbeiteten Karte (+ Token-Anzeige)."""
        if not self.animal:
            return
        if self.action is None or self.action["name"] in ("idle", "walk"):
            self._start({"name": "hop", "h": 3, "dur": .35})
        if tokens:
            ax, ay = self._animal_rect()[:2]
            self.particles.append(Particle(text=f"+{tokens}", x=ax + 12, y=ay + 2, vy=-10, life=1.2))

    def celebrate(self, tokens: int = 0):
        if not self.animal:
            return
        self.queue = []
        self._start({"name": "cheer", "dur": 1.8})
        if tokens:
            ax, ay = self._animal_rect()[:2]
            self.particles.append(Particle(text=f"+{tokens}", x=ax + 12, y=ay, vy=-7, life=2.2))

    def feed(self, snack_id: str):
        if not self.animal:
            return
        img = item_image(snack_id)
        lo, hi = self._range()
        sx = self.x + (26 if self.facing > 0 else -img.width() - 2)
        if self.medium == "land":
            sx = min(max(sx, lo), hi + ANIMAL_W - img.width())
        else:
            sx = min(max(sx, self.L.water[0]), W - img.width() - 2)
        rest = B - img.height() - (2 if self.medium == "water" else 0)
        self.snack = {"img": img, "x": sx, "y": -img.height(), "vy": 0.0, "rest": rest, "state": "fall",
                      "left": 1.0}
        self.queue = []
        self._start({"name": "eat", "phase": "wait"})

    def pet_animal(self):
        if self.action and self.action["name"] in ("eat", "cheer"):
            return
        self.behind = False
        self._start({"name": "hop", "h": 5, "dur": .5, "heart": True})

    # ------------------------------------------------------------- Zeitschritt
    def _tick(self):
        dt = min(0.1, self.clock.restart() / 1000.0) if self.clock.isValid() else 0.05
        self.step(dt)
        self.update()

    def step(self, dt: float):
        self.t += dt
        if not self.animal:
            return
        for c in self.clouds:
            c[0] += c[3] * dt
            if c[0] > W + 2:
                c[0] = -c[2].width() - self.rng.uniform(0, 20)
        for p in self.particles:
            p.age += dt
            p.vy += p.grav * dt
            p.x += p.vx * dt
            p.y += p.vy * dt
        self.particles = [p for p in self.particles if p.age < p.life]
        for f in self.flies:
            f[2] += dt
        self._blink(dt)
        self._snack_step(dt)
        if self.action is None:
            self._next()
        self._run(dt)

    def _blink(self, dt):
        self.blink_t -= dt
        if self.blink_t <= 0:
            self.blink_t = self.rng.uniform(2.2, 5.5)
        self.blinking = self.blink_t < .14

    # ---------------------------------------------------------------- Aktionen
    def _range(self):
        if self.medium == "water" and self.L.water:
            return self.L.water
        return self.L.land

    AIR_OK = {"jump", "sleep", "swing", "ring", "float", "ramp", "slide", "flyto", "hop", "cheer"}

    def _start(self, a: dict):
        a.setdefault("t", 0.0)
        if abs(self.elev) > .5 and a["name"] not in self.AIR_OK:
            # erst herunterspringen (z. B. vom Katzenbaum), dann weiter
            self.queue.insert(0, a)
            a = {"name": "jump", "to": 0.0, "dur": .45, "t": 0.0}
            self.behind = False
        self.action = a

    def _next(self):
        if self.queue:
            self._start(self.queue.pop(0))
            return
        if self.mode == "mini":
            self._start({"name": "idle", "dur": self.rng.uniform(2, 5)})
            return
        if self.mode == "strip":
            return self._next_strip()
        r = self.rng.random()
        sleep_w = .35 if self.night else .1
        play_w = .2 if self.toy else 0
        if r < sleep_w:
            self._go_sleep()
        elif r < sleep_w + play_w:
            self._go_play()
        elif r < sleep_w + play_w + .38:
            self._start({"name": "idle", "dur": self.rng.uniform(2.5, 6)})
        else:
            self._wander()

    def _next_strip(self):
        """Hauptmenü: ohne Gehege; im ruhigen Modus döst das Tier meist nur."""
        r = self.rng.random()
        lo, hi = self.L.land
        if self.calm:
            if r < .25:
                self._start({"name": "sleep", "dur": self.rng.uniform(16, 32), "behind": False})
            elif r < .88:
                self._start({"name": "idle", "dur": self.rng.uniform(7, 15)})
            else:
                tx = self.x + self.rng.choice((-1, 1)) * self.rng.uniform(8, 20)
                self._start({"name": "walk", "tx": min(max(tx, lo), hi)})
        else:
            if r < .15:
                self._start({"name": "sleep", "dur": self.rng.uniform(8, 14), "behind": False})
            elif r < .55:
                self._start({"name": "idle", "dur": self.rng.uniform(2.5, 6)})
            else:
                self._wander()

    def _wander(self):
        if self.swimmer and self.rng.random() < .55:
            lo, hi = self.L.water
        else:
            lo, hi = self.L.land
        tx = self.rng.uniform(lo, hi)
        if abs(tx - self.x) < 6:
            tx = lo if tx > (lo + hi) / 2 else hi
        self._start({"name": "walk", "tx": tx})

    def _walk_to(self, tx: float, then: dict | None = None):
        self.queue = ([then] if then else []) + self.queue
        self._start({"name": "walk", "tx": tx})

    def _go_sleep(self):
        dur = self.rng.uniform(7, 13) * (1.6 if self.night else 1)
        if self.home and self.home.id in REST:
            r = REST[self.home.id]
            tx = self.home.x + r.dx
            self.queue = [{"name": "jump", "to": r.dy, "dur": .55},
                          {"name": "sleep", "dur": dur, "behind": r.behind},
                          {"name": "jump", "to": 0.0, "dur": .45}]
            self._start({"name": "walk", "tx": tx, "medium": "water" if self.home.layer == "water" else None})
        else:
            self._start({"name": "sleep", "dur": dur, "behind": False})

    def _go_play(self):
        toy = self.toy
        tid = toy.id
        if toy.layer == "hang":
            if self.animal == "bird":
                if tid == "swing":
                    self.queue = [{"name": "swing", "dur": self.rng.uniform(4, 6)},
                                  {"name": "jump", "to": 0.0, "dur": .6}]
                    self._start({"name": "flyto", "tx": toy.x - 5, "ty": -(B - (toy.y + 19)), "dur": .9})
                else:
                    self.queue = [{"name": "ring", "dur": 3.5}, {"name": "jump", "to": 0.0, "dur": .6}]
                    self._start({"name": "flyto", "tx": toy.x - 22, "ty": -16.0, "dur": .8})
            return
        if toy.layer == "water":
            if not self.swimmer:
                return self._wander()
            self.queue = [{"name": "jump", "to": -2.0, "dur": .3}, {"name": "float", "dur": 4.0},
                          {"name": "jump", "to": 0.0, "dur": .3}]
            self._start({"name": "walk", "tx": toy.x - 2, "medium": "water"})
            return
        if tid == "ramp":
            self.queue = [{"name": "ramp", "dur": 4.5}]
            self._start({"name": "walk", "tx": toy.x - 14, "medium": "land"})
        elif tid == "slide":
            self.queue = [{"name": "slide", "dur": 3.0}]
            self._start({"name": "walk", "tx": toy.x - 12, "medium": "land"})
        elif tid == "mirror":
            self.queue = [{"name": "mirror", "dur": 3.5}]
            self._start({"name": "walk", "tx": toy.x - 22, "medium": "land"})
        else:
            self.queue = [{"name": "chase", "dur": self.rng.uniform(3.5, 5.5), "next": 0.0}]
            self._start({"name": "walk", "tx": toy.x - 20, "medium": "land"})

    # ------------------------------------------------------------ Ausführen
    def _run(self, dt):
        a = self.action
        if a is None:
            return
        a["t"] += dt
        name = a["name"]
        self.squash = False
        self.yoff = 0.0
        fn = getattr(self, "_do_" + name)
        if fn(a, dt):
            self.action = None

    def _do_idle(self, a, dt):
        return a["t"] >= a["dur"]

    def _do_walk(self, a, dt):
        want = a.get("medium")
        lo_l, hi_l = self.L.land
        tx = a["tx"]
        if not self.swimmer:
            tx = min(max(tx, lo_l), hi_l)
        else:
            if want == "land":
                tx = min(max(tx, lo_l), hi_l)
            tx = min(max(tx, lo_l), self.L.water[1])
        d = tx - self.x
        if abs(d) < .6:
            self.x = tx
            return True
        self.facing = 1 if d > 0 else -1
        speed = SPEED_WATER.get(self.animal, 10) if self.medium == "water" else SPEED_LAND[self.animal]
        if self.mode == "strip" and self.calm:
            speed *= .55
        self.x += max(-abs(d), min(abs(d), speed * dt)) * (1 if d > 0 else -1)
        # Medium wechseln an der Uferlinie
        if self.swimmer:
            center = self.x + ANIMAL_W / 2
            new = "water" if center > self.L.shore + 6 else "land"
            if new != self.medium:
                self.medium = new
                self._splash(center)
        if self.medium == "land":
            if self.animal == "bird":
                self.yoff = -abs(math.sin(a["t"] * 7)) * 3
            elif self.animal == "turtle":
                self.yoff = -(int(a["t"] * 4) % 2)
            else:
                self.yoff = -abs(math.sin(a["t"] * 11)) * 1.6
        return False

    def _do_jump(self, a, dt):
        if "from" not in a:
            a["from"] = self.elev
        k = min(1.0, a["t"] / a["dur"])
        base = a["from"] + (a["to"] - a["from"]) * k
        self.elev = base
        self.yoff = -math.sin(k * math.pi) * 5
        if k >= 1:
            self.elev = a["to"]
            self.behind = False
            return True
        return False

    def _do_flyto(self, a, dt):
        if "fx" not in a:
            a["fx"], a["fy"] = self.x, self.elev
            self.facing = 1 if a["tx"] > self.x else -1
        k = min(1.0, a["t"] / a["dur"])
        e = k * k * (3 - 2 * k)
        self.x = a["fx"] + (a["tx"] - a["fx"]) * e
        self.elev = a["fy"] + (a["ty"] - a["fy"]) * e
        self.yoff = -math.sin(k * math.pi) * 6
        self.squash = int(a["t"] * 14) % 2 == 0      # Flügelschlag
        return k >= 1

    def _do_sleep(self, a, dt):
        self.behind = a.get("behind", False)
        if a["t"] >= a["dur"]:
            self.behind = False
            return True
        every = 3.0 if (self.mode == "strip" and self.calm) else 1.3
        if int((a["t"] - dt) / every) != int(a["t"] / every):
            ax, ay = self._animal_rect()[:2]
            self.particles.append(Particle(F_IMG("zzz"), ax + (16 if self.facing > 0 else 4), ay + 4,
                                           vx=3 * self.facing, vy=-5, life=2.0))
        return False

    def _do_hop(self, a, dt):
        k = min(1.0, a["t"] / a["dur"])
        self.yoff = -math.sin(k * math.pi) * a["h"]
        if a.get("heart") and not a.get("done"):
            a["done"] = True
            ax, ay = self._animal_rect()[:2]
            self.particles.append(Particle(F_IMG("heart"), ax + 9, ay + 2, vy=-9, life=1.4))
        return k >= 1

    def _do_cheer(self, a, dt):
        self.yoff = -abs(math.sin(a["t"] * 2 * math.pi / .6)) * 6
        if int((a["t"] - dt) / .3) != int(a["t"] / .3):
            ax, ay = self._animal_rect()[:2]
            self.particles.append(Particle(F_IMG("sparkle"), ax + self.rng.uniform(-4, 22),
                                           ay + self.rng.uniform(-2, 10), vy=-6, life=.9))
        return a["t"] >= a["dur"]

    def _do_chase(self, a, dt):
        toy = self.toy
        if a["t"] >= a["next"]:
            a["next"] = a["t"] + self.rng.uniform(.5, .9)
            lo = self.L.land[0] + 22
            hi = (self.L.shore - toy.img.width()) if self.L.water else (W - toy.img.width() - 2)
            hi = hi - toy.x
            lo = lo - toy.x
            a["goal"] = min(max(toy.ox + self.rng.choice((-1, 1)) * self.rng.uniform(5, 10), lo), hi)
            a["start"] = toy.ox
            a["k0"] = a["t"]
        k = min(1.0, (a["t"] - a.get("k0", 0)) / .45)
        toy.ox = a.get("start", 0) + (a.get("goal", 0) - a.get("start", 0)) * k
        toy.oy = -math.sin(k * math.pi) * (3 if toy.id in ("ball", "duck", "frisbee") else 1)
        target = toy.x + toy.ox - 18
        d = target - self.x
        self.facing = 1 if (toy.x + toy.ox) > self.x + 10 else -1
        self.x += max(-abs(d), min(abs(d), 22 * dt)) * (1 if d > 0 else -1)
        self.x = min(max(self.x, self.L.land[0]), self.L.land[1])
        self.yoff = -abs(math.sin(a["t"] * 9)) * 2
        if a["t"] >= a["dur"]:
            self.queue.insert(0, {"name": "toyhome", "dur": .8, "from": toy.ox})
            return True
        return False

    def _do_toyhome(self, a, dt):
        k = min(1.0, a["t"] / a["dur"])
        self.toy.ox = a["from"] * (1 - k)
        self.toy.oy = -math.sin(k * math.pi * 2) * 1
        return k >= 1

    def _do_swing(self, a, dt):
        sway = math.sin(a["t"] * 3.2) * 2.5
        self.toy.ox = sway
        self.x = self.toy.x - 5 + sway
        if a["t"] >= a["dur"]:
            self.toy.ox = 0
            return True
        return False

    def _do_ring(self, a, dt):
        self.toy.ox = math.sin(a["t"] * 14) * 1
        self.squash = int(a["t"] * 12) % 2 == 0
        self.yoff = math.sin(a["t"] * 5) * 1.5
        if int((a["t"] - dt) / .5) != int(a["t"] / .5):
            self.particles.append(Particle(F_IMG("note"), self.toy.x + 4, self.toy.y + 12,
                                           vx=self.rng.uniform(-4, 4), vy=-6, life=1.2))
        if a["t"] >= a["dur"]:
            self.toy.ox = 0
            return True
        return False

    def _do_float(self, a, dt):
        self.yoff = math.sin(a["t"] * 3) * .8
        return a["t"] >= a["dur"]

    def _do_mirror(self, a, dt):
        self.facing = 1 if int(a["t"] / .55) % 2 == 0 else -1
        if int((a["t"] - dt) / 1.1) != int(a["t"] / 1.1):
            ax, ay = self._animal_rect()[:2]
            self.particles.append(Particle(F_IMG("heart"), ax + 12, ay, vy=-7, life=1.1))
        if a["t"] >= a["dur"]:
            self.facing = 1
            return True
        return False

    def _do_ramp(self, a, dt):
        toy = self.toy
        w = toy.img.width()
        half = a["dur"] / 2
        if a["t"] < half:
            k = a["t"] / half
            self.facing = 1
        else:
            k = 1 - (a["t"] - half) / half
            self.facing = -1
        k = max(0.0, min(1.0, k))
        self.x = toy.x - 14 + k * (w - 4)
        self.elev = -k * (toy.img.height() - 1)
        if a["t"] >= a["dur"]:
            self.elev = 0
            return True
        return False

    def _do_slide(self, a, dt):
        toy = self.toy
        h = toy.img.height()
        if a["t"] < 1.4:                                   # Leiter hoch
            k = a["t"] / 1.4
            self.facing = 1
            self.x = toy.x - 12 + math.sin(a["t"] * 20) * .4
            self.elev = -k * (h - 4)
        elif a["t"] < 1.7:
            self.elev = -(h - 4)
        else:                                              # runterrutschen
            k = min(1.0, (a["t"] - 1.7) / .7)
            self.x = toy.x - 8 + k * (toy.img.width() + 4)
            self.elev = -(h - 4) * (1 - k) ** 1.5
            if k >= 1:
                self.elev = 0
                center = self.x + ANIMAL_W / 2
                if self.swimmer and center > self.L.shore + 6:
                    self.medium = "water"
                self._splash(center)
                return True
        return False

    def _do_eat(self, a, dt):
        s = self.snack
        if s is None:
            return True
        if a["phase"] == "wait":
            if s["state"] == "rest":
                tx = s["x"] - 18 if s["x"] > self.x else s["x"] + s["img"].width() - 6
                a["phase"] = "go"
                a["tx"] = tx
            return False
        if a["phase"] == "go":
            sub = {"name": "walk", "tx": a["tx"], "t": a["t"]}
            done = self._do_walk(sub, dt)
            if done:
                self.facing = 1 if s["x"] > self.x + 6 else -1
                a["phase"] = "munch"
                a["m0"] = a["t"]
            return False
        k = (a["t"] - a["m0"]) / 1.8
        self.squash = int(a["t"] / .18) % 2 == 0
        s["left"] = max(0.0, 1 - k)
        if k >= 1:
            self.snack = None
            ax, ay = self._animal_rect()[:2]
            for i in range(3):
                self.particles.append(Particle(F_IMG("heart"), ax + 4 + i * 6, ay + 4 - i * 2,
                                               vx=self.rng.uniform(-3, 3), vy=-7 - i, life=1.4 + i * .2))
            self.queue.insert(0, {"name": "hop", "h": 4, "dur": .45})
            return True
        return False

    def _snack_step(self, dt):
        s = self.snack
        if not s or s["state"] != "fall":
            return
        s["vy"] += 120 * dt
        s["y"] += s["vy"] * dt
        if s["y"] >= s["rest"]:
            s["y"] = s["rest"]
            if s["vy"] > 25:
                s["vy"] = -s["vy"] * .35
            else:
                s["state"] = "rest"
                if self.medium == "water":
                    self._splash(s["x"] + s["img"].width() / 2)

    def _splash(self, x):
        for i in range(5):
            self.particles.append(Particle(F_IMG("drop"), x + self.rng.uniform(-6, 6), B - 6,
                                           vx=self.rng.uniform(-10, 10), vy=-self.rng.uniform(14, 24),
                                           life=.7, grav=60))

    # ---------------------------------------------------------------- Zeichnen
    def _animal_rect(self):
        if self.bare:
            top = 30 - ANIMAL_H + self.yoff
            return self.x, top, ANIMAL_W, ANIMAL_H
        swim = self.medium == "water" and self.elev > -1
        top = B - ANIMAL_H + self.elev + self.yoff + (SINK if swim else 0)
        if swim:
            top += round(math.sin(self.t * 2.2) * .6)
        if self.home and self.home.bob and self.behind is False and self.action and \
                self.action["name"] == "sleep" and self.home.layer == "water":
            top += self.home.oy
        return self.x, top, ANIMAL_W, ANIMAL_H

    def _animal_image(self) -> QImage:
        sleeping = self.action is not None and self.action["name"] == "sleep"
        closed = sleeping or self.blinking
        if self.squash:
            key = "sb" if closed else "s"
        else:
            period = 3.4 if sleeping else 2.4
            breath = (self.t % period) / period > .55
            key = ("rb" if closed else "r") if breath else ("b" if closed else "n")
        return self.frames[(key, self.facing)]

    def paintEvent(self, _):
        p = QPainter(self)
        try:
            self._paint(p)
        finally:
            if p.isActive():
                p.end()

    def _paint(self, p: QPainter):
        p.setRenderHint(QPainter.SmoothPixmapTransform, False)
        if self.radius:
            path = QPainterPath()
            path.addRoundedRect(QRectF(self.rect()), self.radius, self.radius)
            p.setClipPath(path)
        p.scale(self.scale, self.scale)
        if not self.animal:
            return
        if self.bare:
            if self.mode == "strip":
                self._draw_shadow(p)
            self._draw_animal(p)
            self._draw_particles(p)
            return
        frame = int(self.t / .45) % FRAMES
        p.drawImage(0, 0, self.bg[frame])
        self._draw_clouds(p)
        if not self.night and self.setup.habitat in BUTTERFLIES:
            self._draw_butterflies(p)
        for it in self.items:
            if it.bob:
                it.oy = round(math.sin(self.t * 2 + it.x) * .7)
        drawn_animal = False
        for it in self.items:
            if it is self.home and self.behind and not drawn_animal:
                self._draw_animal(p)
                drawn_animal = True
            if it.layer == "hang" and it is self.toy and self.branch:
                self._draw_branch(p)
            p.drawImage(QPointF(round(it.x + it.ox), round(it.y + it.oy)), it.img)
        if self.snack and self.medium == "land":
            self._draw_snack(p)
        if not drawn_animal:
            self._draw_animal(p)
        if self.snack and self.medium != "land":
            self._draw_snack(p)
        if self.night:
            self._draw_glow(p)
        self._draw_particles(p)
        p.end()

    def _draw_shadow(self, p: QPainter):
        x, top, w, h = self._animal_rect()
        lift = max(0.0, -self.yoff)
        p.save()
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, (70 if self.night else 28) - int(lift * 4)))
        p.drawEllipse(QRectF(x + 4 + lift / 2, 28.2, w - 8 - lift, 2.2))
        p.restore()

    def _draw_branch(self, p: QPainter):
        x0, x1 = self.branch
        wood = QColor(self.palette["X" if self.setup.habitat == "room" else "N"])
        p.fillRect(QRect(x0, 0, x1 - x0 + 1, 2), wood)
        if self.setup.habitat != "room":
            leaf = QColor(self.palette["k"])
            for i, x in enumerate(range(x1 - 10, x1 + 1, 3)):
                p.fillRect(QRect(x, 2 + i % 2, 3, 2), leaf)

    def _draw_clouds(self, p: QPainter):
        if not self.clouds:
            return
        layer = QImage(W, H, QImage.Format_ARGB32_Premultiplied)
        layer.fill(0)
        lp = QPainter(layer)
        for x, y, img, _ in self.clouds:
            lp.drawImage(QPointF(round(x), round(y)), img)
        lp.setCompositionMode(QPainter.CompositionMode_DestinationIn)
        lp.drawImage(0, 0, self.sky_mask)
        lp.end()
        p.drawImage(0, 0, layer)

    def _draw_butterflies(self, p: QPainter):
        for i in range(2):
            ph = i * 2.7
            x = 20 + i * 45 + math.sin(self.t * .45 + ph) * 18
            y = 22 + math.sin(self.t * 1.3 + ph) * 6 + math.sin(self.t * 3.1 + ph) * 1.5
            img = F_IMG("bfly", int(self.t * 6 + i) % 2)
            p.drawImage(QPointF(round(x), round(y)), img)

    def _draw_glow(self, p: QPainter):
        p.save()
        p.setPen(Qt.NoPen)
        glows = []
        for it in self.items:
            if it.id == "lantern":
                glows.append((it.x + 4.5, it.y + 5, 12))
            elif it.id == "lights":
                for x in range(3, it.img.width(), 6):
                    yy = 1 + 2.2 * (1 - ((x % 32) - 16) ** 2 / 256)
                    glows.append((it.x + x + .5, it.y + yy + 2.5, 3.5))
            elif it.id == "turtle_sun":
                glows.append((it.x + 15, it.y + 13, 9))
        if self.setup.habitat == "room":
            glows.append((18.5, 15, 16))
        for x, y, r in glows:
            g = QRadialGradient(QPointF(x, y), r)
            g.setColorAt(0, QColor(255, 214, 110, 110))
            g.setColorAt(1, QColor(255, 214, 110, 0))
            p.setBrush(g)
            p.drawEllipse(QPointF(x, y), r, r)
        if self.setup.habitat in FIREFLIES:
            for i, (fx, fy, ph) in enumerate(self.flies):
                x = (fx + math.sin(ph * .4 + i) * 8) % W
                y = fy + math.sin(ph * .7 + i * 2) * 4
                a = (math.sin(ph * 2.3 + i) + 1) / 2
                if a < .15:
                    continue
                g = QRadialGradient(QPointF(x + .5, y + .5), 2.5)
                g.setColorAt(0, QColor(255, 236, 140, int(150 * a)))
                g.setColorAt(1, QColor(255, 236, 140, 0))
                p.setBrush(g)
                p.drawEllipse(QPointF(x + .5, y + .5), 2.5, 2.5)
                p.fillRect(QRectF(int(x), int(y), 1, 1), QColor(255, 246, 180, int(255 * a)))
        p.restore()

    def _draw_animal(self, p: QPainter):
        x, top, w, h = self._animal_rect()
        img = self._animal_image()
        swim = not self.bare and self.medium == "water" and self.elev > -1
        if swim:
            p.save()
            surface = B - 2
            p.setClipRect(QRectF(0, 0, W, surface), Qt.IntersectClip)
            p.drawImage(QPointF(round(x), round(top)), img)
            p.restore()
            col = QColor(self.palette["i"])
            for i in range(0, w - 2, 3):
                if (i // 3 + int(self.t * 3)) % 2:
                    p.fillRect(QRect(round(x) + 1 + i, surface, 2, 1), col)
            p.fillRect(QRect(round(x) - 2 + int(self.t * 2) % 2, surface + 1, 2, 1), col)
            p.fillRect(QRect(round(x) + w - int(self.t * 2) % 2, surface + 1, 2, 1), col)
        else:
            p.drawImage(QPointF(round(x), round(top)), img)

    def _draw_snack(self, p: QPainter):
        s = self.snack
        img = s["img"]
        if s["left"] >= 1:
            p.drawImage(QPointF(round(s["x"]), round(s["y"])), img)
        else:
            w = max(1, round(img.width() * s["left"]))
            off = img.width() - w if s["x"] > self.x else 0
            p.drawImage(QPointF(round(s["x"]) + off, round(s["y"])), img, QRect(off, 0, w, img.height()))

    def _draw_particles(self, p: QPainter):
        for q in self.particles:
            k = q.age / q.life
            p.setOpacity(1.0 if k < .6 else max(0.0, 1 - (k - .6) / .4))
            if q.img is not None:
                p.drawImage(QPointF(round(q.x), round(q.y)), q.img)
            elif q.text:
                p.save()
                p.resetTransform()
                f = QFont(self.font())
                f.setPixelSize(max(11, self.scale * 5))
                f.setBold(True)
                p.setFont(f)
                pos = QPointF(q.x * self.scale, q.y * self.scale)
                p.setPen(QPen(QColor(59, 43, 42, 200)))
                p.drawText(pos + QPointF(1, 1), q.text)
                p.setPen(QColor("#f7c64a"))
                p.drawText(pos, q.text)
                p.restore()
        p.setOpacity(1.0)

    # ------------------------------------------------------------------ Maus
    def _on_animal(self, pos) -> bool:
        if not self.animal:
            return False
        x, top, w, h = self._animal_rect()
        sx, sy = pos.x() / self.scale, pos.y() / self.scale
        return x + 2 <= sx <= x + w - 2 and top + 4 <= sy <= top + h

    def mouseMoveEvent(self, e):
        if self.mode in ("page", "strip"):
            self.setCursor(Qt.PointingHandCursor if self._on_animal(e.position()) else Qt.ArrowCursor)
        super().mouseMoveEvent(e)

    def mousePressEvent(self, e):
        if e.button() != Qt.LeftButton or not self.animal:
            return super().mousePressEvent(e)
        on = self._on_animal(e.position())
        if self.mode == "page" and on:
            self.pet_animal()
            self.petted.emit()
        elif self.mode == "strip":
            if on:
                self.clicked.emit()
            else:
                e.ignore()
        else:
            self.clicked.emit()


_PART: dict = {}


def F_IMG(name: str, frame: int = 0) -> QImage:
    key = (name, frame)
    if key not in _PART:
        src = {"heart": F.HEART, "zzz": F.ZZZ, "sparkle": F.SPARKLE, "drop": F.DROP, "note": F.NOTE,
               "bfly": F.BUTTERFLY[frame] if name == "bfly" else None}[name]
        _PART[key] = qimage(src)
    return _PART[key]
