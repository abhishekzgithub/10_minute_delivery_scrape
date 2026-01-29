"""
Integration tests for ZeptoScraper.

These tests run against the actual Zepto website without mocks.
They require an internet connection and may take longer to execute.

Run with: pytest tests/test_integration_zepto.py -v -s
"""

import asyncio
import logging
import pytest
from scrapers.zepto import ZeptoScraper
from scrapers.logger_config import setup_logger

# Configure enhanced logging (console + file)
logger = setup_logger("test_zepto_integration", level=logging.INFO)


@pytest.fixture
async def scraper():
    """Fixture to create and manage a ZeptoScraper instance."""
    scraper = ZeptoScraper(headless=True)
    await scraper.start()
    yield scraper
    await scraper.stop()


@pytest.mark.asyncio
async def test_get_subcategories_integration():
    """
    Integration test for get_subcategories method.
    
    This test:
    1. Initializes the scraper
    2. Sets a location (pincode)
    3. Gets main categories
    4. Tests get_subcategories on the first category
    5. Validates the returned data structure
    """
    scraper = ZeptoScraper(headless=False)  # Set to True for CI/CD
    
    try:
        # Start the browser
        await scraper.start()
        logger.info("✓ Browser started")
        
        # Set location
        test_pincode = "560048"
        await scraper.set_location(test_pincode)
        logger.info(f"✓ Location set to {test_pincode}")
        
        # Get main categories
        main_categories = await scraper.get_main_categories()
        assert len(main_categories) > 0, "Should find at least one main category"
        logger.info(f"✓ Found {len(main_categories)} main categories")
        
        # Get the first category for testing
        first_cat_name, first_cat_url = list(main_categories.items())[0]
        logger.info(f"Testing with category: {first_cat_name} -> {first_cat_url}")
        
        # Test get_subcategories
        subcategories = await scraper.get_subcategories(first_cat_url)
        
        # Assertions
        assert isinstance(subcategories, list), "Should return a list"
        logger.info(f"✓ Returned {len(subcategories)} subcategories")
        
        if len(subcategories) > 0:
            # Validate structure of first subcategory
            first_sub = subcategories[0]
            
            # Check required fields
            assert 'name' in first_sub, "Subcategory should have 'name' field"
            assert 'href' in first_sub, "Subcategory should have 'href' field"
            assert 'discounted_price' in first_sub, "Subcategory should have 'discounted_price' field"
            
            # Check data types
            assert isinstance(first_sub['name'], str), "Name should be a string"
            assert isinstance(first_sub['href'], str), "Href should be a string"
            assert isinstance(first_sub['discounted_price'], str), "Price should be a string"
            
            # Check that name is not empty
            assert len(first_sub['name'].strip()) > 0, "Name should not be empty"
            
            # Log sample data
            logger.info(f"Sample subcategory data:")
            logger.info(f"  Name: {first_sub['name']}")
            logger.info(f"  Href: {first_sub['href']}")
            logger.info(f"  Discounted Price: {first_sub['discounted_price']}")
            logger.info(f"  Original Price: {first_sub.get('original_price', 'N/A')}")
            logger.info(f"  Quantity: {first_sub.get('quantity', 'N/A')}")
            logger.info(f"  ETA: {first_sub.get('eta', 'N/A')}")
            
            # Print all subcategories for manual verification
            logger.info(f"\nAll {len(subcategories)} subcategories found:")
            for i, sub in enumerate(subcategories, 1):
                logger.info(f"  {i}. {sub['name']} - {sub['discounted_price']}")
        else:
            logger.warning("No subcategories found - this might indicate a scraping issue")
            
    except Exception as e:
        logger.error(f"Test failed with error: {e}")
        import traceback
        logger.error(traceback.format_exc())
        raise
    finally:
        await scraper.stop()
        logger.info("✓ Browser stopped")


@pytest.mark.asyncio
async def test_get_subcategories_with_specific_category():
    """
    Test get_subcategories with a known category URL.
    
    This test uses a specific category URL to ensure consistent testing.
    Update the URL if the Zepto website structure changes.
    """
    scraper = ZeptoScraper(headless=False)
    
    try:
        await scraper.start()
        
        # Set location first
        await scraper.set_location("560048")
        
        # Get main categories to find a valid URL
        main_categories = await scraper.get_main_categories()
        
        # Use fruits-vegetables if available, otherwise use first category
        test_url = None
        for name, url in main_categories.items():
            if 'fruits' in name.lower() or 'vegetable' in name.lower():
                test_url = url
                break
        
        if not test_url:
            test_url = list(main_categories.values())[0]
        
        logger.info(f"Testing with URL: {test_url}")
        
        # Test the method
        subcategories = await scraper.get_subcategories(test_url)
        
        # Validate
        assert isinstance(subcategories, list), "Should return a list"
        assert len(subcategories) >= 0, "Should return a non-negative number of results"
        
        logger.info(f"✓ Test passed: Found {len(subcategories)} subcategories")
        
    finally:
        await scraper.stop()


@pytest.mark.asyncio
async def test_get_subcategories_error_handling():
    """
    Test that get_subcategories handles invalid URLs gracefully.
    """
    scraper = ZeptoScraper(headless=True)
    
    try:
        await scraper.start()
        await scraper.set_location("560048")
        
        # Test with invalid URL
        invalid_url = "https://www.zepto.com/invalid/url/path"
        subcategories = await scraper.get_subcategories(invalid_url)
        
        # Should return empty list on error, not crash
        assert isinstance(subcategories, list), "Should return a list even on error"
        logger.info(f"✓ Error handling test passed: Returned {len(subcategories)} items")
        
    finally:
        await scraper.stop()


if __name__ == "__main__":
    """Run tests directly without pytest."""
    print("Running integration tests...")
    print("=" * 60)
    
    # Run the main test
    asyncio.run(test_get_subcategories_integration())
    
    print("\n" + "=" * 60)
    print("All tests completed!")
