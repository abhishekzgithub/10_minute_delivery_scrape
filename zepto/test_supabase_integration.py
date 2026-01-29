
import asyncio
import logging
import time
from database import Database
from upload_zepto_data import ZeptoDataUploader

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("IntegrationTest")

def test_supabase_integration():
    """
    Integration test to verify Supabase connection, data insertion, retrieval, and cleanup.
    """
    logger.info("Starting Supabase Integration Test...")
    
    # 1. Initialize Database
    db = Database()
    if not db.client:
        logger.error("❌ Failed to initialize Supabase client. Check .env file.")
        return

    logger.info("✅ Supabase client initialized.")
    
    # 2. Prepare Mock Data
    test_timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
    mock_item = {
        "name": "Integration Test Item",
        "brand": "Test Brand",
        "mrp": 100.0,
        "price": 80.0,
        "pack_size": "1 unit",
        "category": "Test Category",
        "subcategory": "Test Subcategory",
        "eta": "10 mins",
        "scraped_at": test_timestamp,
        "availability": "in_stock",
        "inventory": 10,
        "store_id": "test_store",
        "base_product_id": f"test_id_{int(time.time())}",
        "pincode_input": "560048",
        "clicked_label": "Test Label"
    }
    
    uploader = ZeptoDataUploader()
    
    # 3. Test Upload
    logger.info("Attempting to upload mock record...")
    # Note: upload_records expects records with original CSV/Model keys if using _clean_csv_keys inside.
    # However, our mock_item already uses Supabase column names.
    # Let's verify how _clean_csv_keys behaves.
    # It renames if keys match mapping. If they already match new keys, it keeps them.
    # But it also does type conversion.
    
    # Let's use upload_records directly.
    success = uploader.upload_records([mock_item])
    
    if success:
        logger.info("✅ Upload successful.")
    else:
        logger.error("❌ Upload failed.")
        return

    # 4. Test Retrieval
    logger.info(f"Attempting to fetch record with base_product_id: {mock_item['base_product_id']}...")
    try:
        response = db.client.table("zepto_assortment").select("*").eq("base_product_id", mock_item["base_product_id"]).execute()
        data = response.data
        
        if data and len(data) > 0:
            logger.info("✅ Record fetched successfully.")
            fetched_item = data[0]
            logger.info(f"Fetched Data: {fetched_item}")
            
            # Verify critical fields
            assert fetched_item["name"] == mock_item["name"]
            assert float(fetched_item["price"]) == mock_item["price"]
            logger.info("✅ Data verification passed.")
            
            # 5. Cleanup (Optional but recommended)
            logger.info("Cleaning up test record...")
            db.client.table("zepto_assortment").delete().eq("id", fetched_item["id"]).execute()
            logger.info("✅ Test record deleted.")
            
        else:
            logger.error("❌ Record not found after upload.")
            
    except Exception as e:
        logger.error(f"❌ Error during verification/cleanup: {e}")

if __name__ == "__main__":
    test_supabase_integration()
