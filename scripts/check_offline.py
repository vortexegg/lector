"""Check that a warm `lector read` uses no network, during a real reading.

    uv run scripts/check_offline.py [lector read's options]

Runs `lector read` on the front Safari tab with a Python audit hook that sees every
hostname lookup and every connection the process makes, however brief, and lists them
when the reading ends. It exits 1 if there were any, and with `lector read`'s own status
otherwise. It prints its process id first, so `lsof` can watch the same process from
outside for anything native code does.
"""

import os
import socket
import sys
from collections.abc import Callable

# Audit events that look up a name or an address.
LOOKUPS = (
    "socket.getaddrinfo",
    "socket.gethostbyname",
    "socket.gethostbyaddr",
    "socket.getnameinfo",
)
# Audit events that reach an address, raised with the socket as their first argument.
SENDS = ("socket.connect", "socket.sendto", "socket.sendmsg")
INTERNET = (socket.AF_INET, socket.AF_INET6)


def network_use(event: str, args: tuple[object, ...]) -> str | None:
    """Describe an audit event that uses the network, or answer None. A connection to a
    local (Unix) socket isn't network use."""
    if event in LOOKUPS:
        return f"{event} {args!r}"
    if event in SENDS and getattr(args[0], "family", None) in INTERNET:
        return f"{event} {args[1]!r}"
    return None


def watch(run: Callable[[], int]) -> int:
    """Call `run` with every use of the network recorded, then report them. Answers 1 if
    there were any, otherwise `run`'s own status."""
    seen: list[str] = []

    def record(event: str, args: tuple[object, ...]) -> None:
        use = network_use(event, args)
        if use is not None:
            seen.append(use)

    # An audit hook can't be removed: it watches this process until it exits.
    sys.addaudithook(record)
    print(f"Watching process {os.getpid()} for network use.", flush=True)
    status = run()
    if not seen:
        print("No network use.")
        return status
    print(f"Network use ({len(seen)}):")
    for use in seen:
        print(f"  {use}")
    return 1


def read_front_tab() -> int:
    # Imported once the hook is in place, so nothing lector imports goes unwatched.
    from lector.cli import main

    return main(["read", *sys.argv[1:]])


if __name__ == "__main__":
    sys.exit(watch(read_front_tab))
