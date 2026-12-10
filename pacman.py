import datetime
import json
import pygame
from dataclasses import dataclass, asdict
from typing import Callable
from mazegenerator import MazeGenerator
import sys

TILE = 60

@dataclass
class Score:
    score: int
    name: str
    index: int
    date: str = ""

    def __post_init__(self):
        if not self.date:
            self.date = datetime.datetime.now().isoformat()




class ScoreBoard:
    def __init__(self, path="score.json"):
        self.path = path
        self.scores = self._load()

    def _load(self):
        try:
            with open(self.path, "r") as f:
                return json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            return []

    def _save(self):
        with open(self.path, "w") as f:
            json.dump(self.scores, f, indent=2)

    def add(self, new: Score):
        self.scores.append(asdict(new))
        self._save()

    def sorted(self, key="score", reverse=True):
        if key == "date":
            return sorted(
                self.scores,
                key=lambda s: datetime.datetime.fromisoformat(s["date"]),
                reverse=reverse,
            )
        if key in ("score", "name"):
            return sorted(self.scores, key=lambda s: s[key], reverse=reverse)
        raise ValueError(f"Unknown sort key: {key!r}")

    def set_index(self):
        for i, s in enumerate(self.sorted()):
            s["index"] = i
    
    def search(self, prefix=""):
        prefix = prefix.lower()
        return [s for s in self.scores if s["name"].lower().startswith(prefix)]


