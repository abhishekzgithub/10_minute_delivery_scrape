import asyncio
import logging
import argparse
import pandas as pd
from scrapers.instamart import InstamartScraper

from scrapers.logger_config import setup_logger

# Setup enhanced logging
logger = setup_logger("instamart_scraper", log_dir="logs/instamart", level=logging.INFO)

async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pincode", type=str, default="560038", help="Pincode to set")
    parser.add_argument("--headless", action="store_true", help="Run headless")
    args = parser.parse_args()

    # Default to non-headless for visibility if not specified, or true? User usually wants headless.
    # But for debugging, False is better. The args.headless defaults to False if not present (action=store_true).
    scraper = InstamartScraper(headless=args.headless)
    
    try:
        await scraper.start()
        await scraper.set_location(args.pincode)
        
        # Get all categories
        categories = await scraper.get_all_categories()
        logger.info(f"Found {len(categories)} categories")
        
        all_products = []
        
        # Scrape a few categories to test the API
        for cat in categories[:3]: # Limit to 3 for test
            logger.info(f"Scraping category: {cat}")
            products = await scraper.scrape_category_data(cat)
            all_products.extend(products)
            # Brief delay between API calls
            await asyncio.sleep(2)
            
        if all_products:
            df = pd.DataFrame(all_products)
            filename = f"instamart_products_{args.pincode}.csv"
            df.to_csv(filename, index=False)
            logger.info(f"Saved {len(all_products)} products to {filename}")
        else:
            logger.warning("No products scraped")
            
    except Exception as e:
        logger.error(f"Error: {e}")
    finally:
        await scraper.stop()

if __name__ == "__main__":
    asyncio.run(main())
