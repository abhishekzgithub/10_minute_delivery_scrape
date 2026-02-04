
import re
import json
import logging
import time
from typing import Dict, Optional, Any

logger = logging.getLogger(__name__)

class BlinkitParser:
    """Parser utility class for extracting and processing Blinkit product data."""
    
    @staticmethod
    def extract_products_from_next_data(next_data: dict) -> Dict[str, dict]:
        """Recursive helper to find products in __NEXT_DATA__."""
        products_map = {}
        
        def find_products_recursive(data, collector):
            if isinstance(data, dict):
                # Check for product-like structure
                if 'product_id' in data and ('name' in data or 'product_name' in data):
                    pid = str(data['product_id'])
                    if pid not in collector:
                        collector[pid] = data
                
                # Recursively check values
                for k, v in data.items():
                    find_products_recursive(v, collector)
                    
            elif isinstance(data, list):
                for item in data:
                    find_products_recursive(item, collector)
        
        try:
            find_products_recursive(next_data, products_map)
        except Exception as e:
            logger.warning(f"Error recursive parsing NEXT_DATA: {e}")
            
        return products_map

    @staticmethod
    def parse_product_from_dict(p_data: dict, category: str, subcategory: str, delivery_eta: str, pincode: str, clicked_label: str = "N/A") -> Optional[dict]:
        """
        Parse raw product dictionary (from NEXT_DATA or similar) into valid ProductItem (Spec 10) format.
        
        Args:
            p_data: Raw dictionary from Blinkit JSON
            category: Category name
            subcategory: Subcategory name
            delivery_eta: ETA string
            pincode: Input pincode
            
        Returns:
            dict matching ProductItem schema (or None if invalid)
        """
        try:
            pid = str(p_data.get('product_id') or p_data.get('id'))
            if not pid: return None

            name = p_data.get('product_name') or p_data.get('display_name') or p_data.get('name') or "Unknown"
            
            # Pricing
            mrp = float(p_data.get('mrp', 0))
            price = float(p_data.get('price', 0))
            
            # Availability/Inventory
            inventory_val = p_data.get('inventory')
            try:
                inventory = int(inventory_val) if inventory_val is not None else 0
            except:
                inventory = 0
            
            is_unavailable = p_data.get('unavailable_quantity') == 1 or inventory == 0
            availability = "Out of Stock" if is_unavailable else "In Stock"
            
            # Meta
            pack_size = p_data.get('unit') or p_data.get('quantity_info') or "N/A"
            brand = p_data.get('brand') or "Unknown"
            store_id = str(p_data.get('merchant_id') or "Unknown")
            
            # URL construction
            # Blinkit URLs: blinkit.com/prn/<slug>/prid/<id>
            slug = name.lower().replace(' ', '-')
            product_url = f"/prn/{slug}/prid/{pid}"

            # Formatting for Zepto ProductItem model compatibility (Spec 10)
            # {
            #     "Category": str,
            #     "Subcategory": str,
            #     "Item Name": str,
            #     "Brand": str,
            #     "Mrp": str,
            #     "Price": str,
            #     "Weight/pack_size": str,
            #     "Delivery ETA": str,
            #     "availability": str,
            #     "inventory": str,
            #     "store_id": str,
            #     "base_product_id": str,
            #     "timestamp": str,
            #     "pincode_input": str,
            #     "clicked_label": str
            # }
            
            return {
                "Category": category,
                "Subcategory": subcategory,
                "Item Name": name,
                "Brand": brand,
                "Mrp": str(mrp),
                "Price": str(price),
                "Weight/pack_size": str(pack_size),
                "Delivery ETA": delivery_eta,
                "availability": availability,
                "inventory": str(inventory),
                "store_id": store_id,
                "base_product_id": product_url,
                "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
                "pincode_input": pincode,
                "clicked_label": clicked_label
            }
        except Exception as e:
            logger.debug(f"Error parsing product {p_data.get('product_id')}: {e}")
            return None
