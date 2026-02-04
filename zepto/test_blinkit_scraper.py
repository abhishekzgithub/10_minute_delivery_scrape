
import asyncio
import logging
from scrapers.blinkit import BlinkitScraper

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def test_scraper():
    scraper = BlinkitScraper(headless=False) # Headful to see what happens
    try:
        await scraper.start()
        
        # 1. Set Location (Use a known working pincode)
        pincode = "560001" # Bangalore example, or user's preference
        await scraper.set_location(pincode)
        
        # 2. Get Categories (L0 -> L1)
        categories = await scraper.scrape_categories()
        logger.info(f"Found {len(categories)} categories")
        
        if categories:
            # Pick the first one
            first_cat = categories[0]
            logger.info(f"Testing subcategory: {first_cat}")
            
            sub_href = first_cat.get("href")
            if sub_href:
                products = await scraper.get_subcategories(sub_href)
                logger.info(f"Found {len(products)} products in {sub_href}")
                if products:
                    logger.info(f"First product sample: {products[0]}")
                else:
                    logger.warning("No products found in first subcategory.")
        
    except Exception as e:
        logger.error(f"Test failed: {e}")
    finally:
        await scraper.stop()

if __name__ == "__main__":
    asyncio.run(test_scraper())
