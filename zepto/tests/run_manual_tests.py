
import asyncio
import sys
import os
from unittest.mock import AsyncMock

# Ensure we can import from parent directory
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))

from zepto.scrapers.blinkit import BlinkitScraper

async def run_tests():
    print("Starting Blinkit API Tests...")
    
    # Setup Scraper with Mocks
    scraper = BlinkitScraper(headless=True)
    scraper.page = AsyncMock()
    # scraper.page.request is no longer used for these calls
    
    # --- Test 1: Categories Parsing ---
    print("\n[Test 1] get_categories_api parsing")
    mock_response = {
        "config": {
            "categoriesList": [
                {"id": "1487", "name": "Vegetables & Fruits", "subCategories": []},
                {"id": "1", "name": "Dairy", "subCategories": [{"id": "2", "name": "Milk"}]}
            ]
        }
    }
    
    # Mocking page.evaluate to return the dict directly (as result of response.json())
    scraper.page.evaluate.return_value = mock_response
    
    categories = await scraper.get_categories_api()
    if len(categories) == 2 and categories[0]['name'] == "Vegetables & Fruits":
        print("PASS: Parsed categories correctly")
    else:
        print(f"FAIL: Expected 2 categories, got {len(categories)}")

    # --- Test 2: Product Scraping Pagination ---
    print("\n[Test 2] scrape_products_api pagination")
    
    # Page 1 Data
    page1_data = {
        "layout": [
            {
                "data": {
                    "product_id": "1001",
                    "name": "Test Product 1",
                    "price": "50",
                    "mrp": "60"
                }
            }
        ]
    }
    # Page 2 Empty (returns None or empty dict depending on logic, let's say null from fetch)
    page2_data = None 
    
    # scraper.page.evaluate will be called multiple times.
    # 1. Page 1 fetch -> returns page1_data
    # 2. Page 2 fetch -> returns None (simulating !response.ok or empty)
    
    scraper.page.evaluate.side_effect = [page1_data, page2_data] # Sequence of returns
    
    products = await scraper.scrape_products_api(1, 2, "560048")
    
    if len(products) == 1 and products[0].Item_Name == "Test Product 1":
        print("PASS: Pagination logic worked (1 product)")
    else:
        print(f"FAIL: Expected 1 product, got {len(products)}")

    # --- Test 3: Live Integration (Optional) ---
    print("\n[Test 3] Live API Integration (Real Network Call)")
    try:
        real_scraper = BlinkitScraper(headless=True)
        await real_scraper.start()
        
        # Warm up the session/cookies by visiting home page
        print("Visiting homepage to initialize session...")
        try:
            await real_scraper.page.goto(real_scraper.base_url, timeout=60000, wait_until='networkidle')
        except:
            print("Navigation timeout (networkidle), proceeding...")
            
        await real_scraper.human_delay(5) # Give extra time for any JS challenges
        
        cats = await real_scraper.get_categories_api()
        if len(cats) > 0:
            print(f"PASS: Live API returned {len(cats)} categories")
            
            # Initial L1 check
            l0 = cats[0]
            if l0.get('subCategories'):
                products = await real_scraper.scrape_products_api(l0['id'], l0['subCategories'][0]['id'], "560048")
                print(f"PASS: Live API returned {len(products)} products for {l0['name']}")
            else:
                print("SKIP: First category has no subcategories")
        else:
            print("FAIL: Live API returned 0 categories")
            
        await real_scraper.stop()
    except Exception as e:
        print(f"FAIL: Live test exception: {e}")

if __name__ == "__main__":
    asyncio.run(run_tests())
