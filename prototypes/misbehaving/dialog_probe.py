"""What Safari's `do JavaScript` does while the page shows a dialog. Run by the owner:

    uv run python prototypes/misbehaving/dialog_probe.py

It opens one Safari window on probe.html and leaves it open: scripts that closed their own
Safari window have closed the owner's other windows, so the owner closes it. Each step
raises a dialog in that window and calls the page in a different way, timing each call,
then asks the page which calls actually ran and when. The results are printed and saved
beside this file as dialog-probe-results.json.

Questions: does a call wait while an alert is up, and for how long; does AppleScript's
`with timeout` take fractions of a second; does an Apple event sent with a short timeout
come back on time; does a call that timed out still run once the dialog closes (it would
take the commands a tick drains); and does a "leave this page?" prompt behave the same.
"""

import json
import statistics
import sys
import time
from pathlib import Path
from typing import Any

from Foundation import NSAppleEventDescriptor, NSAppleEventSendDefaultOptions

from lector.safari.bridge import SafariError, literal, run_applescript

HERE = Path(__file__).parent
PAGE = (HERE / "probe.html").as_uri()
RESULTS = HERE / "dialog-probe-results.json"
EVENT_TIMEOUT_S = 0.2


def code(text: str) -> int:
    """A four-character Apple event code as a number."""
    return int.from_bytes(text.encode("ascii"), "big")


def specifier(want: str, container: Any, form: str, selector: Any) -> Any:
    record = NSAppleEventDescriptor.recordDescriptor()
    record.setDescriptor_forKeyword_(NSAppleEventDescriptor.descriptorWithTypeCode_(code(want)), code("want"))
    record.setDescriptor_forKeyword_(container, code("from"))
    record.setDescriptor_forKeyword_(NSAppleEventDescriptor.descriptorWithEnumCode_(code(form)), code("form"))
    record.setDescriptor_forKeyword_(selector, code("seld"))
    return record.coerceToDescriptorType_(code("obj "))


def tab_specifier(window_id: int, tab_index: int) -> Any:
    window = specifier(
        "cwin", NSAppleEventDescriptor.nullDescriptor(), "ID  ",
        NSAppleEventDescriptor.descriptorWithInt32_(window_id),
    )
    return specifier("bTab", window, "indx", NSAppleEventDescriptor.descriptorWithInt32_(tab_index))


class Probe:
    def __init__(self, window_id: int) -> None:
        self.window_id = window_id
        self.where = f"tab 1 of window id {window_id}"

    def applescript(self, script: str, timeout: str | None = None) -> str | None:
        source = f'tell application "Safari" to do JavaScript {literal(script)} in {self.where}'
        if timeout is not None:
            source = f"with timeout of {timeout} seconds\n{source}\nend timeout"
        return run_applescript(source)

    def event(self, script: str, timeout_s: float = EVENT_TIMEOUT_S) -> str | None:
        """Safari's `do JavaScript` as an Apple event built by hand, sent with a timeout."""
        safari = NSAppleEventDescriptor.descriptorWithBundleIdentifier_("com.apple.Safari")
        event = NSAppleEventDescriptor.appleEventWithEventClass_eventID_targetDescriptor_returnID_transactionID_(
            code("sfri"), code("dojs"), safari, -1, 0
        )
        event.setParamDescriptor_forKeyword_(NSAppleEventDescriptor.descriptorWithString_(script), code("----"))
        event.setParamDescriptor_forKeyword_(tab_specifier(self.window_id, 1), code("dcnm"))
        reply, error = event.sendEventWithOptions_timeout_error_(NSAppleEventSendDefaultOptions, timeout_s, None)
        if error is not None:
            raise SafariError(str(error.localizedDescription()), int(error.code()))
        number = reply.paramDescriptorForKeyword_(code("errn"))
        if number is not None and number.int32Value() != 0:
            raise SafariError("Safari answered an error", int(number.int32Value()))
        result = reply.paramDescriptorForKeyword_(code("----"))
        return None if result is None else result.stringValue()

    def dialog(self, kind: str, text: str) -> None:
        """Raise a dialog shortly after this call returns, so the call itself isn't held."""
        self.applescript(f"setTimeout(() => {kind}({json.dumps(text)}), 300); 'scheduled'")
        time.sleep(1.5)

    def hits(self) -> list[tuple[str, int]]:
        return json.loads(self.applescript("JSON.stringify(window.__probe.hits)") or "[]")

    def clear_hits(self) -> None:
        self.applescript("window.__probe.hits = []; 'cleared'")


