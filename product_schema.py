"""
Product Database Schema for Protein Powder Advisor
This defines the complete structure for storing protein powder product data
"""

from dataclasses import dataclass, asdict
from typing import List, Optional, Dict
from enum import Enum
import json

class ProteinType(Enum):
    """Types of protein sources"""
    WHEY_CONCENTRATE = "whey_concentrate"
    WHEY_ISOLATE = "whey_isolate"
    WHEY_HYDROLYZED = "whey_hydrolyzed"
    CASEIN = "casein"
    WHEY_CASEIN_BLEND = "whey_casein_blend"
    SOY = "soy"
    PEA = "pea"
    RICE = "rice"
    PLANT_BLEND = "plant_blend"
    COLLAGEN = "collagen"
    COLLAGEN_WHEY_BLEND = "collagen_whey_blend"
    EGG = "egg"

class CertificationType(Enum):
    """Quality and safety certifications"""
    LABDOOR = "labdoor"
    INFORMED_CHOICE = "informed_choice"
    INFORMED_SPORT = "informed_sport"
    NSF_CERTIFIED = "nsf_certified"
    FSSAI = "fssai"
    TRUSTIFIED = "trustified"
    COLOGNE_LIST = "cologne_list"
    USDA_ORGANIC = "usda_organic"
    NON_GMO = "non_gmo"

@dataclass
class NutritionInfo:
    """Detailed nutrition information per serving"""
    serving_size_g: float
    servings_per_container: int
    calories: int
    protein_g: float
    carbs_g: float
    sugar_g: float
    fat_g: float
    saturated_fat_g: float
    fiber_g: float
    sodium_mg: int
    
    # Amino acids (important for muscle synthesis)
    leucine_g: Optional[float] = None
    isoleucine_g: Optional[float] = None
    valine_g: Optional[float] = None
    bcaa_total_g: Optional[float] = None
    glycine_g: Optional[float] = None  # For collagen support
    
    # Bone health nutrients (critical for menopause)
    calcium_mg: Optional[int] = None
    calcium_percent_dv: Optional[int] = None
    vitamin_d_iu: Optional[int] = None
    vitamin_d_percent_dv: Optional[int] = None
    vitamin_k2_mcg: Optional[float] = None
    magnesium_mg: Optional[int] = None
    phosphorus_mg: Optional[int] = None
    
    # Additional micronutrients
    iron_mg: Optional[float] = None
    zinc_mg: Optional[float] = None
    vitamin_b12_mcg: Optional[float] = None
    vitamin_c_mg: Optional[int] = None
    
    # Digestive health
    probiotics_cfu: Optional[int] = None
    digestive_enzymes: Optional[bool] = False

@dataclass
class Product:
    """Complete product information"""
    # Basic Info
    product_id: str  # Unique identifier
    product_name: str
    brand: str
    protein_types: List[ProteinType]
    
    # Pricing (INR)
    price_inr: float
    price_per_serving_inr: float
    price_per_kg_protein_inr: float  # Value metric
    
    # Nutrition
    nutrition: NutritionInfo
    
    # Quality & Safety
    certifications: List[CertificationType]
    third_party_tested: bool
    heavy_metals_tested: bool
    
    # Dietary Attributes
    vegetarian: bool
    vegan: bool
    gluten_free: bool
    soy_free: bool
    dairy_free: bool
    lactose_free: bool
    sugar_free: bool
    artificial_sweetener_free: bool
    
    # Allergen Information
    contains_milk: bool
    contains_soy: bool
    contains_eggs: bool
    contains_tree_nuts: bool
    contains_peanuts: bool
    
    # Product Details
    flavors_available: List[str]
    current_flavor: str
    mixability_rating: float  # 1-5 scale
    taste_rating: float  # 1-5 scale
    
    # Market Data
    avg_rating: float  # 1-5 scale
    review_count: int
    availability: str  # "in_stock", "low_stock", "out_of_stock"
    
    # Brand Info
    country_of_origin: str
    manufactured_in_india: bool
    indian_brand: bool
    
    # Marketing & Features
    key_benefits: List[str]
    target_audience: List[str]  # e.g., "women", "menopause", "athletes"
    
    # Purchase Info
    purchase_url: Optional[str] = None
    marketplace: Optional[str] = None  # "amazon_in", "flipkart", "brand_website"
    
    # Additional Notes
    notes: Optional[str] = None    

# Helper function to calculate derived metrics
def calculate_derived_metrics(product: Product) -> Dict[str, float]:
    """Calculate useful derived metrics for scoring"""
    nutrition = product.nutrition
    
    return {
        'protein_per_100_calories': (nutrition.protein_g / nutrition.calories) * 100,
        'protein_percentage': (nutrition.protein_g / nutrition.serving_size_g) * 100,
        'price_per_30g_protein': product.price_per_serving_inr * (30 / nutrition.protein_g),
        'carb_to_protein_ratio': nutrition.carbs_g / nutrition.protein_g if nutrition.protein_g > 0 else 0,
        'bcaa_per_serving': nutrition.bcaa_total_g or 0,
        'calcium_adequacy': (nutrition.calcium_mg or 0) / 1200 * 100,  # % of menopause need
        'vitamin_d_adequacy': (nutrition.vitamin_d_iu or 0) / 800 * 100,  # % of menopause need
    }

