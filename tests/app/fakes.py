import json

from lector.safari.contract import GONE, TickState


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
