
import asyncio
import logging
import json
import re
import time
from typing import List, Dict
from .base import BaseScraper
from .models import ProductItem, AvailabilityResult
from playwright.async_api import TimeoutError

logger = logging.getLogger(__name__)

class BlinkitScraper(BaseScraper):
    def __init__(self, headless=False):
        super().__init__(headless)
        self.base_url = "https://blinkit.com/"
        self.delivery_eta = "N/A"

    async def start(self):
        await super().start()
        # Resource blocking for performance
        await self.page.route("**/*", self._handle_route)

    async def _handle_route(self, route):
        if route.request.resource_type in ["image", "media", "font"]:
            await route.abort()
        else:
            await route.continue_()

    async def scrape_categories_parallel(self, category_urls: List[str], pincode: str, concurrency: int = 4) -> List[dict]:
        """Scrapes multiple categories in parallel tabs within the same context."""
        semaphore = asyncio.Semaphore(concurrency)
        results = []

        async def scrape_single_tab(url):
            async with semaphore:
                page = await self.context.new_page()
                try:
                    # Minimal wait strategy
                    await page.goto(url, timeout=30000, wait_until='domcontentloaded')
                    
                    # Extract JSON directly (Reusing logic from scrape_assortment but customized for speed)
                    try:
                        next_data = await page.evaluate("window.__NEXT_DATA__")
                        if next_data:
                            # Parse directly efficiently
                            products = self._parse_next_data(next_data, pincode) # Need to refactor extraction logic
                            return products
                    except Exception as e:
                        logger.warning(f"Fast extract failed for {url}: {e}")
                        
                    # Fallback to slower scrape_assortment logic if needed, but better to duplicate for speed
                    # Or attach this page to self.page temporarily? No, standard logic relies on self.page
                    # We will just reuse the core extraction logic if we refactor it out.
                    
                    # For now, let's just use self.scrape_assortment BUT we need to support passing a 'page' object 
                    # to scrape_assortment. Currently scrape_assortment uses self.page.
                    # Plan: Refactor scrape_assortment to accept optional page argument.
                    return []
                except Exception as e:
                    logger.error(f"Tab scrape failed {url}: {e}")
                    return []
                finally:
                    await page.close()

        # WAIT. Modifying scrape_assortment is safer.
        # Let's first refactor scrape_assortment to take an optional page arg.
        return []

    # Placeholder - step 1 is refactoring scrape_assortment


    async def set_location(self, pincode: str):
        logger.info(f"Setting location to {pincode}")
        try:
            await self.page.goto(self.base_url, timeout=60000, wait_until='domcontentloaded')
            
            # Humanize: Scroll a bit to look real
            await self.human_scroll()

            # 1. Trigger Location Modal
            # Check if modal is ALREADY open (common on first load)
            
            # Define selectors first
            modal_input_xpath = "//input[@name='select-locality']"
            modal_input_fallback = "input[placeholder*='search'], input[placeholder*='delivery location']"
            
            modal_open = False
            try:
                if await self.page.is_visible(modal_input_xpath, timeout=2000):
                    logger.info("Location modal is already open (Primary XPath)")
                    modal_open = True
                    modal_input_selector = modal_input_xpath
                elif await self.page.is_visible(modal_input_fallback, timeout=2000):
                     logger.info("Location modal is already open (Fallback)")
                     modal_open = True
                     modal_input_selector = modal_input_fallback
            except: pass

            if not modal_open:
                logger.info("Clicking location trigger...")
                try:
                    # Random delay before clicking
                    await self.human_delay()
                    
                    # Strategy 1: Explicit "Delivery in" text (Most reliable)
                    if await self.page.is_visible("text=Delivery in"):
                        logger.info("Trigger: Found 'Delivery in' text")
                        await self.page.click("text=Delivery in", force=True)
                    
                    # Strategy 2: Location Bar class
                    elif await self.page.is_visible("div[class*='LocationBar__']"):
                        logger.info("Trigger: Found LocationBar class")
                        await self.page.click("div[class*='LocationBar__']", force=True)
                        
                    # Strategy 3: "detecting" or "location" text
                    elif await self.page.is_visible("text=detecting"):
                        await self.page.click("text=detecting", force=True)
                        
                    # Strategy 4: Fallback generic container in header
                    else:
                        logger.warning("Trigger: Using fallback header container")
                        await self.page.click("header div[class*='Container']", force=True)
                        
                except Exception as e:
                    logger.warning(f"Trigger click failed: {e}")

            # Wait for modal with smart wait
            # Refined selectors based on research
            # Primary: //input[@name='select-locality']
            # Fallback: input[placeholder*='search'], input[placeholder*='delivery location']
            
            try:
                # Try waiting for the specific XPath first
                try:
                     await self.page.wait_for_selector(modal_input_xpath, state="visible", timeout=10000)
                     modal_input_selector = modal_input_xpath
                except:
                     logger.warning("Primary XPath for location input not found, trying fallbacks...")
                     await self.page.wait_for_selector(modal_input_fallback, state="visible", timeout=10000)
                     modal_input_selector = modal_input_fallback

            except:
                logger.error("Could not find location input field in modal")
                raise Exception("Location modal did not open or input not found")
            
            # 2. Type pincode naturally
            logger.info(f"Typing pincode: {pincode}")
            try:
                # Ensure field is clear
                await self.page.click(modal_input_selector)
                await self.page.keyboard.press("Control+A")
                await self.page.keyboard.press("Backspace")
                await self.page.wait_for_timeout(500)
                
                await self.human_type(modal_input_selector, pincode)
                
                # 3. Wait for and click result
                logger.info("Waiting for suggestions...")
                
                # Strategy: Wait for the suggestion list container first
                list_selector = "div[class*='LocationSearchList']"
                await self.page.wait_for_selector(list_selector, timeout=10000)
                
                # Try to find the specific pincode in the suggestions
                # XPath to find a div containing the pincode text inside the suggestion list
                specific_suggestion = f"//div[contains(@class, 'LocationSearchList')]//div[contains(text(), '{pincode}')]"
                
                try:
                    await self.page.wait_for_selector(specific_suggestion, timeout=5000)
                    logger.info(f"Found exact match for {pincode}")
                    await self.page.click(specific_suggestion, force=True)
                except:
                    # Fallback: Click the first item if specific match fails
                    logger.warning(f"Specific match for {pincode} not found, clicking first suggestion")
                    await self.page.click(f"{list_selector} > div:nth-child(1)", force=True)
                
                # Wait for modal to close (input disappears)
                await self.page.wait_for_selector(modal_input_selector, state="hidden", timeout=8000)
                await self.page.wait_for_timeout(2000) # Settling time
                
            except Exception as e:
                logger.warning(f"Location input interaction failed: {e}")
            
            # 4. Extract Delivery ETA
            try:
                eta_el = await self.page.query_selector("div[class*='LocationBar__Title']")
                if eta_el:
                    text = await eta_el.inner_text()
                    logger.info(f"Raw ETA Text: '{text}'")
                    match = re.search(r'(\d+\s*minutes?|mins?)', text, re.IGNORECASE)
                    if match:
                        self.delivery_eta = match.group(1).lower()
                        logger.info(f"Captured Delivery ETA: {self.delivery_eta}")
                    else:
                        logger.warning(f"ETA regex mismatch. Keeping: {self.delivery_eta}")
                else:
                    logger.warning("ETA Element not found")
            except Exception as e:
                logger.warning(f"Could not extract ETA: {e}")
                
            logger.info("Location set successfully")
            
        except Exception as e:
            logger.error(f"Error setting location: {e}")
            try:
                await self.page.screenshot(path="error_blinkit_location.png")
            except: pass

    async def get_all_categories(self) -> List[str]:
        """
        Navigates to the homepage and extracts all category URLs.
        """
        logger.info("Extracting all categories from homepage...")
        categories = set()
        try:
            if self.page.url != self.base_url:
                await self.page.goto(self.base_url, timeout=60000, wait_until='domcontentloaded')
                await self.page.wait_for_timeout(3000)

            # Extract all links containing '/cn/'
            links = await self.page.evaluate('''() => {
                return Array.from(document.querySelectorAll('a'))
                    .map(a => a.href)
                    .filter(href => href.includes('/cn/'));
            }''')
            
            for link in links:
                categories.add(link)
                
            logger.info(f"Found {len(categories)} unique category links.")
            return list(categories)
        except Exception as e:
            logger.error(f"Error extracting categories: {e}")
            return []


                    
    def _extract_products_from_next_data(self, next_data: dict) -> Dict[str, dict]:
        """Helper to recursively find products in __NEXT_DATA__."""
        products_map = {}
        def find_products_recursive(data, collector):
            if isinstance(data, dict):
                if 'product_id' in data and ('name' in data or 'product_name' in data):
                    pid = str(data['product_id'])
                    if pid not in collector:
                        collector[pid] = data
                for k, v in data.items():
                    find_products_recursive(v, collector)
            elif isinstance(data, list):
                for item in data:
                    find_products_recursive(item, collector)
        
        find_products_recursive(next_data, products_map)
        return products_map

    async def scrape_categories_parallel(self, category_urls: List[str], pincode: str, concurrency: int = 4) -> List[dict]:
        """Scrapes multiple categories in parallel tabs within the same context."""
        semaphore = asyncio.Semaphore(concurrency)
        all_results = []
        
        async def scrape_single_tab(url):
            async with semaphore:
                page = await self.context.new_page()
                try:
                    # Minimal wait strategy: Block most things, wait for DOM
                    await page.route("**/*", self._handle_route)
                    
                    try:
                        await page.goto(url, timeout=30000, wait_until='domcontentloaded')
                    except Exception as e:
                        logger.warning(f"Nav failed {url}: {e}")
                        return []

                    # Fast Path: JSON
                    try:
                        next_data = await page.evaluate("window.__NEXT_DATA__")
                        if next_data:
                            products_map = self._extract_products_from_next_data(next_data)
                            items = []
                            for pid, pdata in products_map.items():
                                # Basic item construction (Simplified for speed)
                                item = {
                                    "pincode_input": pincode,
                                    "url": url,
                                    "category": "Assortment", # Placeholder
                                    "name": pdata.get('name', 'N/A'),
                                    "price": pdata.get('price', None),
                                    "mrp": pdata.get('mrp', None),
                                    "product_id": pid,
                                    "availability": "In Stock" if pdata.get('inventory', 0) > 0 else "Out of Stock",
                                    "scraped_at": time.strftime('%Y-%m-%d %H:%M:%S')
                                }
                                # Add other fields if available in pdata
                                if 'merchant' in pdata:
                                    item['merchant_id'] = pdata['merchant'].get('id')
                                items.append(item)
                            
                            logger.info(f"⚡ Fast-scraped {len(items)} items from {url}")
                            return items
                    except Exception as e:
                        logger.warning(f"Fast extract failed for {url}: {e}")
                    
                    return []
                except Exception as e:
                    logger.error(f"Tab scrape failed {url}: {e}")
                    return []
                finally:
                    await page.close()

        tasks = [scrape_single_tab(url) for url in category_urls]
        results = await asyncio.gather(*tasks)
        for r in results:
            all_results.extend(r)
            
        return all_results

    async def scrape_assortment(self, category_url: str, pincode: str = "N/A") -> List[ProductItem]:
        logger.info(f"Scraping assortment from {category_url}")
        results: List[ProductItem] = []
        
        # Extract category and subcategory from URL
        category = "N/A"
        subcategory = "N/A"
        try:
            parts = category_url.split('/cn/')
            if len(parts) > 1:
                path_parts = parts[1].split('/cid/')[0].split('/')
                if len(path_parts) >= 1:
                    category = path_parts[0].replace('-', ' ').title()
                if len(path_parts) >= 2:
                    subcategory = path_parts[1].replace('-', ' ').title()
        except:
            pass
        
        clicked_label = f"{category} > {subcategory}" if subcategory != "N/A" else category
        
        try:
            await self.page.goto(category_url, timeout=60000, wait_until="domcontentloaded")
            if self.page.url == self.base_url and "cid" in category_url:
                 logger.warning(f"Redirected to homepage. Category URL {category_url} might be invalid.")
                 return []

            await self.page.wait_for_timeout(3000)

            products_map = {}
            # 1. JSON Data Extraction Strategy (Primary)
            try:
                next_data = await self.page.evaluate("window.__NEXT_DATA__")
                if next_data:
                    products_map = self._extract_products_from_next_data(next_data)
            except Exception as e:
                logger.warning(f"NEXT_DATA extraction failed: {e}")

            # Fallback to Regex if NEXT_DATA didn't yield results
            if not products_map:
                content = await self.page.content()
                start_pattern = re.compile(r'\{"product_id"\s*:\s*"?\d+')
                decoder = json.JSONDecoder()
                
                for match in start_pattern.finditer(content):
                    try:
                        prod_obj, _ = decoder.raw_decode(content, match.start())
                        if isinstance(prod_obj, dict):
                            pid = str(prod_obj.get('product_id') or prod_obj.get('id'))
                            if pid and pid not in products_map:
                                products_map[pid] = prod_obj
                    except:
                        continue

            logger.info(f"Extracted {len(products_map)} unique products (Method: {'NEXT_DATA' if products_map else 'Regex/None'})")
            
            timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
            
            for pid, p in products_map.items():
                try:
                    name = p.get('product_name') or p.get('display_name') or "Unknown"
                    is_unavailable = p.get('unavailable_quantity') == 1 or p.get('inventory') == 0
                    
                    # Extract inventory/quantity if available
                    inventory = None
                    if 'inventory' in p and p['inventory'] is not None:
                        try:
                            inventory = int(p['inventory'])
                        except:
                            pass
                    
                    # Extract shelf life if available
                    shelf_life = None
                    if 'shelf_life' in p or 'shelf_life_hours' in p:
                        try:
                            shelf_life = int(p.get('shelf_life_hours') or p.get('shelf_life') or 0)
                            if shelf_life == 0:
                                shelf_life = None
                        except:
                            pass
                    
                    item: ProductItem = {
                        "platform": "blinkit",
                        "category": category,
                        "subcategory": subcategory,
                        "clicked_label": clicked_label,
                        "name": name,
                        "brand": p.get('brand') or "Unknown",
                        "base_product_id": pid,
                        "product_id": pid,
                        "group_id": p.get('group_id') or p.get('groupId'),
                        "merchant_type": p.get('merchant_type') or p.get('merchantType'),
                        "mrp": float(p.get('mrp', 0)),
                        "price": float(p.get('price', 0)),
                        "weight": p.get('unit') or p.get('quantity_info') or "N/A",
                        "shelf_life_in_hours": shelf_life,
                        "eta": self.delivery_eta, 
                        "availability": "Out of Stock" if is_unavailable else "In Stock",
                        "inventory": inventory,
                        "store_id": str(p.get('merchant_id') or "Unknown"),
                        "product_url": f"{self.base_url}prn/{name.lower().replace(' ', '-')}/prid/{pid}",
                        "image_url": p.get('image_url') or "N/A",
                        "scraped_at": timestamp,
                        "pincode_input": pincode,
                        "error": None,
                        "manufacturer_details": None,
                        "marketer_details": None,
                        "variant_count": None,
                        "variant_in_stock_count": None,
                        "seller_details": None
                    }
                    results.append(item)
                except Exception as e:
                    logger.warning(f"Skipping product {pid}: {e}")
                    continue

        except Exception as e:
            logger.error(f"Error scraping assortment: {e}")
            await self.page.screenshot(path="error_blinkit_assortment.png")
            
        return results

    async def scrape_availability(self, product_url: str) -> AvailabilityResult:
        logger.info(f"Scraping availability from {product_url}")
        
        result: AvailabilityResult = {
             "input_pincode": "",
             "url": product_url,
             "platform": "blinkit",
             "name": "N/A",
             "price": 0.0,
             "mrp": 0.0,
             "availability": "Unknown",
             "seller_details": None,
             "manufacturer_details": None,
             "marketer_details": None,
             "variant_count": None,
             "variant_in_stock_count": None,
             "inventory": None,
             "scraped_at": time.strftime("%Y-%m-%d %H:%M:%S"),
             "error": None
        }
        
        try:
            await self.page.goto(product_url, timeout=60000, wait_until="domcontentloaded")
            await self.page.wait_for_timeout(2000) # Stabilize
            
            # 1. Expand "Product Details" if necessary
            try:
                # Look for "See all details" or similar buttons
                see_more_btns = await self.page.query_selector_all("text='See all details'")
                for btn in see_more_btns:
                    if await btn.is_visible():
                        await btn.click()
                        await self.page.wait_for_timeout(1000)
            except: pass

            content = await self.page.content()
            
            # 2. JSON Strategy for Core Data
            normalized_content = content.replace(r'\"', '"').replace(r'\\', '\\')
            start_pattern = re.compile(r'\{"product_id":')
            decoder = json.JSONDecoder()
            
            target_data = None
            url_id_match = re.search(r'prid/(\d+)', product_url)
            
            if url_id_match:
                target_id = url_id_match.group(1)
                for match in start_pattern.finditer(normalized_content):
                    try:
                        p_data, _ = decoder.raw_decode(normalized_content, match.start())
                        if isinstance(p_data, dict) and str(p_data.get('product_id')) == target_id:
                            target_data = p_data
                            break
                    except: continue
            
            # Fill Core Data from JSON
            if target_data:
                result["name"] = target_data.get('name') or target_data.get('product_name') or target_data.get('display_name') or 'N/A'
                result["price"] = float(target_data.get('price', 0))
                result["mrp"] = float(target_data.get('mrp', 0))
                
                # Inventory
                inv = 0
                if 'inventory' in target_data:
                     inv = int(target_data.get('inventory') or 0)
                result["inventory"] = inv
                result["availability"] = "In Stock" if inv > 0 else "Out of Stock"
            else:
                # Fallback DOM for Core Data
                try:
                    name_el = await self.page.query_selector('h1')
                    if name_el: result["name"] = await name_el.inner_text()
                    # Add price element checks here if needed
                except: pass

            # 3. Extract Detailed Metadata (DOM Strategy)
            # Use specific text parsing for Manufacturer, Marketed By, etc.
            text_content = await self.page.inner_text("body")
            
            def extract_section(keyword):
                try:
                    # Logic: find text line with Keyword, extract following lines
                    match = re.search(f"{keyword}\\n(.*?)(?:\\n\\n|\\Z)", text_content, re.IGNORECASE | re.DOTALL)
                    if match:
                        return match.group(1).strip()
                except: pass
                return None

            result["manufacturer_details"] = extract_section("Manufacturer Details")
            result["marketer_details"] = extract_section("Marketed By")
            result["seller_details"] = extract_section("Seller Details") or extract_section("Sold By")  # Blinkit often uses "Sold By"

            # 4. Variant Analysis
            # Look for logic that indicates variants (e.g. weight buttons)
            # This is complex on single product page, often requires looking at "Pack Sizes" section
            try:
                # Common selector for variants
                variants = await self.page.query_selector_all("div[class*='PackSizeSelector']") 
                # Or just general buttons with weights
                if not variants:
                    # Fallback logic: check for "Select Unit" or similar
                    pass
                
                # If we assume the current product is one variant that is loaded
                # We can look for siblings in the JSON or DOM
                # For now, simplistic approach: "1" if no explicit selector found
                result["variant_count"] = 1
                result["variant_in_stock_count"] = 1 if result["availability"] == "In Stock" else 0
                
            except:
                pass
                
        except Exception as e:
            logger.error(f"Error scraping availability for {product_url}: {e}")
            result["error"] = str(e)
            
        return result

