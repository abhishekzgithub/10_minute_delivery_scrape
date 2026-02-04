
import os
import sys

print(f"USERPROFILE: {os.environ.get('USERPROFILE')}")
print(f"HOME: {os.environ.get('HOME')}")

try:
    import playwright
    print("Playwright is installed.")
    from playwright.sync_api import sync_playwright
    print("Playwright sync_api imported.")
except ImportError:
    print("Playwright NOT installed.")
except Exception as e:
    print(f"Playwright error: {e}")
