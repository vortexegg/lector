import json
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager
from pathlib import Path

import numpy as np

from lector.core.player import BLOCK_FRAMES, Player
from lector.safari.contract import GONE, InitAnswer, TickState, parse_init

INIT_ANSWER = Path(__file__).parents[1] / "contract" / "init-answer.json"
# The contract example's answer, as the page script gives it for tests/page/fixtures/article.html.
ANSWER = parse_init(INIT_ANSWER.read_text(encoding="utf-8"))


class FakePage:
    """Stands in for the page script behind the bridge. It records the sentence each tick
    highlights, and answers each tick with the commands pressed since the last one."""

    def __init__(self, log: list[str] | None = None) -> None:
        self.highlighted: list[int] = []
        self.gone = False
        self.failure: Exception | None = None
        self.destroy_failure: Exception | None = None
        self._pressed: list[dict[str, object]] = []
        self._log = log if log is not None else []

    def press(self, *commands: dict[str, object]) -> None:
        self._pressed.extend(commands)

    def tick(self, state: TickState) -> str:
        if self.failure is not None:
            raise self.failure
        if self.gone:
            return GONE
        self.highlighted.append(state.current)
        answer, self._pressed = json.dumps(self._pressed), []
        return answer

    def destroy(self) -> None:
        self._log.append("destroy")
        if self.destroy_failure is not None:
            raise self.destroy_failure


class FakeTab(FakePage):
    """Stands in for a Safari tab: `start` answers as the page script would on its page, and
    `in_front` says whether its page is Safari's front tab, as `front` says."""

    def __init__(self, answer: InitAnswer = ANSWER, log: list[str] | None = None) -> None:
        super().__init__(log)
        self.answer = answer
        self.start_failure: Exception | None = None
        self.front = False
        self.front_failure: Exception | None = None

    def in_front(self) -> bool:
        if self.front_failure is not None:
            raise self.front_failure
        return self.front

    def start(self) -> InitAnswer:
        self._log.append("start")
        if self.start_failure is not None:
            raise self.start_failure
        return self.answer


def fake_output(log: list[str]) -> Callable[[Player], AbstractContextManager[None]]:
    """Stands in for `output`: calls the player's callback from its own thread, as the audio
    device does, about twenty times faster than real time."""

    @contextmanager
    def open_output(player: Player) -> Iterator[None]:
        stopped = threading.Event()

        def device() -> None:
            block = np.zeros((BLOCK_FRAMES, 1), np.float32)
            while not stopped.is_set():
                player.callback(block, BLOCK_FRAMES, None, None)
                time.sleep(0.001)

        thread = threading.Thread(target=device, daemon=True)
        thread.start()
        try:
            yield
        finally:
            stopped.set()
            thread.join()
            log.append("output closed")

    return open_output
