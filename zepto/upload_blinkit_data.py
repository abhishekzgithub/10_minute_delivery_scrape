
import asyncio
import csv
import argparse
import os
import logging
from typing import List, Dict, Any, Optional
from database import Database

# Configure logging
logger = logging.getLogger("Blinkit_Uploader")

class BlinkitDataUploader:
    """
    Class to handle uploading of Blinkit product data to Supabase.
    """
    
    def __init__(self, table_name: str = "blinkit_assortment"):
        self.table_name = table_name
        self.db = Database()
        if not self.db.client:
            logger.warning("Database connection failed. Uploads will trigger errors.")
            
    def _clean_csv_keys(self, row: dict) -> dict:
        """
        Cleans CSV row keys or Dict keys to match Supabase schema if necessary.
        Converts numeric strings to proper types.
        """
        cleaned = dict(row)
        
        # Rename columns to match Supabase schema (if needed)
        # Blinkit CSV/Model Alias -> Supabase Column
        # Assuming schema matches Zepto's target schema (common products schema)
        mapping = {
            "Item Name": "name",
            "Brand": "brand",
            "Mrp": "mrp",
            "Price": "price",
            "Weight/pack_size": "pack_size",
            "Category": "category",
            "Subcategory": "subcategory",
            "Delivery ETA": "eta",
            "timestamp": "scraped_at"
        }
        
        for old_key, new_key in mapping.items():
            if old_key in cleaned:
                cleaned[new_key] = cleaned.pop(old_key)
                
        # Type conversion
        numeric_fields = ['price', 'mrp', 'inventory']
        for key in numeric_fields:
            if key in cleaned:
                val = cleaned[key]
                if val is None or val == "" or val == "N/A" or val == "None":
                    cleaned[key] = None
                else:
                    try:
                        if key in ['price', 'mrp']:
                            cleaned[key] = float(val)
                        else:
                            cleaned[key] = int(float(val))
                    except:
                        cleaned[key] = None

        # Clean empty strings to None for all string fields
        for k, v in cleaned.items():
            if v == "":
                cleaned[k] = None
                
        return cleaned

    def upload_records(self, records: List[Dict[str, Any]]) -> bool:
        """
        Uploads a list of records (dicts) to Supabase.
        """
        if not records:
            logger.warning("No records provided for upload.")
            return True

        if not self.db.client:
            logger.error("No database client available.")
            return False

        cleaned_records = [self._clean_csv_keys(r) for r in records]
        
        # Upload in batches of 100
        batch_size = 100
        total_batches = (len(cleaned_records) + batch_size - 1) // batch_size
        
        logger.info(f"Uploading {len(cleaned_records)} records in {total_batches} batches...")
        
        all_success = True
        for i in range(total_batches):
            batch = cleaned_records[i*batch_size : (i+1)*batch_size]
            success = self.db.save_products(batch, table_name=self.table_name)
            if not success:
                logger.error(f"Batch {i+1}/{total_batches} failed.")
                all_success = False
            else:
                logger.debug(f"Batch {i+1}/{total_batches} uploaded.")
                
        return all_success

    def upload_file(self, file_path: str) -> bool:
        """
        Reads a CSV file and uploads its content.
        """
        if not os.path.exists(file_path):
            logger.error(f"File {file_path} does not exist.")
            return False
            
        records = []
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    records.append(row)
            
            return self.upload_records(records)
        except Exception as e:
            logger.error(f"Error reading/uploading file {file_path}: {e}")
            return False

def main():
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    parser = argparse.ArgumentParser(description="Upload Blinkit CSV Data to Supabase")
    parser.add_argument("file", type=str, help="Path to the CSV file to upload")
    parser.add_argument("--table", type=str, default="blinkit_assortment", help="Target Supabase table name")
    args = parser.parse_args()

    uploader = BlinkitDataUploader(table_name=args.table)
    uploader.upload_file(args.file)

if __name__ == "__main__":
    main()
