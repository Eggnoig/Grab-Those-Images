from playwright.sync_api import sync_playwright
import time
import os

# ~/.config/chromium/Default
CHROMIUM_PROFILE = "/home/siegmeyer/.config/chromium/Default"

TARGET_URL = "https://w10.1punchman.com/"

def main():
    if not os.path.isdir(CHROMIUM_PROFILE):
        raise RuntimeError(f"Chromium profile not found: {CHROMIUM_PROFILE}")

    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            user_data_dir=CHROMIUM_PROFILE,
            headless=False,  # MUST be False for Cloudflare
            timeout=180_000,
            args=[
                "--no-sandbox",
                "--disable-blink-features=AutomationControlled",
            ],
        )

        page = context.new_page()

        print("Opening site...")
        page.goto(TARGET_URL, wait_until="domcontentloaded", timeout=180_000)

        print("\nIf Cloudflare appears:")
        print("✔ Solve it manually in the browser window")
        print("✔ Wait until the page fully loads\n")

        # Give you time to solve Cloudflare
        time.sleep(15)

        cookies = context.cookies()
        cf_cookie = next((c for c in cookies if "cf" in c["name"].lower()), None)

        if cf_cookie:
            print("Cloudflare cookie detected:")
            print(f"   {cf_cookie['name']} = {cf_cookie['value'][:20]}...")
            print("Profile is verified and reusable.")
        else:
            print("Cloudflare cookie NOT found.")
            print("Solve the challenge and rerun this script.")

        print("\nBrowser will stay open.")
        print("Close it manually when done.")
        while True:
            time.sleep(1)

if __name__ == "__main__":
    main()
