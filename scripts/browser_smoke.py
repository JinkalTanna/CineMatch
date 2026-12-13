"""Exercise CineMatch in Chromium and optionally capture desktop/mobile screenshots."""
import argparse
from pathlib import Path
from uuid import uuid4

from playwright.sync_api import expect, sync_playwright


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:5000")
    parser.add_argument("--browser", help="Path to an installed Chromium binary")
    parser.add_argument("--screenshots", type=Path)
    args = parser.parse_args()
    base = args.url.rstrip("/")
    if args.screenshots:
        args.screenshots.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=args.browser)
        desktop = browser.new_context(viewport={"width": 1440, "height": 1000})
        page = desktop.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(base)
        expect(page).to_have_url(f"{base}/login")
        expect(page.get_by_role("link", name="Create an account")).to_be_visible()
        if args.screenshots:
            page.screenshot(path=args.screenshots / "landing.png")
        expect(page.get_by_role("navigation", name="Main navigation")).to_have_count(0)
        page.get_by_role("button", name="Toggle light or dark theme").click()
        expect(page.locator("html")).to_have_attribute("data-theme", "light")
        page.reload()
        expect(page.locator("html")).to_have_attribute("data-theme", "light")
        page.get_by_role("button", name="Toggle light or dark theme").click()
        page.get_by_role("link", name="Create an account").click()
        email = f"reader-{uuid4().hex[:8]}@example.com"
        page.get_by_label("Full name").fill("Demo Reader")
        page.locator("#email").fill(email)
        page.locator("#password").fill("test-password-long")
        page.get_by_label("Confirm password", exact=True).fill("test-password-long")
        page.get_by_role("button", name="Create account").click()
        expect(page).to_have_url(f"{base}/profiles")
        page.get_by_role("button", name="Watch").click()
        expect(page).to_have_url(f"{base}/dashboard")
        expect(page.get_by_role("heading", name="Recommended for you")).to_be_visible()
        page.locator("#nav-query").fill("quiet")
        expect(page.locator("#nav-suggest").get_by_text("The Quiet Orbit")).to_be_visible()
        page.get_by_role("button", name="Sign out").click()
        expect(page).to_have_url(f"{base}/login")
        page.locator("#email").fill(email)
        page.locator("#password").fill("test-password-long")
        page.get_by_role("button", name="Sign in").click()
        expect(page).to_have_url(f"{base}/profiles")
        page.get_by_role("button", name="Watch").click()
        expect(page).to_have_url(f"{base}/dashboard")
        if args.screenshots:
            page.screenshot(path=args.screenshots / "dashboard.png")
        page.goto(f"{base}/content/movie/2")
        page.get_by_role("button", name="Add to watchlist").click()
        expect(page.get_by_role("button", name="Remove from watchlist")).to_be_visible()
        page.get_by_role("button", name="Add to favourites").click()
        page.get_by_role("radio", name="5 stars").check()
        page.get_by_role("button", name="Save rating").click()
        expect(page.get_by_text("Your rating · 5/5")).to_be_visible()
        page.get_by_role("button", name="Mark as watched").click()
        page.goto(f"{base}/activity")
        expect(page.get_by_text("Movies watched")).to_be_visible()
        expect(page.get_by_text("Marked watched · The Last Signal")).to_be_visible()
        page.goto(f"{base}/recommendations")
        expect(page.get_by_role("link", name="View The Last Signal")).to_have_count(0)
        page.goto(f"{base}/watchlist")
        expect(page.get_by_role("heading", name="The Last Signal")).to_be_visible()
        page.goto(f"{base}/settings")
        page.locator("summary", has_text="Delete account").click()
        page.get_by_label("Enter your password").fill("test-password-long")
        page.get_by_label("Type DELETE to confirm").fill("DELETE")
        page.get_by_role("button", name="Delete account").click()
        expect(page.get_by_text("Your account was deleted.")).to_be_visible()
        desktop.close()
        mobile = browser.new_page(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
        mobile.goto(f"{base}/explore")
        assert mobile.evaluate("document.documentElement.scrollWidth === innerWidth")
        if args.screenshots:
            mobile.screenshot(path=args.screenshots / "mobile.png")
        mobile.get_by_role("button", name="Toggle navigation").click()
        mobile.get_by_role("navigation", name="Main navigation").get_by_role("link", name="TV Shows").click()
        expect(mobile).to_have_url(f"{base}/tv")
        assert mobile.evaluate("document.documentElement.scrollWidth === innerWidth")
        assert not errors, errors
        browser.close()
    print("Chromium smoke passed: desktop, 390 px mobile, search, theme, onboarding, library and account deletion.")


if __name__ == "__main__":
    main()
