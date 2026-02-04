
import asyncio
import logging
import json
import re
import time
from typing import List, Optional
from .base import BaseScraper
from .models import ProductItem
from .blinkit_parsers import BlinkitParser
from .logger_config import get_logger

logger = get_logger(__name__)

class BlinkitScraper(BaseScraper):
    """Scraper for Blinkit.com grocery delivery platform.
    
    This scraper handles location setting, category discovery, and product data extraction
    from Blinkit's website using Playwright for browser automation,
    following the same structure as ZeptoScraper.
    """
    
    def __init__(self, headless=False):
        super().__init__(headless)
        self.base_url = "https://www.blinkit.com"
        self.cat_url="https://www.blinkit.com/categories"
        self.delivery_eta = "N/A"
        self.store_id = "N/A"
        self.clicked_label = "N/A"

    async def start(self):
        await super().start()
        # Resource blocking for performance (copied from Blinkit logic)
        await self.page.route("**/*", self._handle_route)

    async def _handle_route(self, route):
        # Allow images if required for some scraping, but generally block for speed
        # if route.request.resource_type in ["image", "media", "font"]:
        #     await route.abort()
        # else:
        await route.continue_()

    async def set_location(self, pincode: str):
        """Set the delivery location using a pincode.
        
        Adapted from blinkit_scraper logic.
        """
        logger.info(f"Setting location to {pincode}")
        try:
            await self.page.goto(self.base_url, timeout=60000, wait_until='domcontentloaded')
            await self.human_delay(3)
            await self.human_scroll()

            # 1. Trigger Location Modal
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
                    await self.human_delay(2)
                    if await self.page.is_visible("text=Delivery in"):
                        await self.page.click("text=Delivery in", force=True)
                    elif await self.page.is_visible("div[class*='LocationBar__']"):
                        await self.page.click("div[class*='LocationBar__']", force=True)
                    elif await self.page.is_visible("text=detecting"):
                        await self.page.click("text=detecting", force=True)
                    else:
                        logger.warning("Trigger: Using fallback header container")
                        await self.page.click("header div[class*='Container']", force=True)
                except Exception as e:
                    logger.warning(f"Trigger click failed: {e}")

            # Wait for modal input
            try:
                try:
                    await self.page.wait_for_selector(modal_input_xpath, state="visible", timeout=10000)
                    modal_input_selector = modal_input_xpath
                except:
                     logger.warning("Primary input not found, trying fallback...")
                     await self.page.wait_for_selector(modal_input_fallback, state="visible", timeout=10000)
                     modal_input_selector = modal_input_fallback
            except:
                raise Exception("Location modal did not open or input not found")
            
            # 2. Type pincode
            logger.info(f"Typing pincode: {pincode}")
            await self.page.click(modal_input_selector)
            await self.page.keyboard.press("Control+A")
            await self.page.keyboard.press("Backspace")
            await self.human_delay(0.5)
            await self.human_type(modal_input_selector, pincode)
            
            # 3. Wait for suggestion and click
            logger.info("Waiting for suggestions...")
            list_selector = "div[class*='LocationSearchList']"
            await self.page.wait_for_selector(list_selector, timeout=10000)
            
            specific_suggestion = f"//div[contains(@class, 'LocationSearchList')]//div[contains(text(), '{pincode}')]"
            try:
                await self.page.wait_for_selector(specific_suggestion, timeout=5000)
                logger.info(f"Found exact match for {pincode}")
                await self.page.click(specific_suggestion, force=True)
            except:
                logger.warning("Specific match not found, clicking first suggestion")
                await self.page.click(f"{list_selector} > div:nth-child(1)", force=True)
            
            await self.page.wait_for_selector(modal_input_selector, state="hidden", timeout=10000)
            await self.human_delay(2)
            
            # 4. Extract Metadata
            location_text_val = ""
            try:
                eta_el = await self.page.query_selector("div.LocationBar__Title-sc-1y5v9 g-1")
                # Fallback for ETA selector as class names might be dynamic/hashed
                if not eta_el:
                     eta_el = await self.page.query_selector("div[class*='LocationBar__Title']")

                if eta_el:
                    text = await eta_el.inner_text()
                    match = re.search(r'(\d+\s*minutes?|mins?)', text, re.IGNORECASE)
                    if match:
                        self.delivery_eta = match.group(1).lower()
                
                # Extract Location Text (Subtitle)
                loc_el = await self.page.query_selector("div[class*='LocationBar__Subtitle']")
                if loc_el:
                     location_text_val = (await loc_el.inner_text()).strip()
                     self.clicked_label = location_text_val

            except Exception as e:
                logger.warning(f"Could not extract ETA/Location: {e}")

            logger.info(f"Location set successfully. ETA: {self.delivery_eta}, Text: {location_text_val}")
            return self.clicked_label, self.delivery_eta

        except Exception as e:
            logger.error(f"Error setting location: {e}")
            try:
                await self.page.screenshot(path="location_error_blinkit.png")
            except: pass
            return ""
    
    async def get_subcategories(self, subcategory_url):
        full_url = f"{self.base_url}{subcategory_url}"
        logger.info(f"Scraping products from {full_url}")
        try:
            await self.page.goto(full_url, wait_until="domcontentloaded", timeout=60000)
            await self.human_delay(2)
            
            # Grid selector
            subcategory_container_clss="BffPlpFeedContainer__BlurredContainer-sc-12wcdtn-8"
            grid_selector = f"div[class*='{subcategory_container_clss}']"
            try:
                 await self.page.wait_for_selector(grid_selector, timeout=10000)
            except:
                 logger.warning(f"Product grid not found at {full_url}")
                 return []
            
            grid = await self.page.query_selector(grid_selector)
            if not grid:
                return []
            
            # Direct children of the grid are the container divs
            # We use :scope > div to ensure we get only direct children
            cards = await grid.query_selector_all(":scope > div > div[data-pf='reset']")
            
            results = []
            for card in cards:
                # The card itself is the inner div with role='button' and data-pf='reset'
                inner_div = card
                # Name
                name_el = await inner_div.query_selector("div.tw-text-300.tw-font-semibold")
                name = (await name_el.inner_text()).strip() if name_el else None
                
                # Weight
                weight_el = await inner_div.query_selector("div.tw-text-200.tw-font-medium")
                weight = (await weight_el.inner_text()).strip() if weight_el else None
                
                # Price
                price_el = await inner_div.query_selector("div.tw-text-200.tw-font-semibold")
                price = (await price_el.inner_text()).strip() if price_el else None
                
                # MRP
                mrp_el = await inner_div.query_selector("div.tw-line-through span")
                mrp = (await mrp_el.inner_text()).strip() if mrp_el else None
                
                # Out of Stock check
                out_of_stock_el = await inner_div.query_selector("div.tw-text-050.tw-font-bold.tw-text-white-100")
                out_of_stock_text = (await out_of_stock_el.inner_text()).strip() if out_of_stock_el else None
                
                is_out_of_stock = False
                if out_of_stock_text and "Out of Stock" in out_of_stock_text:
                     is_out_of_stock = True

                # Image (restoring image extraction as well)
                img_el = await inner_div.query_selector("div[style*='aspect-ratio'] img")
                image = await img_el.get_attribute("src") if img_el else None
                
                if name:
                    results.append({
                        "name": name,
                        "weight": weight,
                        "price": price,
                        "mrp": mrp,
                        "image": image,
                        "availability": "out_of_stock" if is_out_of_stock else "in_stock",
                    })
            
            logger.info(f"Extracted {len(results)} products from {subcategory_url}")
            return results

        except Exception as e:
            logger.exception(f"Error scraping subcategory {subcategory_url}: {e}")
            return []


    async def scrape_categories(self):
        await self.page.goto(
            f"{self.cat_url}",
            wait_until="networkidle"
        )

        categories = await self.page.query_selector_all(
            "div.Category__Container-sc-1k4awti-3 > h2"
        )

        results = []

        for cat in categories:
            category_name = (await cat.inner_text()).strip()

            # subcategory container is the next div after h2
            sub_links = await cat.query_selector_all(
                ":scope + div a"
            )

            for link in sub_links:
                results.append({
                    "category": category_name,
                    "subcategory": (await link.inner_text()).strip(),
                    "href": await link.get_attribute("href")
                })

        return results

