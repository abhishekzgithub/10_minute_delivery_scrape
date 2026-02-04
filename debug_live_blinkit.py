
import asyncio
import logging
from zepto.scrapers.blinkit import BlinkitScraper

# Configure logging to show info
logging.basicConfig(level=logging.INFO)

async def test_live_api_integration():
    print("Starting Live Test...")
    try:
        # Use headless=False to see what happens if desired, but user didn't specify. 
        # Using True for now as in the original test.
        real_scraper = BlinkitScraper(headless=True)
        await real_scraper.start()
        
        # Test 1: Categories
        print("Fetching categories...")
        categories = await real_scraper.get_categories_api()
        print(f"Categories found: {len(categories)}")
        
        if not categories:
            print("No categories found!")
            return

        # Pick a valid category
        l0 = categories[0]
        l0_id = l0['id']
        subcats = l0.get('subCategories', [])
        
        if subcats:
            l1 = subcats[0]
            l1_id = l1['id']
            print(f"Testing Category: {l0['name']} -> {l1['name']} (L0: {l0_id}, L1: {l1_id})")
            
            # Construct URL
            dummy_url = f"https://blinkit.com/cn/dummy-category/cid/{l0_id}/{l1_id}"
            print(f"Scraping products from: {dummy_url}")
            
            products = await real_scraper.scrape_products_api(category_url=dummy_url, pincode="560048")
            print(f"Found {len(products)} products.")
            if products:
                print(f"Sample Product: {products[0]}")
            else:
                print("No products found.")
        else:
            print("No subcategories found in first category.")
            
    except Exception as e:
        print(f"Live integration failed: {e}")
        import traceback
        traceback.print_exc()
    finally:
        await real_scraper.stop()
        print("Scraper stopped.")

if __name__ == "__main__":
    asyncio.run(test_live_api_integration())
