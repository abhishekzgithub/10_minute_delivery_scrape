import asyncio
import logging
import json
import re
import time
import urllib.parse
from typing import List, Dict, Optional
from .base import BaseScraper
from .models import ProductItem

logger = logging.getLogger(__name__)

class InstamartScraper(BaseScraper):
    def __init__(self, headless=False):
        super().__init__(headless)
        self.base_url = "https://www.swiggy.com/instamart"
        self.store_id = None
        # Default storeId from user example, will try to override dynamically
        self.default_store_id = "1395434" 

    async def set_location(self, pincode: str):
        logger.info(f"Setting location to {pincode}")
        try:
            await self.page.goto(self.base_url, timeout=60000, wait_until='domcontentloaded')
            await self.human_delay()
            
            # Check if we are already logged in or location is set (url might have storeId)
            current_url = self.page.url
            if "storeId=" in current_url:
                logger.info("Location might already be set.")
            
            # 1. Click Location Search Trigger
            # Trying multiple potential selectors based on research and user feedback
            trigger_selectors = [
                "div[data-testid='search-location']",  # New explicit testid
                "div:has-text('Search for an area or address')", # User specific request
                "input[placeholder*='Search for area']",
                "div:has-text('Search for an area')",
                "span:has-text('Search for an area')",
                "div[data-testid='DEFAULT_ADDRESS_TITLE']" # Top bar trigger
            ]
            
            trigger_clicked = False
            for selector in trigger_selectors:
                try:
                    if await self.page.is_visible(selector):
                        await self.page.click(selector, force=True)
                        trigger_clicked = True
                        break
                except: continue
                
            if not trigger_clicked:
                # Try finding by text if exact selectors fail
                try:
                    await self.page.click(text="Search for an area or address", force=True)
                    trigger_clicked = True
                except:
                    logger.warning("Could not find location trigger by text.")

            # 2. Type Pincode
            # Input appears after clicking the trigger
            input_selector = "input[placeholder*='Search for area'], input[type='text']"
            try:
                await self.page.wait_for_selector(input_selector, state="visible", timeout=5000)
                await self.page.click(input_selector)
                
                # Clear and type
                await self.page.keyboard.press("Control+A")
                await self.page.keyboard.press("Backspace")
                await self.human_type(input_selector, pincode)
                
            except Exception as e:
                logger.error(f"Failed to type pincode: {e}")
                return

            # 3. Wait for and Select Result
            await self.human_delay(2.0, 3.0) # Wait for network
            
            # Select result containing pincode
            result_selector = f"div[class*='_1o0fB']:has-text('{pincode}')"
            try:
                # Try specific pincode match
                if await self.page.is_visible(result_selector):
                    await self.page.click(result_selector)
                else:
                    # Fallback to first result
                    logger.warning(f"Specific result for {pincode} not found, clicking first result.")
                    await self.page.click("div[class*='_1o0fB']", force=True)
            except Exception as e:
                logger.warning(f"Error selecting location result: {e}")

            # 4. Confirm Location (if applicable)
            try:
                confirm_btn = "button:has-text('Confirm Location')"
                if await self.page.is_visible(confirm_btn, timeout=5000):
                    await self.page.click(confirm_btn)
                    await self.page.wait_for_load_state('domcontentloaded')
            except:
                pass

            # 5. Extract Store ID
            await self.human_delay(2.0)
            self.store_id = await self._get_store_id()
            logger.info(f"Location set. Store ID: {self.store_id}")
            
        except Exception as e:
            logger.error(f"Error setting location: {e}")
            await self.page.screenshot(path="error_instamart_location.png")

    async def _get_store_id(self):
        """Attempts to extract storeId from URL or Window State"""
        # Try URL first
        url = self.page.url
        match = re.search(r'storeId=(\d+)', url)
        if match:
            return match.group(1)
        
        # Try Window State
        try:
            store_id = await self.page.evaluate('''() => {
                try {
                    if (window.__SWIGGY_INITIAL_STATE__ && window.__SWIGGY_INITIAL_STATE__.address) {
                        return window.__SWIGGY_INITIAL_STATE__.address.storeId;
                    }
                } catch(e) {}
                return null;
            }''')
            if store_id:
                return str(store_id)
        except:
            pass
            
        return self.default_store_id

    async def get_all_categories(self) -> List[str]:
        """Scrapes category names from homepage"""
        logger.info("Fetching categories...")
        categories = []
        try:
            # Wait for categories to load
            await self.page.wait_for_selector("div[class*='sc-']", timeout=10000)
            
            # Extract text from category elements
            # Based on research: div with class sc-*, no children, text length > 2
            categories = await self.page.evaluate('''() => {
                const els = Array.from(document.querySelectorAll('div[class*="sc-"]'));
                return els.filter(el => 
                    el.children.length === 0 && 
                    el.textContent.length > 2 && 
                    el.textContent.length < 50 &&
                    !['See All', '9 MINS', 'Hot deals', 'Share location', 'Search for an area', 'Add your location'].includes(el.textContent)
                ).map(el => el.textContent.trim());
            }''')
            
            # Filter duplicates
            categories = list(set(categories))
            logger.info(f"Found {len(categories)} categories: {categories}")
            return categories
        except Exception as e:
            logger.error(f"Error fetching categories: {e}")
            return []

    async def scrape_category_data(self, category_name: str, offset: int = 0) -> List[ProductItem]:
        """
        Fetches subcategory/product data using the internal API.
        """
        if not self.store_id:
            self.store_id = self.default_store_id
            
        encoded_category = urllib.parse.quote(category_name)
        api_url = (
            f"https://www.swiggy.com/instamart/category-listing?"
            f"categoryName={encoded_category}&"
            f"storeId={self.store_id}&"
            f"offset={offset}&"
            f"filterName=&"
            f"taxonomyType=Speciality%20taxonomy%201&"
            f"showAgeConsent=false"
        )
        
        logger.info(f"Fetching API: {api_url}")
        results = []
        
        try:
            # Use page.request to fetch API in context (cookies etc)
            response = await self.page.request.get(api_url)
            if response.status != 200:
                logger.error(f"API Failed with status {response.status}")
                return []
                
            data = await response.json()
            results = self._parse_api_response(data, category_name)
            
        except Exception as e:
            logger.error(f"API Request Failed: {e}")
        
        return results

    def _parse_api_response(self, data: Dict, category_name: str) -> List[ProductItem]:
        items = []
        try:
            # Recursive search for 'variations' or product objects in the JSON
            # Swiggy API structure can be complex (widgets -> data -> listings)
            
            products_map = {}
            
            def find_products(obj):
                if isinstance(obj, dict):
                    # Check for product signature
                    if 'product_id' in obj or 'productId' in obj:
                         # Normalize
                         pid = obj.get('product_id') or obj.get('productId')
                         if pid and pid not in products_map:
                             products_map[pid] = obj
                    
                    for k, v in obj.items():
                        find_products(v)
                elif isinstance(obj, list):
                    for item in obj:
                        find_products(item)
            
            find_products(data)
            
            timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
            
            for pid, p in products_map.items():
                try:
                    # Extraction Logic
                    name = p.get('name') or p.get('product_name') or p.get('display_name') or "Unknown"
                    mrp = float(p.get('mrp') or p.get('price') or 0)
                    # Swiggy price logic might differ (offer_price vs price)
                    price = float(p.get('offer_price') or p.get('price') or mrp)
                    
                    is_available = p.get('in_stock', True) # Assume true if key missing
                    if 'inventory' in p and p['inventory'] == 0:
                        is_available = False
                        
                    store_id = str(self.store_id)
                    
                    # Image
                    image_id = p.get('image') or p.get('images', [None])[0]
                    image_url = f"https://instamart-media-assets.swiggy.com/swiggy/image/upload/fl_lossy,f_auto,q_auto,h_600/{image_id}" if image_id else "N/A"

                    item: ProductItem = {
                        "platform": "instamart",
                        "category": category_name,
                        "subcategory": "N/A", # API often groups by widgets, tough to extract specific subcat unless in hierarchy
                        "clicked_label": category_name,
                        "name": name,
                        "brand": p.get('brand') or "Unknown",
                        "base_product_id": pid,
                        "product_id": pid,
                        "group_id": None,
                        "merchant_type": None,
                        "mrp": mrp,
                        "price": price,
                        "weight": p.get('weight') or p.get('quantity') or "N/A",
                        "shelf_life_in_hours": None,
                        "eta": "N/A",
                        "availability": "In Stock" if is_available else "Out of Stock",
                        "inventory": p.get('inventory'),
                        "store_id": store_id,
                        "product_url": f"https://www.swiggy.com/instamart/item/{pid}", # approximate URL
                        "image_url": image_url,
                        "scraped_at": timestamp,
                        "pincode_input": "560038" 
                    }
                    items.append(item)
                except Exception as e:
                    continue
                    
        except Exception as e:
            logger.error(f"Error parsing API response: {e}")
            
        logger.info(f"Parsed {len(items)} items from API for {category_name}")
        return items
