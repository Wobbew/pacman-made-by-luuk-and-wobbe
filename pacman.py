import datetime
import json
import pygame
from dataclasses import dataclass, asdict


@dataclass
class Score:
    score: int
    name: str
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

    def sorted(self, key="date", reverse=False):
        if key == "date":
            return sorted(
                self.scores,
                key=lambda s: datetime.datetime.fromisoformat(s["date"]),
                reverse=reverse,
            )
        if key in ("score", "name"):
            return sorted(self.scores, key=lambda s: s[key], reverse=reverse)
        raise ValueError(f"Unknown sort key: {key!r}")

    def search(self, prefix=""):
        prefix = prefix.lower()
        return [s for s in self.scores if s["name"].lower().startswith(prefix)]

from typing import Callable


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

    def __init__(self, scores: ScoreBoard) -> None:
        pygame.init()
        self.screen = pygame.display.set_mode(
            (self.WIDTH, self.HEIGHT), pygame.FULLSCREEN | pygame.SCALED
        )
        ...
        self.clock = pygame.time.Clock()
        self.running = True
        self.scores = scores
        self.game_state = "start_menu"
        self.font = pygame.font.Font(None, 48)
        self.buttons: dict[str, list[Button]] = {}
        self._build_buttons()

    def _set_state(self, state: str) -> None:
        self.game_state = state

    def _quit(self) -> None:
        self.running = False

    def _make_button(self, text: str, y: int, x: int,
                     action: Callable[[], None]) -> Button:
        rect = pygame.Rect(0, 0, 400, 60)
        rect.center = (x, y)
        return Button(text, rect, self.font, action)

    def _build_buttons(self) -> None:
        cx = self.WIDTH // 2
        self.buttons["start_menu"] = [
            self._make_button("Start Game", 380, cx,
                              lambda: self._set_state("playing")),
            self._make_button("More Highscores", 650, self.WIDTH // 1.2,
                              lambda: self._set_state("highscores")),
            self._make_button("Instructions", 460, cx,
                              lambda: self._set_state("instructions")),
            self._make_button("Exit", 540, cx, self._quit),
        ]
        back = self._make_button("Back", 650, cx,
                                 lambda: self._set_state("start_menu"))
        self.buttons["highscores"] = [back]
        self.buttons["instructions"] = [back]
        self.buttons["playing"] = []

    def run(self) -> None:
        while self.running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.running = False
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        self._quit()

                for button in self.buttons.get(self.game_state, []):
                    button.handle_event(event)

            self.screen.fill((0, 4, 6))
            if self.game_state == "highscores":
                # self._draw_highscores()
                pass
            elif self.game_state == "start_menu":
                self._draw_highscores_top()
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
            self.screen.blit(label, label.get_rect(center=(self.WIDTH // 1.2, 100 + i * 45)))


if __name__ == "__main__":
    board = ScoreBoard()
    screen = Renderer(board)
    for s in board.search("l"):
        print(s["name"])
    for s in board.sorted("score", reverse=True):
        print(s["name"], s["score"])
    screen.run()

