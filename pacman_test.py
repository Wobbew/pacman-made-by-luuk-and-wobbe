import datetime
import json
import pygame
from dataclasses import dataclass, asdict
from typing import Callable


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
        self.game_style: str = "pacman"
        self.scroll = 0
        self.message = ""
        self.message_until = 0
        self.font = pygame.font.Font(None, 48)
        self.small_font = pygame.font.Font(None, 32)
        view = pygame.Rect(0, 0, 700, 520)
        view.center = (self.WIDTH // 2, 330)
        self.menu = ScrollMenu(view, self.small_font, self.font)

        self.menu.add_heading("options")
        self.menu.add_space()
        self.menu.add_heading("Sound options")
        self.menu.add_button("Pacman style", lambda: self._set_style("pacman"))
        self.menu.add_button("Retro style", lambda: self._set_style("retro"))
        self.menu.add_space()
        self.menu.add_heading("Player")
        self.default_name_box = self.menu.add_input("default name...")
        for n in range(1, 21):
            self.menu.add_button(f"Level {n}", lambda n=n: print("level", n))

        search_rect = pygame.Rect(0, 0, 400, 50)
        search_rect.center = (self.WIDTH // 2, 60)
        self.search_input = TextInput(search_rect, self.font)
        name_rect = pygame.Rect(0, 0, 400, 50)
        name_rect.center = (self.WIDTH // 2, self.HEIGHT // 2)
        self.name_input = TextInput(name_rect, self.font)
        self.name = ""
        self.buttons: dict[str, list[Button]] = {}
        self._build_buttons()

    def _set_state(self, state: str) -> None:
        self.game_state = state
        self.scroll = 0
        self.search_input.text = ""
        self.search_input.active = False
        self.name_input.text = ""
        self.name_input.active = (state == "name_menu")
        self.message = ""
        if state == "opsoins":
            self.menu.scroll = 0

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
            self._make_button("Start Game", 380, cx,
                              lambda: self._set_state("name_menu")),
            self._make_button("More Highscores", 650, self.WIDTH // 1.2,
                              lambda: self._set_state("highscores")),
            self._make_button("opsoins", 460, cx,
                              lambda: self._set_state("opsoins")),
            self._make_button("Exit", 540, cx, self._quit),
        ]
        back = self._make_button("Back", 650, cx,
                                 lambda: self._set_state("start_menu"))
        self.buttons["highscores"] = [back]
        self.buttons["opsoins"] = [
            back]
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
                elif self.game_state == "opsoins":
                    self.menu.handle_event(event)
                for button in self.buttons.get(self.game_state, []):
                    button.handle_event(event)

            self.screen.fill((0, 4, 6))
            if self.game_state == "highscores":
                self._highscores()
            elif self.game_state == "start_menu":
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
            elif self.game_state == "opsoins":
                self.menu.draw(self.screen) 
            for button in self.buttons.get(self.game_state, []):
                button.draw(self.screen)

            pygame.display.flip()
            self.clock.tick(60)

        pygame.quit()

    def _draw_highscores_top(self) -> None:
        top = self.scores.sorted("score", reverse=True)[:10]
        for i, s in enumerate(top):
            line = f"{i + 1}. {s['name']} - {s['score']} pts"
            label = self.font.render(line, True, (255, 255, 255))
            self.screen.blit(label, label.get_rect(center=(self.WIDTH // 1.2, 150 + i * 45)))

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

def wrap_text(text: str, font: pygame.font.Font, width: int) -> list[str]:
    """Split text into lines that fit within `width` pixels."""
    lines = []
    for paragraph in text.split("\n"):
        line = ""
        for word in paragraph.split(" "):
            test = f"{line} {word}".strip()
            if font.size(test)[0] <= width or not line:
                line = test
            else:
                lines.append(line)
                line = word
        lines.append(line)
    return lines


class Item:
    """Base class: something with a height that can draw and take events."""
    height = 0

    def draw(self, surface: pygame.Surface, rect: pygame.Rect) -> None:
        pass

    def handle_event(self, event: pygame.event.Event, rect: pygame.Rect) -> None:
        pass


class SpaceItem(Item):
    def __init__(self, height: int) -> None:
        self.height = height


class TextItem(Item):
    """Wrapped text. Works for headings and paragraphs."""

    def __init__(self, text, font, width, color=(255, 255, 255),
                 center=False, pad=6) -> None:
        self.font = font
        self.color = color
        self.center = center
        self.pad = pad
        self.lines = wrap_text(text, font, width)
        self.height = len(self.lines) * font.get_linesize() + pad * 2

    def draw(self, surface, rect) -> None:
        y = rect.y + self.pad
        for line in self.lines:
            label = self.font.render(line, True, self.color)
            pos = label.get_rect(midtop=(rect.centerx, y)) if self.center \
                else label.get_rect(topleft=(rect.x, y))
            surface.blit(label, pos)
            y += self.font.get_linesize()


class ButtonItem(Item):
    """Wraps your existing Button, moving it to the scrolled position."""

    def __init__(self, text, font, height, action) -> None:
        self.height = height
        self.button = Button(text, pygame.Rect(0, 0, 0, 0), font, action)

    def draw(self, surface, rect) -> None:
        self.button.rect = rect
        self.button.draw(surface)

    def handle_event(self, event, rect) -> None:
        self.button.rect = rect
        self.button.handle_event(event)


class InputItem(Item):
    """Wraps your existing TextInput."""

    def __init__(self, font, height, placeholder="type here...", max_length=10):
        self.height = height
        self.placeholder = placeholder
        self.input = TextInput(pygame.Rect(0, 0, 0, 0), font, max_length)

    def draw(self, surface, rect) -> None:
        self.input.rect = rect
        self.input.draw(surface, self.placeholder)

    def handle_event(self, event, rect) -> None:
        self.input.rect = rect
        self.input.handle_event(event)


class ScrollMenu:
    """A scrollable column of mixed items, clipped to a view rectangle."""

    STEP = 60
    BAR_W = 8

    def __init__(self, view: pygame.Rect, font, title_font, gap: int = 12):
        self.view = view
        self.font = font
        self.title_font = title_font
        self.gap = gap
        self.items: list[tuple[Item, int]] = []
        self.next_y = 0
        self.scroll = 0

    @property
    def inner_width(self) -> int:
        return self.view.width - self.BAR_W - 20

    def _add(self, item: Item) -> Item:
        self.items.append((item, self.next_y))
        self.next_y += item.height + self.gap
        return item

    # Convenience adders
    def add_heading(self, text, color=(255, 255, 0)):
        return self._add(TextItem(text, self.title_font, self.inner_width,
                                  color, center=True))

    def add_text(self, text, color=(255, 255, 255)):
        return self._add(TextItem(text, self.font, self.inner_width, color))

    def add_button(self, text, action, height=60):
        return self._add(ButtonItem(text, self.font, height, action))

    def add_input(self, placeholder="type here...", height=50, max_length=10):
        return self._add(InputItem(self.font, height, placeholder, max_length))

    def add_space(self, height=30):
        return self._add(SpaceItem(height))

    # Geometry
    @property
    def content_height(self) -> int:
        return max(0, self.next_y - self.gap)

    def _clamp(self) -> None:
        max_scroll = max(0, self.content_height - self.view.height)
        self.scroll = max(0, min(self.scroll, max_scroll))

    def _rect_for(self, item: Item, y: int) -> pygame.Rect:
        return pygame.Rect(self.view.x, self.view.y + y - self.scroll,
                           self.inner_width, item.height)

    def _typing(self) -> bool:
        return any(isinstance(i, InputItem) and i.input.active
                   for i, _ in self.items)

    # Loop hooks
    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.MOUSEWHEEL:
            if self.view.collidepoint(pygame.mouse.get_pos()):
                self.scroll -= event.y * self.STEP
        elif event.type == pygame.KEYDOWN and not self._typing():
            if event.key == pygame.K_DOWN:
                self.scroll += self.STEP
            elif event.key == pygame.K_UP:
                self.scroll -= self.STEP
            elif event.key == pygame.K_PAGEDOWN:
                self.scroll += self.view.height
            elif event.key == pygame.K_PAGEUP:
                self.scroll -= self.view.height
        self._clamp()

        # Mouse events only count inside the view; keys go to every item
        # (only active text boxes react to them)
        if event.type == pygame.MOUSEBUTTONDOWN and \
                not self.view.collidepoint(event.pos):
            return
        for item, y in self.items:
            item.handle_event(event, self._rect_for(item, y))

    def draw(self, surface: pygame.Surface) -> None:
        surface.set_clip(self.view)
        for item, y in self.items:
            rect = self._rect_for(item, y)
            if rect.colliderect(self.view):
                item.draw(surface, rect)
        surface.set_clip(None)

        if self.content_height > self.view.height:
            track = pygame.Rect(self.view.right - self.BAR_W, self.view.top,
                                self.BAR_W, self.view.height)
            pygame.draw.rect(surface, (40, 40, 60), track, border_radius=4)
            thumb_h = max(30, int(track.height * self.view.height
                                  / self.content_height))
            max_scroll = self.content_height - self.view.height
            thumb_y = track.top + (track.height - thumb_h) * self.scroll / max_scroll
            pygame.draw.rect(surface, (255, 255, 0),
                             (track.x, thumb_y, track.width, thumb_h),
                             border_radius=4)

if __name__ == "__main__":
    maze_gen = MazeGenerator(width=20, height=20)
    maze_grid = maze_gen.maze
    shortest_path = maze_gen.shortest_path

    print(f"Maze dimensions: {len(maze_grid[0])}x{len(maze_grid)}")
    print(f"Entry: {maze_gen.maze_entry}, Exit: {maze_gen.maze_exit}")
    print(f"Shortest path length: {len(shortest_path)}")
    board = ScoreBoard()
    board.set_index()
    screen = Renderer(board)
    screen.run()
    
