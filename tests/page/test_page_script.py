from playwright.sync_api import Page

from lector.safari import page_script


def test_compiled_page_script_defines_the_global_in_webkit(page: Page) -> None:
    page.set_content("<!doctype html><title>fixture</title><p>One sentence.</p>")
    page.add_script_tag(content=page_script())
    assert page.evaluate("window.__lector.version") == "0.1.0"