def timed(label: str, call: Any) -> dict[str, Any]:
    started = time.time()
    try:
        answer, number, message = call(), None, None
    except SafariError as error:
        answer, number, message = None, error.number, str(error)
    ended = time.time()
    outcome = {
        "call": label,
        "sent_ms": round(started * 1000),
        "took_ms": round((ended - started) * 1000),
        "answer": answer,
        "error": number,
        "message": message,
    }
    print(f"    {label}: {outcome['took_ms']} ms, " + (f"answered {answer!r}" if number is None else f"error {number} ({message})"))
    return outcome


def save(results: dict[str, Any]) -> None:
    """Written after every step, so a run stopped part way keeps what it measured."""
    RESULTS.write_text(json.dumps(results, indent=2) + "\n")


def say(text: str) -> None:
    print(text, flush=True)


def wait_for_enter(text: str) -> str:
    return input(f"\n>>> {text} ").strip().lower()


def open_window() -> int:
    if run_applescript('return (application "Safari" is running) as text') != "true":
        sys.exit("Safari isn't running. Open it, then run the probe again.")
    def window_ids() -> set[int]:
        answer = run_applescript(
            "set AppleScript's text item delimiters to \",\"\n"
            'tell application "Safari" to set ids to id of every window\n'
            "return ids as text"
        )
        return {int(i) for i in (answer or "").split(",") if i.strip()}

    before = window_ids()
    run_applescript(f'tell application "Safari" to make new document with properties {{URL:{literal(PAGE)}}}')
    for _ in range(50):
        new = window_ids() - before
        if new:
            window_id = new.pop()
            # A window made this way has opened behind the owner's other windows, so bring
            # Safari and this window to the front. Nothing is closed.
            run_applescript(
                f'tell application "Safari"\nactivate\nset index of window id {window_id} to 1\nend tell'
            )
            return window_id
        time.sleep(0.1)
    sys.exit("The probe's window didn't appear.")


