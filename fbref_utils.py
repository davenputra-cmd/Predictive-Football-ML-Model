"""Helpers for loading FBref pages that may show a security interstitial."""

from __future__ import annotations

import time

from bs4 import BeautifulSoup
from selenium.common.exceptions import TimeoutException
from selenium.webdriver.common.by import By


def wait_for_fbref_standings(driver, timeout_seconds: int = 120) -> None:
    """Wait for the standings table, allowing a visible security check to finish."""
    selector = "table[id^='results'][id*='overall']"
    deadline = time.monotonic() + timeout_seconds
    challenge_announced = False

    while time.monotonic() < deadline:
        if driver.find_elements(By.CSS_SELECTOR, selector):
            return

        title = driver.title.lower()
        if "just a moment" in title and not challenge_announced:
            print(
                "FBref security verification detected. Complete any prompt in "
                f"the Chrome window; waiting up to {timeout_seconds} seconds..."
            )
            challenge_announced = True
        time.sleep(2)

    soup = BeautifulSoup(driver.page_source, "html.parser")
    preview = soup.get_text(" ", strip=True)[:300]
    raise TimeoutException(
        "FBref standings did not load. "
        f"title={driver.title!r}, url={driver.current_url!r}, "
        f"html_length={len(driver.page_source)}, preview={preview!r}"
    )
