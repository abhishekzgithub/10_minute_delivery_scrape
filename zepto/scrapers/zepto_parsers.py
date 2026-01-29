
import re
import time
import logging
from typing import List, Dict, Optional, Any

logger = logging.getLogger(__name__)

class ZeptoParser:
    """Parser utility class for extracting and processing Zepto product data.
    
    This class provides static methods for parsing product information from various
    data sources including JSON responses, Flight/SSR data, and HTML content.
    All methods are static and can be called without instantiating the class.
    """
    @staticmethod
    def extract_store_id(content: str) -> Optional[str]:
        """Extract store ID from page content.
        
        Searches for store ID in JSON data or HTML content using regex patterns.
        
        Args:
            content (str): HTML or JSON content from the page
            
        Returns:
            Optional[str]: Store ID if found, None otherwise
            
        Example:
            >>> store_id = ZeptoParser.extract_store_id(page_html)
            >>> print(store_id)
            'b4dc8d65-1234-5678-9abc-def012345678'
        """
        # storeId":"b4dc8d65-..."
        store_match = re.search(r'\"storeId\":\"([^\"]+)\"', content)
        if store_match:
            return store_match.group(1)
        
        # Fallback
        store_match_2 = re.search(r'store_?id\W+([a-zA-Z0-9\-]+)', content, re.IGNORECASE)
        if store_match_2:
            return store_match_2.group(1)
        return None

    @staticmethod
    def extract_eta(content: str) -> Optional[str]:
        """Extract estimated delivery time from page content.
        
        Searches for delivery ETA patterns like '10 mins' in the content.
        
        Args:
            content (str): HTML or JSON content from the page
            
        Returns:
            Optional[str]: Delivery ETA string (e.g., '10 mins') if found, None otherwise
        """
        # Fallback text search for ETA
        eta_match = re.search(r'(\d+\s*mins?)', content, re.IGNORECASE)
        if eta_match:
            return eta_match.group(1)
        return None

    @staticmethod
    def parse_product_from_dict(p_data: dict, cat_name: str, sub_name: str, delivery_eta: str, store_id: str, pincode: str) -> Optional[dict]:
        """Parse product data from a JSON dictionary.
        
        Extracts and formats product information from JSON API responses.
        Implements Spec 10 schema for product data.
        
        Args:
            p_data (dict): Raw product data dictionary from API
            cat_name (str): Category name
            sub_name (str): Subcategory name
            delivery_eta (str): Delivery ETA string
            store_id (str): Store ID
            pincode (str): Pincode for the location
            
        Returns:
            Optional[dict]: Formatted product dictionary matching Spec 10 schema, None if parsing fails
            
        Example:
            >>> product = ZeptoParser.parse_product_from_dict(
            ...     {'id': '123', 'name': 'Tomato', 'mrp': 5000, 'sellingPrice': 4500},
            ...     'Vegetables', 'Fresh Vegetables', '10 mins', 'store123', '560048'
            ... )
            >>> print(product['Item Name'])
            'Tomato'
        """
        try:
            p_id = p_data.get("id")
            if not p_id: return None
            
            name = p_data.get("name") or p_data.get("productName")
            if not name: return None
            
            # Pricing
            mrp_val = p_data.get("mrp", 0)
            mrp = str(mrp_val / 100) if mrp_val else "N/A"
            
            price_val = p_data.get("sellingPrice", 0)
            price = str(price_val / 100) if price_val else mrp
            if price == "0.0": price = mrp # Fallback
            
            # Inventory
            qty = p_data.get("availableQuantity", 0)
            inventory = str(qty)
            availability = "In Stock" if qty > 0 else "Out of Stock"
            
            # Meta
            pack_size = p_data.get("packsize") or p_data.get("weightInGms") or "N/A"
            brand = p_data.get("brand") or "Unknown"
            
            # URL construction
            slug = p_data.get("slug")
            pvid = p_data.get("id")
            url_part = f"/pn/{slug}/pvid/{pvid}" if slug else f"/pvid/{pvid}"
            
            return {
                "Category": cat_name,
                "Subcategory": sub_name,
                "Item Name": name,
                "Brand": brand,
                "Mrp": mrp,
                "Price": price,
                "Weight/pack_size": str(pack_size),
                "Delivery ETA": delivery_eta,
                "availability": availability,
                "inventory": inventory,
                "store_id": store_id,
                "base_product_id": url_part,
                "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
                "pincode_input": pincode,
                "clicked_label": sub_name
            }
        except:
            return None

    @staticmethod
    def build_product_details_map(content: str) -> Dict[str, Dict[str, str]]:
        """Build a lookup map of product details from Flight/SSR data.
        
        Parses Flight/SSR response data to extract hidden product attributes
        like inventory, shelf life, and pack size.
        
        Args:
            content (str): Raw Flight/SSR response text
            
        Returns:
            Dict[str, Dict[str, str]]: Map of product IDs to their detail dictionaries
            
        Example:
            >>> details_map = ZeptoParser.build_product_details_map(flight_data)
            >>> print(details_map['abc123'])
            {'inventory': '50', 'shelf_life': '48', 'pack_size_raw': '500'}
        """
        product_details_map = {}
        try:
            id_matches = re.finditer(r'\\\"id\\\":\\\"([a-f0-9\-]+)\\\"', content)
            for match in id_matches:
                pvid_key = match.group(1)
                start = max(0, match.start() - 1000)
                end = min(len(content), match.end() + 1000)
                window = content[start:end]
                
                details = {}
                qty_match = re.search(r'\\\"availableQuantity\\\":(\d+)', window)
                if qty_match: details['inventory'] = qty_match.group(1)
                
                ps_match = re.search(r'\\\"packsize\\\":(\d+)', window)
                if ps_match: details['pack_size_raw'] = ps_match.group(1)
                
                if details:
                    if pvid_key not in product_details_map:
                        product_details_map[pvid_key] = {}
                    product_details_map[pvid_key].update(details)
            logger.info(f"Built details map with {len(product_details_map)} items")
        except Exception as e:
            logger.warning(f"Error building details map: {e}")
        return product_details_map

    @staticmethod
    def parse_flight_products(content: str, cat_name: str, sub_name: str, delivery_eta: str, store_id: str, pincode: str) -> List[dict]:
        """Parse product data from Flight/SSR response content.
        
        Extracts product information from server-side rendered (SSR) Flight data
        using regex patterns. This is used when JSON data is not available.
        Implements Spec 10 schema for product data.
        
        Args:
            content (str): Raw Flight/SSR response text
            cat_name (str): Category name
            sub_name (str): Subcategory name
            delivery_eta (str): Delivery ETA string
            store_id (str): Store ID
            pincode (str): Pincode for the location
            
        Returns:
            List[dict]: List of product dictionaries matching Spec 10 schema
            
        Note:
            This method uses regex-based parsing and may be less reliable than
            JSON parsing. It's used as a fallback when JSON data is unavailable.
        """
        products = []
        details_map = ZeptoParser.build_product_details_map(content)
        
        link_matches = re.finditer(r'href=\"(/pn/[^\"]+)\"', content)
        for match in link_matches:
            try:
                url_part = match.group(1)
                if "pvid" not in url_part: continue 
                
                start_idx = match.end()
                snippet = content[start_idx:start_idx+800] 
                pvid = url_part.split("pvid/")[1] if "pvid/" in url_part else ""
                
                # Name
                name_match = re.search(r'>([^<]+)</a>', snippet)
                product_name = "Unknown"
                pack_size = "N/A"
                brand = "Unknown"
                
                if name_match:
                    raw_name = name_match.group(1).replace("<!-- -->", "").strip()
                    product_name = re.sub(r'^\d+\.\s*', '', raw_name)
                    
                # Pack Size Regex (from Name)
                if product_name != "Unknown":
                    size_match = re.search(r'(\d+(?:\.\d+)?\s*(?:g|kg|ml|l|litres|pc|pcs|unit|bunch|pack|bunches)\b)', product_name, re.IGNORECASE)
                    if size_match:
                        pack_size = size_match.group(1)
                        
                # Brand from URL
                if "/pn/" in url_part:
                    try:
                        slug = url_part.split("/pn/")[1]
                        brand = slug.split("-")[0].title()
                    except: pass
                    
                if product_name != "Unknown" and " - " in product_name:
                    parts = product_name.split(" - ")
                    if len(parts) > 1 and len(parts[0]) < 20: 
                        brand = parts[0]

                # Lookup details
                inventory = "N/A"
                if pvid in details_map:
                    d = details_map[pvid]
                    inventory = d.get('inventory', "N/A")
                    if pack_size == "N/A" and 'pack_size_raw' in d:
                        pack_size = d['pack_size_raw']
                
                # Price
                price_match = re.search(r'<td>(₹\d+)</td>', snippet)
                price = "N/A"
                if price_match:
                    price = price_match.group(1).replace('₹', '')

                if not any(p['base_product_id'] == url_part for p in products):
                    products.append({
                        "Category": cat_name,
                        "Subcategory": sub_name,
                        "Item Name": product_name,
                        "Brand": brand, 
                        "Mrp": price, 
                        "Price": price,
                        "Weight/pack_size": pack_size,
                        "Delivery ETA": delivery_eta,
                        "availability": "In Stock" if inventory != "0" and inventory != "N/A" else "Out of Stock",
                        "inventory": inventory,
                        "store_id": store_id,
                        "base_product_id": url_part,
                        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
                        "pincode_input": pincode,
                        "clicked_label": sub_name
                    })
            except: pass
        return products
