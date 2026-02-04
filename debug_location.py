
import asyncio
import logging
import sys
from blinkit_scraper.scrapers.blinkit import BlinkitScraper

# Configure logging to file and stdout
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("debug_run.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

async def main():
    logger.info("Starting debug run...")
    scraper = BlinkitScraper(headless=True)
    try:
        logger.info("Initializing scraper...")
        await scraper.start()
        logger.info("Scraper started. Navigating/Setting location...")
        
        # We manually call set_location logic to debug if needed, but let's call the method first
        await scraper.set_location("400001") 
        logger.info("Location set successfully.")
        
    except Exception as e:
        logger.error(f"Test Failed: {e}")
    finally:
        logger.info("Closing browser...")
        if scraper.browser:
            await scraper.browser.close()
        logger.info("Browser closed.")

if __name__ == "__main__":
    asyncio.run(main())
