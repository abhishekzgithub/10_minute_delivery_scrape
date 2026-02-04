
import asyncio
import logging
from blinkit_scraper.scrapers.blinkit import BlinkitScraper

# Configure logging
logging.basicConfig(level=logging.INFO)

async def main():
    scraper = BlinkitScraper(headless=True) # Run headless for speed, or False to see it if needed (but we are in agent)
    try:
        await scraper.start()
        # Test with a known working pincode, e.g., for Mumbai or Delhi
        await scraper.set_location("400001") 
        print("Test Complete: Location set successfully.")
    except Exception as e:
        print(f"Test Failed: {e}")
        with open("error_log.txt", "w") as f:
            f.write(str(e))
    finally:
        if scraper.browser:
            await scraper.browser.close()

if __name__ == "__main__":
    asyncio.run(main())
