"""What one of the spike's test apps runs: a single Apple event to Safari, so macOS asks for
(or uses) the Automation permission, then a line in results.log saying which variant ran,
how it was started, and what Safari answered. Error -1743 means the permission was refused."""

import os
import sys
import time
from pathlib import Path

from Foundation import NSAppleScript

LOG = Path(__file__).parent / "results.log"


def main() -> None:
    variant = sys.argv[1] if len(sys.argv) > 1 else "?"
    # The spike's LaunchAgents set this; an app opened from Finder or `open` doesn't have it.
    started_by = os.environ.get("LECTOR_SPIKE_START", "open")
    source = 'if application "Safari" is running then tell application "Safari" to return (count of windows) as text'
    result, error = NSAppleScript.alloc().initWithSource_(source).executeAndReturnError_(None)
    answer = (
        f"Safari answered {result.stringValue()!r}" if error is None
        else f"error {error.get('NSAppleScriptErrorNumber')}: {error.get('NSAppleScriptErrorMessage')}"
    )
    line = (
        f"{time.strftime('%H:%M:%S')}  {variant:14}  started by {started_by:7}  pid {os.getpid()} parent {os.getppid()}"
        f"  {answer}\n"
    )
    with LOG.open("a") as log:
        log.write(line)


if __name__ == "__main__":
    main()
