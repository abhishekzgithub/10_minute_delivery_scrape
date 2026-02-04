
import asyncio
import sys
import os
import traceback

# Ensure we can import from the current directory
sys.path.append(os.getcwd())

from blinkit_scraper.scrapers.blinkit import BlinkitScraper

async def main():
    try:
        with open("verification_result.txt", "w") as f:
            f.write("Running...\n")
            
        print("Initializing scraper...")
        scraper = BlinkitScraper(headless=False)
        
        print("Starting browser...")
        await scraper.start()
        
        print("Navigating to https://blinkit.com/ ...")
        await scraper.page.goto("https://blinkit.com/")
        
        with open("verification_result.txt", "w") as f:
            f.write("SUCCESS: Browser opened and navigated to Blinkit.\n")
            
        print("Success! Browser opened and page loaded.")
        print("Keeping open for 30 seconds...")
        await asyncio.sleep(30)
        
        await scraper.stop()
        print("Closed.")
    except Exception as e:
        with open("verification_result.txt", "w") as f:
            f.write(f"FAILURE: {e}\n{traceback.format_exc()}\n")
        print(f"Error: {e}")

if __name__ == "__main__":
    asyncio.run(main())
