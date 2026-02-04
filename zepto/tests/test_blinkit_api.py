
import pytest
import asyncio
from scrapers.blinkit import BlinkitScraper
from scrapers.models import ProductItem

@pytest.mark.asyncio
async def test_live_categories_and_products():
    """
    Live test against Blinkit API.
    Requires internet connection.
    Verifies that the API schemas haven't fundamentally changed.
    """
    scraper = BlinkitScraper(headless=True)
    try:
        await scraper.start()
        
        # Test 1: Categories
        print("\nFetching categories...")
        categories = await scraper.get_categories_api()
        assert len(categories) > 0, "Live API should return categories"
        
        # Validate structure of first category
        l0 = categories[0]
        assert 'id' in l0, "Category should have 'id'"
        assert 'name' in l0, "Category should have 'name'"
        
        # Test 2: Products from a valid subcategory
        # Find a category with subcategories
        target_l0 = None
        target_l1 = None
        
        for cat in categories:
            if cat.get('subCategories'):
                target_l0 = cat
                target_l1 = cat['subCategories'][0]
                break
        
        if target_l0 and target_l1:
            l0_id = target_l0['id']
            l1_id = target_l1['id']
            print(f"Testing Category: {target_l0['name']} -> {target_l1['name']} (IDs: {l0_id}/{l1_id})")
            
            # Construct URL (mimicking what the scraper expects)
            # The scraper parses IDs from the URL: .../cid/{l0}/{l1}
            # The real URL might be different, but the scraper logic relies on this pattern or similar.
            # Real Blinkit URL example: /cn/vegetables-fruits/cid/1487/1489
            
            # We construct a functional URL for the scraper's regex
            test_url = f"https://blinkit.com/cn/live-test/cid/{l0_id}/{l1_id}"
            
            products = await scraper.scrape_products_api(category_url=test_url, pincode="560048")
            
            # We don't assert length > 0 strictly because some cats might be empty or out of zone, 
            # but usually they return something. We check type and structure if items exist.
            assert isinstance(products, list)
            if products:
                item = products[0]
                assert isinstance(item, ProductItem)
                assert item.Item_Name is not None
                print(f"Successfully scraped {len(products)} products. Sample: {item.Item_Name}")
            else:
                print("Warning: No products found (could be OOS or invalid pincode for this cat).")
                
        else:
            pytest.skip("No subcategories found in live API to test product scraping")

    except Exception as e:
        pytest.fail(f"Live integration failed: {e}")
    finally:
        await scraper.stop()
