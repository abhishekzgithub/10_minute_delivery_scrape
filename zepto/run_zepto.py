import asyncio
import logging
import argparse
import datetime
from pathlib import Path
import pandas as pd
from typing import List
from scrapers.zepto import ZeptoScraper
from scrapers.logger_config import setup_logger
from scrapers.models import ProductItem
from upload_zepto_data import ZeptoDataUploader

# Setup enhanced logging (console + file)
logger = setup_logger("zepto_scraper", log_dir="logs/zepto", level=logging.INFO)

async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pincode", type=str, default="560048", help="Pincode to set")
    args = parser.parse_args()

    scraper = ZeptoScraper(headless=False)
    
    # Initialize Uploader
    uploader = ZeptoDataUploader()
    
    try:
        await scraper.start()
        await scraper.set_location(args.pincode)
        
        # 1. Discover Main Categories
        main_categories = await scraper.get_main_categories()
        logger.info(f"Found {len(main_categories)} main categories to explore")
        
        all_products: List[ProductItem] = []
        
        # 2. Iterate Main Categories
        for main_cat_name, main_cat_url in main_categories.items():
            logger.info(f"\n{'='*60}")
            logger.info(f"Main Category {main_cat_name}: {main_cat_url}")
            logger.info(f"{'='*60}")
            
            try:
                # get_subcategories now returns products directly from the category page
                products = await scraper.get_subcategories(main_cat_url)
                logger.info(f"--- Found {len(products)} products in {main_cat_name}")
                
                if products:
                    # Convert raw dicts to ProductItem instances
                    product_items: List[ProductItem] = []
                    for p in products:
                        try:
                            item = ProductItem(
                                Category=main_cat_name,
                                Subcategory=p.get('subcategory', '') or '',
                                Item_Name=p.get('name', '') or '',
                                Brand=p.get('brand', '') or '',
                                Mrp=str(p.get('original_price', '') or '').replace('₹', '').strip(),
                                Price=str(p.get('discounted_price', '') or '').replace('₹', '').strip(),
                                Weight_pack_size=p.get('quantity') or '',
                                Delivery_ETA=p.get('eta') or '',
                                availability=str(p.get('availability') or ''),
                                inventory=str(p.get('inventory') or ''),
                                store_id=scraper.store_id,
                                base_product_id=p.get('url') or '',
                                timestamp=datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                                pincode_input=args.pincode,
                                clicked_label=scraper.clicked_label
                            )
                            product_items.append(item)
                        except Exception as model_error:
                            logger.exception(f"Failed to create ProductItem: {model_error}")
                            continue
                    
                    if product_items:
                        # Group by Subcategory
                        products_by_subcat = {}
                        for item in product_items:
                            sub = item.Subcategory or "Uncategorized"
                            if sub not in products_by_subcat:
                                products_by_subcat[sub] = []
                            products_by_subcat[sub].append(item)
                        
                        DATA_DIR = Path(__file__).parent / "data"
                        DATA_DIR.mkdir(parents=True, exist_ok=True)
                        
                        clean_cat = main_cat_name.lower().replace(" ", "_").replace("-", "_")
                        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
                        
                        for sub_name, items in products_by_subcat.items():
                            clean_subcat = sub_name.lower().replace(" ", "_").replace("-", "_")
                            filename = f"zepto_{args.pincode}_{clean_cat}_{clean_subcat}_{timestamp}.csv"
                            filepath = DATA_DIR / filename
                            
                            try:
                                # Save to CSV
                                df = pd.DataFrame([item.model_dump(by_alias=True) for item in items])
                                df.to_csv(filepath, index=False)
                                logger.info(f"Saved {len(items)} products for '{sub_name}' to {filepath}")
                                
                                # Upload to Supabase
                                if uploader:
                                    logger.info(f"Uploading data for {sub_name} to Supabase...")
                                    # Convert items to list of dicts for uploader (model_dump by alias)
                                    records = [item.model_dump(by_alias=True) for item in items]
                                    success = uploader.upload_records(records)
                                    if success:
                                        logger.info(f"Successfully uploaded {len(items)} records to Supabase.")
                                    else:
                                        logger.error(f"Failed to upload records for {sub_name}.")
                                        
                            except Exception as save_err:
                                logger.error(f"Failed to save/upload for {sub_name}: {save_err}")
                                
                        all_products.extend(product_items)
                else:
                    logger.warning(f"No products found for {main_cat_name}")
                    
            except Exception as cat_error:
                logger.error(f"Error processing category {main_cat_name}")
                logger.error(f"Error type: {type(cat_error).__name__}")
                logger.error(f"Error message: {str(cat_error)}")
                logger.exception("Full exception traceback:")
                continue
                
        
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
