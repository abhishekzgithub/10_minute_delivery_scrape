
import asyncio
import logging
import json
import re
import time
from typing import List, Optional
from .base import BaseScraper
from .models import ProductItem
from .zepto_parsers import ZeptoParser
from .logger_config import get_logger
from urllib.parse import quote

logger = get_logger(__name__)

class ZeptoScraper(BaseScraper):
    """Scraper for Zepto.com grocery delivery platform.
    
    This scraper handles location setting, category discovery, and product data extraction
    from Zepto's website using Playwright for browser automation.
    
    Attributes:
        base_url (str): Base URL for Zepto website
        delivery_eta (str): Estimated delivery time for the selected location
        store_id (str): Store ID for the selected location
    """
    
    def __init__(self, headless=False):
        super().__init__(headless)
        self.base_url = "https://www.zepto.com"
        self.delivery_eta = "N/A"
        self.store_id = "N/A"
        self.clicked_label = "N/A"

    async def set_location(self, pincode: str):
        """Set the delivery location using a pincode.
        
        Implements Spec 1-4:
        - Navigates to Zepto.com
        - Opens location selector modal
        - Enters pincode
        - Selects the second location from dropdown using XPath
        
        Args:
            pincode (str): Indian postal code (e.g., '560048')
            
        Returns:
            None. Updates self.store_id and self.delivery_eta on success.
            
        Raises:
            Exception: Logs error if location selection fails, saves screenshot for debugging
        """
        logger.info(f"Setting location to {pincode}")
        try:
            await self.page.goto(self.base_url, timeout=60000, wait_until='domcontentloaded')
            await self.human_delay(3)

            # 1. Trigger Modal
            trigger_selector = "button[aria-label='Select Location']"
            try:
                await self.page.wait_for_selector(trigger_selector, timeout=10000)
                await self.page.click(trigger_selector, force=True)
                logger.info("✓ Clicked location trigger")
                await self.human_delay(2)
            except Exception as e:
                 logger.warning(f"Standard click failed: {e}, trying JS click...")
                 await self.page.evaluate(f"document.querySelector(\"{trigger_selector}\").click()")
                 await self.human_delay(2)

            # 2. Wait for input and type pincode
            await self.page.wait_for_selector("input[type='text']", timeout=10000)
            await self.human_delay(1)
            
            # Clear and type
            input_field = await self.page.query_selector("input[type='text']")
            await input_field.click()
            await input_field.fill("")  # Clear using fill
            await self.page.keyboard.type(pincode, delay=150)
            logger.info(f"✓ Typed pincode: {pincode}")
            await self.human_delay(4)  # Wait longer for dropdown

            # 3. Select location using XPath or data-testid (Spec 8)
            # Use the specific XPath to list all items and select the second one
            # Fallback to data-testid="address-search-container" if XPath fails
            logger.info("Attempting to select second location item (Spec 8)...")
            
            location_selected = False
            
            try:
                # Method 1: XPath from spec 8
                xpath = '//*[@id="zui-modal-undefined"]/div/div/div/div/div/div/div[2]/div/div[2]/div[2]'
                
                # Wait for the dropdown container to appear
                await self.human_delay(2)
                
                # Use JavaScript to find all location items and click the second one
                clicked = await self.page.evaluate(f"""
                    () => {{
                        // Method 1: Find the container using XPath
                        const xpath = '{xpath}';
                        let container = document.evaluate(
                            xpath,
                            document,
                            null,
                            XPathResult.FIRST_ORDERED_NODE_TYPE,
                            null
                        ).singleNodeValue;
                        
                        // Method 2: Fallback to data-testid if XPath fails
                        if (!container) {{
                            container = document.querySelector('[data-testid="address-search-container"]');
                            if (!container) {{
                                return {{ success: false, error: 'Container not found using XPath or data-testid', method: 'none' }};
                            }}
                        }}
                        
                        const method = container.getAttribute('data-testid') === 'address-search-container' ? 'data-testid' : 'xpath';
                        
                        // Get all child divs (location items)
                        const items = container.querySelectorAll('div');
                        
                        if (items.length < 2) {{
                            return {{ success: false, error: `Only ${{items.length}} items found, need at least 2`, method: method }};
                        }}
                        
                        // Get the text from element with class 'cIArQh' inside the selected item
                        const labelEl = items[1].querySelector('.cIArQh');
                        const selectedText = labelEl ? (labelEl.innerText || labelEl.textContent || '') : '';
                        
                        // Click the second item (index 1)
                        items[1].click();
                        
                        return {{ success: true, totalItems: items.length, selectedIndex: 1, method: method, selectedText: selectedText.trim() }};
                    }}
                """)
                
                if clicked.get('success'):
                    method_used = clicked.get('method', 'unknown')
                    self.clicked_label = clicked.get('selectedText', 'N/A')
                    logger.info(f"✓ Selected second location item (Spec 8) using {method_used}: {clicked.get('totalItems')} items found, selected index {clicked.get('selectedIndex')}")
                    logger.info(f"✓ Selected location text: {self.clicked_label}")
                    location_selected = True
                    await self.human_delay(4)
                else:
                    error_msg = clicked.get('error', 'Unknown error')
                    method_tried = clicked.get('method', 'unknown')
                    logger.error(f"Failed to select location using {method_tried}: {error_msg}")
                    
                    # Take screenshot for debugging
                    try:
                        await self.page.screenshot(path="location_selection_error.png")
                        logger.info("Screenshot saved to location_selection_error.png")
                    except:
                        pass
                    
                    # Fallback: try pressing Enter
                    logger.warning("Falling back to Enter key...")
                    await self.page.keyboard.press("Enter")
                    await self.human_delay(3)
                    
            except Exception as e:
                logger.error(f"Location selection methods failed: {e}")
                
                # Take screenshot for debugging
                try:
                    await self.page.screenshot(path="location_selection_error.png")
                    logger.info("Screenshot saved to location_selection_error.png")
                except:
                    pass
                
                # Fallback: try pressing Enter
                logger.warning("Falling back to Enter key...")
                await self.page.keyboard.press("Enter")
                await self.human_delay(3)

            # 4. Verify location was set and extract metadata
            await self.human_delay(2)
            content = await self.page.content()
            
            self.store_id = ZeptoParser.extract_store_id(content) or "N/A"
            self.delivery_eta = ZeptoParser.extract_eta(content) or "N/A"
            
            # Check if we're still on location selection (indicates failure)
            still_on_location = await self.page.query_selector("input[type='text'][placeholder*='Search'], input[type='text'][placeholder*='location']")
            if still_on_location:
                logger.error("⚠️  LOCATION NOT SET - Still on location selection screen!")
                try:
                    await self.page.screenshot(path="location_not_set.png")
                    logger.info("Screenshot saved to location_not_set.png")
                except:
                    pass
            else:
                logger.info(f"✓ Location confirmed: Store={self.store_id}, ETA={self.delivery_eta}, Label={self.clicked_label}")
                return self.clicked_label

        except Exception as e:
            logger.error(f"Error setting location: {e}")
            import traceback
            logger.error(traceback.format_exc())
            try:
                await self.page.screenshot(path="location_error.png")
                logger.info("Error screenshot saved to location_error.png")
            except:
                pass

    async def get_main_categories(self) -> List[str]:
        """Discover main category links from the homepage.
        
        Implements Spec 5 & 9:
        - Uses XPath to find all category links containing /cn/ and /cid/
        - Filters to unique category IDs (CIDs)
        - Adds 1-second delay as per Spec 8
        
        Returns:
            List[str]: List of unique main category URLs
            
        Example:
            >>> categories = await scraper.get_main_categories()
            >>> print(len(categories))
            15
        """
        logger.info("Extracting main category links using XPath...")
        await self.human_delay(1)  # Spec 8: 1-second delay
        
        try:
            links = self.page.locator(
                "//div[contains(@class,'embla__container')]//a"
            )

            items = await links.all()
            category_names_href = {}
            
            for link in items:
                try:
                    href = await link.get_attribute("href")
                    # Example href:
                    # /cn/fruits-vegetables/fruits-vegetables/cid/....
                    # or /pip/zepto-cafe/35185
                    parts = href.strip("/").split("/")
                    if parts[0] == "cn":
                        name = parts[1]  # fruits-vegetables
                    else:
                        name = parts[1]  # zepto-cafe, apparel-lifestyle, etc.

                    print(name, "->", href)
                    category_names_href[name] = "https://www.zepto.com" + href
                
                except Exception as e:
                    logger.error(f"Error extracting main categories: {e}")
                    continue
            logger.info(f"Found {len(category_names_href)} main categories using XPath")
            return category_names_href
        except Exception as e:
            logger.error(f"Error extracting main categories: {e}")
            return []

    async def get_subcategories(self, category_url: str) -> List[dict]:
        """Discover subcategories for a given category.
        
        
        Args:
            category_url (str): URL of the main category page
            
        Returns:
            List[dict]: List of product dictionaries with product data
            
        """
        
        logger.info(f"Finding subcategories for {category_url}")
        
        # Extract category and subcategory names from DOM breadcrumb
        breadcrumb_list = await self._get_cat_sub_from_url(category_url)
        logger.info(f"Extracted from breadcrumb: {breadcrumb_list}")
        
        all_results = []
        
        try:
            # breadcrumb_list is a list of dicts: [{"name": "Home", "href": "..."}, {"name": "Category", "href": "..."}, ...]
            # Skip the first item (usually "Home") and iterate through the rest
            if not breadcrumb_list or len(breadcrumb_list) < 2:
                logger.warning(f"No subcategories found in breadcrumb for {category_url}")
                return []
            
            # The main category is typically the second-to-last item
            # The subcategory is the last item
            for idx, breadcrumb_item in enumerate(breadcrumb_list):
                # Skip "Home" or first item
                if idx == 0 and breadcrumb_item.get("name", "") == "All":
                    continue
                
                subcat_name = breadcrumb_item.get("name", "Unknown")
                subcat_href = breadcrumb_item.get("href")
                
                if not subcat_href:
                    logger.warning(f"No href found for breadcrumb item: {breadcrumb_item}")
                    continue
                
                # Determine category name (parent breadcrumb item)
                if idx > 1:
                    cat_name = breadcrumb_list[idx - 1].get("name", "Unknown")
                else:
                    cat_name = subcat_name  # If it's the first real category, use itself
                
                try:    
                    logger.info(f"Navigating to subcategory: {subcat_name} -> {subcat_href}")
                    await self.page.goto(subcat_href, timeout=60000, wait_until='domcontentloaded')
                    await self.human_delay(2)   
                    cards = self.page.locator("//a[@class='B4vNQ']")
                    card_list = await cards.all()

                    results = []

                    for i, card in enumerate(card_list):
                        try:
                            href = await card.get_attribute("href")
                            logger.debug(f"Processing card {i+1}/{len(card_list)}: {href}")

                            name = await card.locator(
                                "xpath=.//div[@data-slot-id='ProductName']/span"
                            ).text_content()

                            disc_price = await card.locator(
                                "xpath=.//span[contains(@class,'cptQT7')]"
                            ).text_content()

                            # original price is optional
                            orig_locator = card.locator("xpath=.//span[contains(@class,'cx3iWL')]")
                            orig_price = (
                                await orig_locator.text_content()
                                if await orig_locator.count() > 0
                                else None
                            )

                            # quantity / weight
                            quantity = await self._get_quantity(card)

                            # ETA
                            eta_locator = card.locator(
                                "xpath=.//div[@data-slot-id='EtaInformation']"
                            )
                            eta = (
                                await eta_locator.text_content()
                                if await eta_locator.count() > 0
                                else None
                            )

                            # Check if product is out of stock
                            is_oos = await self._is_out_of_stock(card)
                            availability = "out_of_stock" if is_oos else "in_stock"

                            product_data = {
                                "url": href,  # Changed from 'href' to 'url' for consistency
                                "name": name.strip(),
                                "category": cat_name,
                                "subcategory": subcat_name,
                                "discounted_price": disc_price.strip(),
                                "original_price": orig_price.strip() if orig_price else None,
                                "quantity": quantity.strip() if quantity else None,
                                "eta": eta.strip() if eta else None,
                                "availability": availability,
                            }
                        
                            results.append(product_data)
                            logger.debug(f"Successfully parsed: {product_data['name']} - {product_data['discounted_price']}")
                        
                        except Exception as card_error:
                            logger.error(f"Error parsing card {i+1}/{len(card_list)}: {card_error}")
                            logger.exception(f"Full traceback for card {i+1}:")
                            continue
                    
                    logger.info(f"Successfully parsed {len(results)} products from {subcat_name}")
                    all_results.extend(results)
                    
                except Exception as e:
                    logger.exception(f"Error navigating to subcategory {subcat_name}: {e}")
                    continue

            logger.info(f"Successfully parsed {len(all_results)} total products from {category_url}")
            for r in all_results:
                print(r)
            return all_results
        except Exception as e:
            logger.error(f"Critical error in get_subcategories for {category_url}")
            logger.error(f"Error type: {type(e).__name__}")
            logger.error(f"Error message: {str(e)}")
            logger.exception("Full exception traceback:")
            return []

    async def _get_cat_sub_from_url(self, url: str):
        """Extract category and subcategory names from DOM breadcrumb navigation.
        
        Navigates to the URL and extracts all names from the breadcrumb element
        with class "no-scrollbar YBiB9".
        
        Args:
            url (str): Product or category URL to navigate to
            
        Returns:
            list: List of category/subcategory names extracted from breadcrumb
            
        Example:
            >>> names = await scraper._get_cat_sub_from_url('https://www.zepto.com/cn/fruits-vegetables/fresh-fruits/cid/123')
            >>> print(names)
            ['Home', 'Fruits & Vegetables', 'Fresh Fruits']
        """
        try:
            # Navigate to the URL
            logger.info(f"Navigating to {url} to extract categories")
            await self.page.goto(url, timeout=60000, wait_until='domcontentloaded')
            await self.human_delay(3)
            
            # Find the breadcrumb element with class "no-scrollbar YBiB9"
            breadcrumb_locator = self.page.locator("xpath=//div[contains(@class, 'no-scrollbar YBiB9')]")
            
            if await breadcrumb_locator.count() > 0:
                # Get all anchor tags and text elements within the breadcrumb
                names = []
                
                # Try to get all child elements (anchors and spans)
                items = breadcrumb_locator.locator("a")
                item_count = await items.count()
                
                logger.info(f"Found {item_count} breadcrumb items")
                
                for i in range(item_count):
                    try:
                        item = items.nth(i)
                        href = await item.get_attribute("href")
                        item_text = await item.text_content()
                        if item_text and item_text.strip():
                            names.append({"name":item_text.strip(),"href":self.base_url+href if href else href})
                            logger.debug(f"  [{i}] {item_text.strip()}")
                        else:
                            raise Exception("No text found")
                    except Exception as exc:
                        logger.exception("Error")
                        continue
                logger.info(f"Extracted {len(names)} category names: {names}")
                return names
                
        except Exception as e:
            logger.exception(f"Error extracting categories from DOM for {url}: {e}")
            return []
            
    async def _is_out_of_stock(self, card_locator) -> bool:
        """Check if a product card indicates the item is out of stock.
        
        Checks implemented:
        1. Specific HTML provided by user: <div class="crkgJt cOT13L cBYlm8" data-slot-id="SystemTag" data-mode="edlp">Sold out</div>
        2. Text "Sold out"
        3. Text "Out of Stock"
        
        Args:
            card_locator: Playwright locator for the product card
            
        Returns:
            bool: True if out of stock, False otherwise
        """
        try:
            # Check 1: User provided class/snippet
            # .crkgJt.cOT13L.cBYlm8
            user_specific_tag = card_locator.locator(".crkgJt.cOT13L.cBYlm8")
            if await user_specific_tag.count() > 0:
                text = await user_specific_tag.text_content()
                if text and "sold out" in text.lower():
                    return True
                    
            # Check 2: data-slot-id='SystemTag' with 'Sold out' text (more generic version of check 1)
            system_tag = card_locator.locator("[data-slot-id='SystemTag'][data-mode='edlp']")
            if await system_tag.count() > 0:
                text = await system_tag.text_content()
                if text and "sold out" in text.lower():
                    return True

            # Check 3: Generic Text "Sold out"
            if await card_locator.locator("text=Sold out").count() > 0:
                return True
                
            return False
            
        except Exception as e:
            # Log debug but don't fail the whole scrape for one OOS check
            logger.debug(f"Error checking OOS status: {e}")
            return False

    async def _get_quantity(self, card_locator) -> str:
        """Extract quantity/pack size from a product card.
        
        Tries to find quantity using:
        1. Specific slot ID and class: data-slot-id="PackSize" class="cyNbxx c0ZFba"
        2. Fallback regex/text search for g, kg, ml, l, pc, etc.
        
        Args:
            card_locator: Playwright locator for the product card
            
        Returns:
            str: Quantity text (e.g., "100 g") or None if not found
        """
        try:
            # Check 1: Specific slot and class provided by user
            # <div data-slot-id="PackSize" class="cyNbxx c0ZFba"><span>100 g</span></div>
            pack_size_locator = card_locator.locator("div[data-slot-id='PackSize'].cyNbxx.c0ZFba")
            if await pack_size_locator.count() > 0:
                text = await pack_size_locator.text_content()
                if text:
                    return text.strip()
            
            # Fallback: Original logic looking for units
            qty_locator = card_locator.locator(
                "xpath=.//span[contains(text(),'g') or contains(text(),'kg') or contains(text(),'ml') or contains(text(),'pc')]"
            )
            if await qty_locator.count() > 0:
                return await qty_locator.first.text_content()
                
            return None
            
        except Exception as e:
            logger.debug(f"Error extracting quantity: {e}")
            return None
    
    def _parse_cat_sub_from_url_path(self, url: str):
        """Fallback method: Parse category and subcategory from URL path.
        
        Args:
            url (str): Product or category URL
            
        Returns:
            tuple: (category_name, subcategory_name) both as strings
        """
        cat_name, sub_name = "Unknown", "Unknown"
        try:
            # Handle full URLs or paths
            path = url.split("zepto.com")[-1] if "zepto.com" in url else url
            if "/cn/" in path:
                parts = path.split("/cn/")[1].split("/")
                if len(parts) >= 2:
                    cat_name = parts[0].replace("-", " ").title()
                    sub_name = parts[1].replace("-", " ").title()
                elif len(parts) == 1:
                    cat_name = parts[0].replace("-", " ").title()
        except Exception as e:
            logger.debug(f"Parsing error for {url}: {e}")
        return (cat_name, sub_name)

    async def scrape_assortment(self, category_url: str, pincode: str = "N/A") -> List[ProductItem]:
        """Scrape all products from a category or subcategory page.
        
        Implements Spec 8, 9, 10:
        - Navigates to category URL with 1-second delays
        - Captures JSON and Flight/SSR responses
        - Parses product data using ZeptoParser
        - Returns data matching Pydantic schema (Spec 10)
        
        Args:
            category_url (str): URL of the category/subcategory to scrape
            pincode (str, optional): Pincode for location context. Defaults to "N/A".
            
        Returns:
            List[ProductItem]: List of product dictionaries with all fields from Spec 10
            
        Example:
            >>> products = await scraper.scrape_assortment('https://zepto.com/cn/fruits/scid/456', '560048')
            >>> print(len(products))
            50
        """
        logger.info(f"Scraping {category_url}")
        products: List[ProductItem] = []
        captured_data = []

        async def handle_response(response):
            try:
                url = response.url
                if response.status != 200: return
                
                # Check headers
                headers = {k.lower(): v.lower() for k, v in response.headers.items()}
                ct = headers.get("content-type", "")
                
                # Intercept logic: Target APIs, GraphQL, and Flight data
                is_target = any(x in url for x in ["/api/v1/", "/graphql", "/flight", "/ssr"])
                is_data_ct = any(x in ct for x in ["json", "text/plain", "x-component", "octet-stream"])
                
                if is_target or is_data_ct:
                    logger.debug(f"Intercepted {url} ({ct})")
                    
                    if "json" in ct or "/graphql" in url:
                        try:
                            data = await response.json()
                            captured_data.append({"type": "json", "data": data, "url": url})
                        except:
                            # Try text if json fails (GraphQL sometimes returns text/plain but valid JSON)
                            try:
                                text = await response.text()
                                if text.startswith("{") or text.startswith("["):
                                    data = json.loads(text)
                                    captured_data.append({"type": "json", "data": data, "url": url})
                            except: pass
                    elif "text/plain" in ct or "x-component" in ct or "octet-stream" in ct:
                        try:
                            text = await response.text()
                            if len(text) > 2000: # Lowered threshold significantly
                                captured_data.append({"type": "flight", "data": text, "url": url})
                        except: pass
            except Exception as e:
                logger.debug(f"Response handle error: {e}")

        self.page.on("response", handle_response)
        try:
            await self.human_delay(1)  # Spec 8: 1-second delay
            await self.page.goto(category_url, timeout=60000)
            await self.human_delay(1)  # Spec 8: 1-second delay after navigation
            await self.human_scroll()
        except Exception as e:
            logger.error(f"Nav error: {e}")
        finally:
             self.page.remove_listener("response", handle_response)

        def find_products_recursive(data):
            """Deeply search for product-like lists in JSON."""
            found_items = []
            if isinstance(data, dict):
                # Check for common product keys
                for key in ["products", "items", "skus", "recommendedProducts"]:
                    if key in data and isinstance(data[key], list):
                        found_items.extend(data[key])
                # Recurse
                for v in data.values():
                    found_items.extend(find_products_recursive(v))
            elif isinstance(data, list):
                for item in data:
                    if isinstance(item, dict) and any(k in item for k in ["id", "baseProductId", "productVariantId"]):
                         # Likely a product item directly in a list
                         found_items.append(item)
                    else:
                        found_items.extend(find_products_recursive(item))
            return found_items

        cat_name, sub_name = self._parse_cat_sub_from_url_path(category_url)


        # Process Captures
        for cap in captured_data:
            if cap["type"] == "json":
                items_to_check = find_products_recursive(cap["data"])
                
                # Check if we found nothing, try the whole object as a list
                if not items_to_check and isinstance(cap["data"], list):
                    items_to_check = cap["data"]

                for item in items_to_check:
                    if not isinstance(item, dict): continue
                    p = ZeptoParser.parse_product_from_dict(item, cat_name, sub_name, self.delivery_eta, self.store_id, pincode)
                    if p and not any(x['base_product_id'] == p['base_product_id'] for x in products):
                        products.append(p)
            
            elif cap["type"] == "flight":
                flight_prods = ZeptoParser.parse_flight_products(cap["data"], cat_name, sub_name, self.delivery_eta, self.store_id, pincode)
                for p in flight_prods:
                    if not any(x['base_product_id'] == p['base_product_id'] for x in products):
                        products.append(p)

        logger.info(f"✓ Found {len(products)} unique products for {sub_name}")
        return products

    async def scrape_availability(self, product_url: str, pincode: str = "N/A") -> List[ProductItem]:
        """Check product availability for a specific product URL.
        
        Implements Spec 8:
        - Sets location for the given pincode
        - Navigates to product page with 1-second delays
        - Extracts availability and pricing information
        
        Args:
            product_url (str): Direct URL to the product page
            pincode (str, optional): Pincode to check availability for. Defaults to "N/A".
            
        Returns:
            List[ProductItem]: List containing single product with availability data
            
        Example:
            >>> result = await scraper.scrape_availability('https://zepto.com/pn/tomato/pvid/123', '560048')
            >>> print(result[0]['availability'])
            'In Stock'
        """
        logger.info(f"Checking availability for {product_url}")
        await self.human_delay(1)  # Spec 8: 1-second delay
        try:
            await self.set_location(pincode)
            await self.page.goto(product_url, timeout=60000)
            await self.human_delay(1)  # Spec 8: 1-second delay after navigation
            
            # Hybrid DOM parsing
            try:
                name = await self.page.inner_text("h1")
            except:
                name = "Unknown"
                
            try:
                price_text = await self.page.inner_text("[data-testid='product-price']")
                price = price_text.replace("₹", "").strip()
            except:
                price = "N/A"
                
            try:
                mrp_text = await self.page.inner_text("[data-testid='product-mrp']")
                mrp = mrp_text.replace("₹", "").strip()
            except:
                mrp = price
            
            is_oos = await self.page.query_selector("text=Out of Stock")
            inventory = "0" if is_oos else "10+"
            
            try:
                pack_size = await self.page.inner_text("[data-testid='product-quantity']")
            except:
                pack_size = "N/A"

            return [{
                "Category": "Availability Check", "Subcategory": "Direct Link",
                "Item Name": name, "Brand": "Unknown", "Mrp": mrp, "Price": price,
                "Weight/pack_size": pack_size, "Delivery ETA": self.delivery_eta,
                "availability": "Out of Stock" if is_oos else "In Stock",
                "inventory": inventory, "store_id": self.store_id, "base_product_id": product_url,
                "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
                "pincode_input": pincode, "clicked_label": "Direct Link"
            }]
        except Exception as e:
            logger.error(f"Error scraping availability: {e}")
            return []


    async def scrape_assortment_fast(self, category_url: str, pincode: str = "N/A") -> List[ProductItem]:
        """Fast scrape using fetch API to get Flight data without full render.
        
        Alternative scraping method that uses browser's fetch API to retrieve
        Flight/SSR data directly without waiting for full page render.
        
        Args:
            category_url (str): URL of the category/subcategory to scrape
            pincode (str, optional): Pincode for location context. Defaults to "N/A".
            
        Returns:
            List[ProductItem]: List of product dictionaries parsed from Flight data
            
        Note:
            This method is faster but may miss products that are only in JSON responses.
            Use scrape_assortment() for complete data extraction.
        """
        logger.info(f"Fast Scraping {category_url}")
        content = await self.page.evaluate(f"""
            async () => {{
                const r = await fetch("{category_url}");
                return r.status == 200 ? await r.text() : null;
            }}
        """)
        if not content: return []
        
        cat_name, sub_name = self._parse_cat_sub_from_url_path(category_url)
        return ZeptoParser.parse_flight_products(content, cat_name, sub_name, self.delivery_eta, self.store_id, pincode)

