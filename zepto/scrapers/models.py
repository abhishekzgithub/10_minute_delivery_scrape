from pydantic import BaseModel, Field
from typing import Optional
from enum import Enum


class AvailabilityStatus(str, Enum):
    """Enum for product availability status."""
    IN_STOCK = "in_stock"
    OUT_OF_STOCK = "out_of_stock"


class ProductItem(BaseModel):
    """Pydantic model for Zepto product data (Spec 10)"""
    
    # Core Product Info
    Category: str = Field(..., description="Primary category name")
    Subcategory: str = Field(default="", description="Primary sub category")
    Item_Name: str = Field(..., alias="Item Name", description="Name of the item")
    Brand: str = Field(default="", description="Brand of the item")
    
    # Pricing
    Mrp: str = Field(default="", description="Original MRP (original_price)")
    Price: str = Field(default="", description="Discounted price (discounted_price)")
    
    # Product Details
    Weight_pack_size: str = Field(default="", alias="Weight/pack_size", description="Weight or pack size (quantity)")
    
    # Delivery & Availability
    Delivery_ETA: str = Field(default="", alias="Delivery ETA", description="Delivery ETA (eta)")
    availability: str = Field(default="in_stock", description="Availability status (in_stock/out_of_stock)")
    inventory: str = Field(default="", description="Available quantity")
    
    # IDs and Metadata
    store_id: str = Field(default="", description="Store ID")
    base_product_id: str = Field(default="", description="Product URL path (url)")
    
    # Tracking
    timestamp: str = Field(..., description="Timestamp of scraping")
    pincode_input: str = Field(..., description="Pincode input")
    clicked_label: str = Field(default="", description="Clicked label")
    
    class Config:
        populate_by_name = True  # Allow both field name and alias
        json_schema_extra = {
            "example": {
                "Category": "Fruits & Vegetables",
                "Subcategory": "Fresh Fruits",
                "Item Name": "Strawberry (Mahabaleshwar)",
                "Brand": "",
                "Mrp": "₹118",
                "Price": "₹80",
                "Weight/pack_size": "1 pack (Approx. 180g - 200g)",
                "Delivery ETA": "9 mins",
                "availability": "in_stock",
                "inventory": "",
                "store_id": "",
                "base_product_id": "/pn/strawberry-mahabaleshwar/pvid/d0a3ad74-8c00-4b37-bd4c-d87cef26714e",
                "timestamp": "2026-01-29 10:36:00",
                "pincode_input": "560048",
                "clicked_label": "Fresh Fruits"
            }
        }


class AvailabilityResult(BaseModel):
    """Pydantic model for availability check results"""
    
    input_pincode: str
    url: str
    platform: str
    name: str
    price: float
    mrp: float
    availability: str
    seller_details: Optional[str] = None
    manufacturer_details: Optional[str] = None
    marketer_details: Optional[str] = None
    variant_count: Optional[int] = None
    variant_in_stock_count: Optional[int] = None
    inventory: Optional[int] = None
    scraped_at: str
    error: Optional[str] = None