class TextInput:
    """A single-line text box that you click to focus and type into."""

    def __init__(
        self,
        rect: pygame.Rect,
        font: pygame.font.Font,
        max_length: int = 10,
    ) -> None:
        self.rect = rect
        self.font = font
        self.max_length = max_length
        self.text = ""
        self.active = False

    def handle_event(self, event: pygame.event.Event) -> None:
        """Focus on click, then handle typing and backspace."""
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self.active = self.rect.collidepoint(event.pos)
        elif event.type == pygame.KEYDOWN and self.active:
            if event.key == pygame.K_BACKSPACE:
                self.text = self.text[:-1]
            elif (
                len(self.text) < self.max_length
                and event.unicode
                and (event.unicode.isalnum() or event.unicode == " ")
            ):
                self.text += event.unicode

    def draw(self, surface: pygame.Surface, text) -> None:
        """Draw the box, the text, and a blinking cursor when focused."""
        border = (255, 255, 0) if self.active else (120, 120, 120)
        pygame.draw.rect(surface, (10, 10, 40), self.rect, border_radius=8)
        pygame.draw.rect(surface, border, self.rect, 2, border_radius=8)

        shown = self.text
        if self.active and (pygame.time.get_ticks() // 500) % 2 == 0:
            shown += "|"
        if not shown and not self.active:
            label = self.font.render(text, True, (120, 120, 120))
        else:
            label = self.font.render(shown, True, (255, 255, 255))
        surface.blit(label, (self.rect.x + 12, self.rect.centery
                             - label.get_height() // 2))

class Slider:
    def __init__(self, rect, font, label="Volume", value=0.5):
        self.rect, self.font, self.label = rect, font, label
        self.value = value
        self.dragging = False

    def _set_from_x(self, x):
        self.value = max(0, min(1, (x - self.rect.x) / self.rect.width))

    def handle_event(self, event):
        grab = self.rect.inflate(20, 30)   # easier to hit than a thin line
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if grab.collidepoint(event.pos):
                self.dragging = True
                self._set_from_x(event.pos[0])
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self.dragging = False
        elif event.type == pygame.MOUSEMOTION and self.dragging:
            self._set_from_x(event.pos[0])

    def draw(self, surface):
        r = self.rect
        pygame.draw.rect(surface, (40, 40, 60), r, border_radius=r.height // 2)
        filled = pygame.Rect(r.x, r.y, int(r.width * self.value), r.height)
        pygame.draw.rect(surface, (255, 255, 0), filled, border_radius=r.height // 2)
        pygame.draw.circle(surface, (255, 255, 255), (filled.right, r.centery), r.height)
        text = self.font.render(f"{self.label}: {int(self.value * 100)}%", True, (255, 255, 255))
        surface.blit(text, text.get_rect(midbottom=(r.centerx, r.top - 15)))

class Button:
    """A clickable rectangle with a text label."""

    def __init__(
        self,
        text: str,
        rect: pygame.Rect,
        font: pygame.font.Font,
        action: Callable[[], None],
    ) -> None:
        self.text = text
        self.rect = rect
        self.font = font
        self.action = action

    def handle_event(self, event: pygame.event.Event) -> None:
        """Call the action when the button is left-clicked."""
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.rect.collidepoint(event.pos):
                self.action()

    def draw(self, surface: pygame.Surface) -> None:
        """Draw the button, highlighted if the mouse is over it."""
        hovered = self.rect.collidepoint(pygame.mouse.get_pos())
        fill = (40, 40, 160) if hovered else (20, 20, 80)
        pygame.draw.rect(surface, fill, self.rect, border_radius=8)
        pygame.draw.rect(surface, (255, 255, 0), self.rect, 2,
                         border_radius=8)
        label = self.font.render(self.text, True, (255, 255, 255))
        surface.blit(label, label.get_rect(center=self.rect.center))


class Renderer:


    WIDTH = 1280
    HEIGHT = 720
    ROW_HEIGHT = 45
    LIST_TOP = 100      
    LIST_BOTTOM = 600   
    SCROLL_STEP = 45

    def __init__(self, scores: ScoreBoard) -> None:
        pygame.init()
        self.screen = pygame.display.set_mode(
            (self.WIDTH, self.HEIGHT), pygame.FULLSCREEN | pygame.SCALED
        )
        self.clock = pygame.time.Clock()
        self.running = True
        self.scores = scores
        self.game_state = "start_menu"
        self.game_style: str = "retro"
        self.scroll = 0
        self.message = ""
        self.message_until = 0
        self.font = pygame.font.Font(None, 48)
        search_rect = pygame.Rect(0, 0, 400, 50)
        search_rect.center = (self.WIDTH // 2, 60)
        self.search_input = TextInput(search_rect, self.font)
        name_rect = pygame.Rect(0, 0, 400, 50)
        name_rect.center = (self.WIDTH // 2, self.HEIGHT // 2)
        self.name_input = TextInput(name_rect, self.font)
        self.name = ""
        self.buttons: dict[str, list[Button]] = {}
        self._build_buttons()
        self.sliders = {}
        for name, value in [("General", 0.8), ("Music", 1.0),
                            ("Game", 1.0), ("Interactive", 1.0)]:
            rect = pygame.Rect(0, 0, 400, 12)   # ScrollMenu repositions it
            self.sliders[name.lower()] = Slider(rect, self.font, name, value)

        view = pygame.Rect(0, 0, 600, 480)
        view.center = (self.WIDTH // 2, 330)
        self.menu = ScrollMenu(view, self.font)
        self.menu.add("Sound")
        for s in self.sliders.values():
            self.menu.add(s)
        self.menu.add("Style")
        self.menu.add(("Pacman style", lambda: self._set_style("pacman")))
        self.menu.add(("Retro style", lambda: self._set_style("retro")))

        self.map_im = [[]]
        self.logo_image = {
            "retro": pygame.image.load("assets/pac-man_sprite.png")
        }
        self.logo_image["retro"] = pygame.transform.scale(self.logo_image["retro"], (1000, 1000))

    def _set_state(self, state: str) -> None:
        self.game_state = state
        self.scroll = 0
        self.search_input.text = ""
        self.search_input.active = False
        self.name_input.text = ""
        self.name_input.active = (state == "name_menu")
        self.message = ""
        for s in self.sliders.values():
            s.dragging = False
        if state == "opsoins":
            self.menu.scroll = 0

    def _set_style(self, style: str) -> None:
        self.game_style = style

    def volume_for(self, kind: str) -> float:
        return self.sliders[kind].value * self.sliders["general"].value

    def play(self, sound, kind: str) -> None:
        sound.set_volume(self.volume_for(kind))
        sound.play()

    def _quit(self) -> None:
        self.running = False

    def _confirm_name(self) -> None:
        name = self.name_input.text.strip()
        if name:
            self.name = name
            self._set_state("playing")
        else:
            self.message = "Please enter a name"
            self.message_until = pygame.time.get_ticks() + 2000

    def _make_button(self, text: str, y: int, x: int,
                     action: Callable[[], None]) -> Button:
        rect = pygame.Rect(0, 0, 400, 60)
        rect.center = (x, y)
        return Button(text, rect, self.font, action)

    def _build_buttons(self) -> None:
        cx = self.WIDTH // 2
        self.buttons["start_menu"] = [
            self._make_button("Start Game", 410, cx,
                              lambda: self._set_state("name_menu")),
            self._make_button("Highscores", 570, cx,
                              lambda: self._set_state("highscores")),
            self._make_button("opinons", 490, cx,
                              lambda: self._set_state("opinons")),
            self._make_button("Exit", 650, cx, self._quit),
        ]
        back = self._make_button("Back", 650, cx,
                                 lambda: self._set_state("start_menu"))
        self.buttons["highscores"] = [back]
        self.buttons["opinons"] = [back]
        self.buttons["name_menu"] = [
            self._make_button("Continue", 460, cx, self._confirm_name)
        ]
        self.buttons["playing"] = []

    def run(self) -> None:
        while self.running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.running = False
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        if self.game_state == "start_menu":
                            self._quit()
                        else:
                            self._set_state("start_menu")
                if self.game_state == "highscores":
                    self.search_input.handle_event(event)
                    self._handle_scroll(event)
                elif self.game_state == "name_menu":
                    self.name_input.handle_event(event)
                    if event.type == pygame.KEYDOWN and event.key in (
                        pygame.K_RETURN, pygame.K_KP_ENTER
                    ):
                        self._confirm_name()
                elif self.game_state == "opinons":
                    self.menu.handle_event(event)
                for button in self.buttons.get(self.game_state, []):
                    button.handle_event(event)

            self.screen.fill((0, 4, 6))
            if self.game_state == "highscores":
                self._draw_map()
                self._highscores()
            elif self.game_state == "start_menu":
                self._draw_map()
                self.screen.blit(self.logo_image[self.game_style], self.logo_image[self.game_style].get_rect(center=(self.WIDTH // 2, self.HEIGHT // 2)))
                self._draw_highscores_top()
            elif self.game_state == "name_menu":
                self.name_input.draw(self.screen, "your name...")
                if pygame.time.get_ticks() < self.message_until:
                    msg = self.font.render(self.message, True, (255, 80, 80))
                    self.screen.blit(
                        msg, msg.get_rect(center=(self.WIDTH // 2, self.HEIGHT // 2 + 150))
                    )
            elif self.game_state == "playing":
                pass
            elif self.game_state == "opinons":
                self._draw_map()
                self.menu.draw(self.screen)
            for button in self.buttons.get(self.game_state, []):
                button.draw(self.screen)
            pygame.mixer.music.set_volume(self.volume_for("music"))
            pygame.display.flip()
            self.clock.tick(60)

        pygame.quit()

    def _draw_highscores_top(self) -> None:
        top = self.scores.sorted("score", reverse=True)[:3]
        label = self.font.render("top highscores", True, (255, 255, 255))
        self.screen.blit(label, label.get_rect(center=(self.WIDTH // 1.2, 400)))
        for i, s in enumerate(top):
            line = f"{i + 1}. {s['name']} - {s['score']} pts"
            label = self.font.render(line, True, (255, 255, 255))
            self.screen.blit(label, label.get_rect(center=(self.WIDTH // 1.2, 400 + (i+1) * 45)))

    def _highscores(self) -> None:
        self.search_input.draw(self.screen, "search...")
        matches = self.scores.search(self.search_input.text)
        ranked = sorted(matches, key=lambda s: s["score"], reverse=True)

        view = pygame.Rect(
            0, self.LIST_TOP, self.WIDTH, self.LIST_BOTTOM - self.LIST_TOP
        )
        content_height = len(ranked) * self.ROW_HEIGHT
        max_scroll = max(0, content_height - view.height)
        self.scroll = max(0, min(self.scroll, max_scroll))

        self.screen.set_clip(view)
        for i, s in enumerate(ranked):
            y = view.top + i * self.ROW_HEIGHT + self.ROW_HEIGHT // 2
            line = f"{s["index"] + 1}. {s['name']} - {s['score']} pts"
            label = self.font.render(line, True, (255, 255, 255))
            self.screen.blit(
                label, label.get_rect(center=(self.WIDTH // 2, y - self.scroll))
            )
        self.screen.set_clip(None)

    def _handle_scroll(self, event: pygame.event.Event) -> None:
        """Scroll the highscore list with the mouse wheel or arrow keys."""
        if event.type == pygame.MOUSEWHEEL:
            self.scroll -= event.y * self.SCROLL_STEP
        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_DOWN:
                self.scroll += self.SCROLL_STEP
            elif event.key == pygame.K_UP:
                self.scroll -= self.SCROLL_STEP

    def _draw_map(self) -> None:
        rows = len(self.map_im)
        cols = len(self.map_im[0]) if rows else 0
        ox = (self.WIDTH - cols * TILE) // 2
        oy = (self.HEIGHT - rows * TILE) // 2
        for y, row in enumerate(self.map_im):
            for x, img in enumerate(row):
                self.screen.blit(img, (ox + x * TILE, oy + y * TILE))
class ScrollMenu:
    ROW = 90

    def __init__(self, view, font):
        self.view, self.font, self.rows, self.scroll = view, font, [], 0

    def add(self, item):
        self.rows.append(item)

    def _rect(self, i):
        return pygame.Rect(self.view.x, self.view.y + i * self.ROW - self.scroll,
                           self.view.width, self.ROW - 10)

    def _place(self, i, item):
        r = self._rect(i)
        if isinstance(item, Slider):
            item.rect = pygame.Rect(0, 0, 400, 12)
            item.rect.center = (r.centerx, r.bottom - 15)
        return r

    def handle_event(self, event):
        if event.type == pygame.MOUSEWHEEL:
            top = max(0, len(self.rows) * self.ROW - self.view.height)
            self.scroll = max(0, min(self.scroll - event.y * 40, top))
        if event.type == pygame.MOUSEBUTTONDOWN and not self.view.collidepoint(event.pos):
            return
        for i, item in enumerate(self.rows):
            r = self._place(i, item)
            if isinstance(item, Slider):
                item.handle_event(event)
            elif (isinstance(item, tuple) and event.type == pygame.MOUSEBUTTONDOWN
                  and event.button == 1 and r.collidepoint(event.pos)):
                item[1]()
                break

    def draw(self, surface):
        surface.set_clip(self.view)
        for i, item in enumerate(self.rows):
            r = self._place(i, item)
            if isinstance(item, Slider):
                item.draw(surface)
            elif isinstance(item, tuple):
                hover = r.collidepoint(pygame.mouse.get_pos())
                pygame.draw.rect(surface, (40, 40, 160) if hover else (20, 20, 80), r, border_radius=8)
                pygame.draw.rect(surface, (255, 255, 0), r, 2, border_radius=8)
                t = self.font.render(item[0], True, (255, 255, 255))
                surface.blit(t, t.get_rect(center=r.center))
            else:
                t = self.font.render(item, True, (255, 255, 0))
                surface.blit(t, t.get_rect(center=r.center))
        surface.set_clip(None)


def _load_tile(value: int) -> pygame.Surface:
    """Load tile image for a wall value 0-15, blank if missing."""
    try:
        img = pygame.image.load(f"assets/tile_{value:x}.png").convert_alpha()
        img = pygame.transform.scale(img, (TILE, TILE))
        img.fill((60, 60, 200), special_flags=pygame.BLEND_RGB_MAX)
        return img
    except (pygame.error, FileNotFoundError):
        print(f"Warning: missing tile_{value:x}.png")
        return pygame.Surface((TILE, TILE), pygame.SRCALPHA)

def load_map(hex_map: list) -> list[list[pygame.Surface]]:
    """Turn the maze into a 2D list of tile images."""
    cache: dict[int, pygame.Surface] = {}
    images: list[list[pygame.Surface]] = []
    for row in hex_map:
        images_row = []
        for cell in row:
            value = int(cell, 16) if isinstance(cell, str) else int(cell)
            if value not in cache:
                cache[value] = _load_tile(value)
            images_row.append(cache[value])
        images.append(images_row)
    return images



if __name__ == "__main__":
    try:
        maze_gen = MazeGenerator(size=(21, 12))
        maze_gen.generate()
        maze = maze_gen.maze
    except Exception as err:  
        print(f"Error: maze generation failed: {err}")
        sys.exit(1)
    board = ScoreBoard()
    board.set_index()
    screen = Renderer(board)
    try:
        screen.map_im = load_map(maze)
    except (ValueError, TypeError) as err:
        print(f"Error: invalid maze data: {err}")
        sys.exit(1)
    screen.run()