print("Script starting...")
import asyncio
import logging
from scrapers.blinkit import BlinkitScraper
from scrapers.logger_config import setup_logger

# Setup logging
logger = setup_logger("verify_blinkit", log_dir="logs/verify", level=logging.INFO)

async def verify_fix():
    scraper = BlinkitScraper(headless=False)
    
    try:
        await scraper.start()
        
        # Test specific URL that was failing
        test_url = "/cn/fish-seafood/cid/4/1361" 
        logger.info(f"Testing navigation to {test_url}")
        
        products = await scraper.get_subcategories(test_url)
        
        if products:
             logger.info(f"SUCCESS: Scraped {len(products)} products without timeout.")
             for p in products[:3]:
                 logger.info(f"Sample: {p['name']} - {p['price']}")
        else:
             logger.warning("No products found, but no timeout either (or handled exception).")

    except Exception as e:
        logger.error(f"FAILURE: Scraper failed with error: {e}")
    finally:
        await scraper.stop()

if __name__ == "__main__":
    asyncio.run(verify_fix())
