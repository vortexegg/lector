"""The Safari side of Lector: the bridge and the injected page script."""

from importlib.resources import files


def page_script() -> str:
    """Returns the compiled page script, as installed alongside this package."""
    return files(__package__).joinpath("page_script.js").read_text(encoding="utf-8")
