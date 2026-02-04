
import asyncio
import logging
import argparse
import datetime
from pathlib import Path
import pandas as pd
from typing import List
from scrapers.blinkit import BlinkitScraper
from scrapers.logger_config import setup_logger
from scrapers.models import ProductItem
from upload_blinkit_data import BlinkitDataUploader

# Setup enhanced logging (console + file)
logger = setup_logger("blinkit_scraper", log_dir="logs/blinkit", level=logging.INFO)

async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pincode", type=str, default="560049", help="Pincode to set")
    args = parser.parse_args()

    scraper = BlinkitScraper(headless=False)
    
    # Initialize Uploader
    uploader = BlinkitDataUploader()
    
    try:
        await scraper.start()
        await scraper.human_delay(1)
        clicked_label, delivery_eta = await scraper.set_location(args.pincode)
        
        # 1. Get Categories from API
        categories = await scraper.scrape_categories()
        logger.info(f"Found {len(categories)} L0 categories via API")
        
        all_products: List[ProductItem] = []
        
        # 2. Iterate Categories and Subcategories
        for cat_data in categories:
            cat_name = cat_data.get("category")
            sub_cat_name = cat_data.get("subcategory")
            sub_cat_href = cat_data.get("href")
            
            # This returns a list of product dicts
            products_data = await scraper.get_subcategories(sub_cat_href)
            logger.info(f"Found {len(products_data)} products for {cat_name} > {sub_cat_name}")
            
            if products_data:
                products: List[ProductItem] = []
                for item in products_data:
                    try:
                        p = ProductItem(
                            Category=cat_name,
                            Subcategory=sub_cat_name or "",
                            Item_Name=item.get("name") or "Unknown",
                            Brand="", 
                            Mrp=item.get("mrp") or "",
                            Price=item.get("price") or "",
                            Weight_pack_size=item.get("weight") or "",
                            Delivery_ETA=scraper.delivery_eta,
                            availability=item.get("availability") or "in_stock",
                            inventory="",
                            store_id=scraper.store_id,
                            base_product_id=str(item.get("id")) if item.get("id") else "",
                            timestamp=datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                            pincode_input=args.pincode,
                            clicked_label=clicked_label
                        )
                        products.append(p)
                    except Exception as p_err:
                        logger.warning(f"Skipping invalid product: {p_err}")

                if products:
                    DATA_DIR = Path(__file__).parent / "data"/ "blinkit"
                    DATA_DIR.mkdir(parents=True, exist_ok=True)
                    
                    clean_cat = cat_name.lower().replace(" ", "_").replace("-", "_").replace(",", "").replace("&", "")
                    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
                    
                    # Shorten filename to avoid issues
                    short_cat = clean_cat[:30]
                    sub_cat_name = sub_cat_name.lower().replace(" ", "_").replace("-", "_").replace(",", "").replace("&", "")
                    filename = f"blinkit_{args.pincode}_{short_cat}_{sub_cat_name}_{timestamp}.csv"
                    filepath = DATA_DIR / filename
                    
                    try:
                        # Save to CSV
                        df = pd.DataFrame([item.model_dump(by_alias=True) for item in products])
                        df.to_csv(filepath, index=False)
                        logger.info(f"Saved {len(products)} products to {filepath}")
                        
                        # Upload to Supabase
                        logger.info(f"Uploading data from {filename}...")
                        uploader.upload_file(str(filepath))
                                
                    except Exception as save_err:
                        logger.error(f"Failed to save for {cat_name}: {save_err}")
                        
                    all_products.extend(products)
            else:
                logger.warning(f"No products found for {cat_name} > {sub_cat_name}")
                        
            await asyncio.sleep(1) # Delay between categories
                
        await asyncio.sleep(5)
    except Exception as e:
        logger.error(f"Critical error in main execution")
        logger.error(f"Error type: {type(e).__name__}")
        logger.error(f"Error message: {str(e)}")
        logger.exception("Full exception traceback:")
    finally:
        await scraper.stop()

if __name__ == "__main__":
    asyncio.run(main())