def main() -> None:
    say(__doc__.split("\n\n")[0])
    say("\nThe probe opens a Safari window now, and leaves it open for you to close at the end."
        " Please leave it open until the probe says it has finished.")
    probe = Probe(open_window())
    for _ in range(100):
        try:
            if probe.applescript("typeof window.__probe") == "object":
                break
        except SafariError:
            pass
        time.sleep(0.1)
    else:
        sys.exit("The probe page didn't load.")
    wait_for_enter(
        'Find the Safari window titled "Lector dialog probe" (it should be in front), then'
        " come back here and press Enter. The steps start after that."
    )
    results: dict[str, Any] = {"safari_window_id": probe.window_id}

    say("\nStep 0 (no dialog, nothing to do): how long each kind of call takes normally.")
    plain = [timed("applescript", lambda: probe.applescript("window.__probe.hit('baseline')"))["took_ms"] for _ in range(10)]
    probe.clear_hits()
    event = [timed("event", lambda: probe.event("window.__probe.hit('event baseline')")) for _ in range(10)]
    ran = sum(1 for name, _ in probe.hits() if name == "event baseline")
    events_work = ran == 10 and all(call["answer"] == "event baseline ran" for call in event)
    results["baseline_ms"] = {
        "applescript_median": statistics.median(plain),
        "event_median": statistics.median(call["took_ms"] for call in event),
        "event_calls_seen_by_the_page": ran,
    }
    say(f"    medians: AppleScript {statistics.median(plain)} ms,"
        f" Apple event {results['baseline_ms']['event_median']} ms; the page saw {ran} of 10 events")
    if not events_work:
        say("    The hand-built Apple event didn't run in the page, so steps 2 and 3 are skipped.")
        results["event_failure"] = event
    save(results)
    probe.clear_hits()

    say("\nStep 1: AppleScript's `with timeout`, of 1 second and then of 0.25 seconds.")
    probe.dialog("alert", "Lector probe, step 1. Leave this up until the terminal says to dismiss it.")
    say("    An alert should now be up. LEAVE IT UP; two calls are timing out.")
    calls = [
        timed("applescript, timeout 1 s", lambda: probe.applescript("window.__probe.hit('step1 1s')", "1")),
        timed("applescript, timeout 0.25 s", lambda: probe.applescript("window.__probe.hit('step1 0.25s')", "0.25")),
    ]
    wait_for_enter("NOW PRESS THE ALERT'S BUTTON (it may say Cancel), then come back here and press Enter.")
    dismissed = round(time.time() * 1000)
    time.sleep(0.5)
    results["step1"] = {"calls": calls, "dismissed_by_ms": dismissed, "hits": probe.hits()}
    save(results)
    probe.clear_hits()

    if not events_work:
        save(results)
        say(f"\nDone (steps 2 and 3 skipped). Results saved to {RESULTS}.")
        say("You can close the probe's Safari window now (it is titled \"Lector dialog probe\").")
        return

    say(f"\nStep 2: Apple events sent with a {EVENT_TIMEOUT_S} s timeout, six in a row, as ticks would.")
    probe.dialog("alert", "Lector probe, step 2. Leave this up until the terminal says to dismiss it.")
    say("    An alert should now be up. LEAVE IT UP; six calls are timing out.")
    calls = [timed(f"event {n}", lambda n=n: probe.event(f"window.__probe.hit('step2 tick {n}')")) for n in range(1, 7)]
    wait_for_enter("NOW PRESS THE ALERT'S BUTTON (it may say Cancel), then come back here and press Enter.")
    dismissed = round(time.time() * 1000)
    time.sleep(0.5)
    after = timed("event after the alert", lambda: probe.event("window.__probe.hit('step2 after')"))
    results["step2"] = {"calls": calls, "after": after, "dismissed_by_ms": dismissed, "hits": probe.hits()}
    save(results)
    probe.clear_hits()

    say("\nStep 3 (can be skipped): a \"leave this page?\" prompt.")
    say("    Safari only asks before leaving a page you've clicked in, so first CLICK ONCE in the")
    say("    probe page's text. The probe will then try to reload the page, which should ask.")
    if wait_for_enter("Click in the probe page, then come back and press Enter (or type s to skip).") == "s":
        results["step3"] = "skipped"
    else:
        probe.applescript(
            "window.onbeforeunload = (e) => { e.preventDefault(); e.returnValue = ''; };"
            " setTimeout(() => location.reload(), 300); 'armed'"
        )
        time.sleep(1.5)
        say("    A prompt asking whether to leave or reload should now be up. LEAVE IT UP.")
        calls = [timed(f"event {n}", lambda n=n: probe.event(f"window.__probe.hit('step3 tick {n}')")) for n in range(1, 4)]
        answer = wait_for_enter(
            "Did a prompt appear? Type y or n. If it did, choose the button that STAYS on the page"
            " (not Leave or Reload) before answering."
        )
        time.sleep(0.5)
        after = timed("event after the prompt", lambda: probe.event("window.__probe.hit('step3 after')"))
        hits = probe.hits() if after["error"] is None else []
        results["step3"] = {"prompt_seen": answer == "y", "calls": calls, "after": after, "hits": hits}

    save(results)
    say(f"\nDone. Results saved to {RESULTS}.")
    say("You can close the probe's Safari window now (it is titled \"Lector dialog probe\").")


if __name__ == "__main__":
    main()
