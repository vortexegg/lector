"""scripts/check_offline.py: what counts as network use, and what a watched run reports."""

import importlib.util
import socket
import subprocess
import sys
from pathlib import Path
from types import ModuleType

SCRIPT = Path(__file__).parents[1] / "scripts" / "check_offline.py"
# A run watched in a fresh interpreter, since an audit hook can't be removed once added.
# It does BODY, then answers 130, as `lector read` does after Ctrl-C.
WATCHED = """\
import importlib.util, socket, sys
spec = importlib.util.spec_from_file_location("check_offline", sys.argv[1])
script = importlib.util.module_from_spec(spec)
spec.loader.exec_module(script)
def run():
    BODY
    return 130
sys.exit(script.watch(run))
"""


def load_script() -> ModuleType:
    spec = importlib.util.spec_from_file_location("check_offline", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run_watched(body: str) -> subprocess.CompletedProcess[str]:
    code = WATCHED.replace("BODY", body)
    return subprocess.run([sys.executable, "-c", code, str(SCRIPT)], capture_output=True, text=True)


def test_a_hostname_lookup_is_network_use() -> None:
    use = load_script().network_use("socket.getaddrinfo", ("huggingface.co", 443, 0, 1, 6))
    assert use is not None and "huggingface.co" in use


def test_a_connection_to_an_internet_address_is_network_use() -> None:
    with socket.socket(socket.AF_INET6) as sock:
        use = load_script().network_use("socket.connect", (sock, ("::1", 443, 0, 0)))
    assert use is not None and "443" in use


def test_a_connection_to_a_local_socket_is_not() -> None:
    with socket.socket(socket.AF_UNIX) as sock:
        assert load_script().network_use("socket.connect", (sock, "/tmp/x.sock")) is None


def test_making_or_binding_a_socket_is_not() -> None:
    script = load_script()
    with socket.socket(socket.AF_INET) as sock:
        assert script.network_use("socket.__new__", (sock, 2, 1, 0)) is None
        assert script.network_use("socket.bind", (sock, ("127.0.0.1", 0))) is None
    assert script.network_use("open", ("notes.txt", "r", 0)) is None


def test_a_run_that_uses_the_network_is_reported_and_fails() -> None:
    result = run_watched("socket.getaddrinfo('127.0.0.1', 443)")
    assert result.returncode == 1
    lines = result.stdout.splitlines()
    assert lines[0].startswith("Watching process ")
    assert lines[1] == "Network use (1):"
    assert "127.0.0.1" in lines[2]


def test_a_run_that_does_not_keeps_its_own_exit_status() -> None:
    result = run_watched("socket.socketpair()")
    assert result.returncode == 130
    assert result.stdout.splitlines()[1:] == ["No network use."]
