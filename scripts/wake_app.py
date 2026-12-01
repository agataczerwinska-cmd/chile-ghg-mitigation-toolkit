"""Open the public calculator in a headless browser and wake it up if it is asleep.

Run by .github/workflows/keep-awake.yml. Exits with an error (so GitHub emails
the repo owner) when the app does not start, and saves a screenshot.
"""

import os
import re
import sys

from playwright.sync_api import sync_playwright

URL = os.environ.get("APP_URL", "https://chile-ghg-calculator.streamlit.app/")
WAKE_BUTTON = re.compile("get this app back up", re.I)
APP_READY = re.compile(r"Beta · (in development|en desarrollo)")  # badge shown on every page


def click_wake_button(page) -> bool:
    for frame in page.frames:  # the app runs inside an iframe on Streamlit Cloud
        button = frame.get_by_role("button", name=WAKE_BUTTON)
        if button.count():
            button.first.click()
            return True
    return False


def app_is_running(page) -> bool:
    return any(frame.get_by_text(APP_READY).count() for frame in page.frames)


with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page()
    page.goto(URL, wait_until="domcontentloaded", timeout=120_000)
    page.wait_for_timeout(8_000)
    if click_wake_button(page):
        print("App was asleep: clicked the wake-up button")
    else:
        print("No wake-up button: the app should be running")
    for _ in range(36):  # wait up to 6 minutes for the app to start
        if app_is_running(page):
            print("App is running")
            page.wait_for_timeout(15_000)  # stay connected a little so the visit counts
            browser.close()
            sys.exit(0)
        if click_wake_button(page):
            print("Clicked the wake-up button again")
        page.wait_for_timeout(10_000)
    page.screenshot(path="app.png", full_page=True)
    print("The app did not start: see the screenshot in the run's artifacts")
    browser.close()
    sys.exit(1)
