"""
Product Search Tools for ProteinMatch

This module implements the core recommendation logic:
  1. search_products(): Ranks protein powders using a 100-point scoring system
  2. calculate_protein_needs(): Computes daily protein targets based on weight and activity

Scoring Algorithm (100 points total):
  - Nutritional Fit (30 pts): Protein content, calories, leucine
  - Life Stage Match (25 pts): Calcium, vitamin D, collagen (for menopause)
  - Value for Money (20 pts): Budget headroom, protein-per-rupee
  - Quality & Trust (15 pts): Ratings, certifications, third-party testing
  - Preference Match (10 pts): Brand loyalty, Indian brands

Key Features:
  - Softened budget filter: If no products fit budget, show 3 cheapest with warning
  - Menopause-friendly scoring: Prioritizes calcium (12 pts), vitamin D (10 pts), collagen (8 pts)
  - Allergen safety: Hard filter removes products with user's allergens
"""
import json
from typing import List, Dict, Any
from data_loader import ProductDatabase, ProductRecommender
from product_schema import Product, NutritionInfo, ProteinType, CertificationType

PRODUCTS_FILE = 'products.json'


def _load_db() -> ProductDatabase:
    """Helper to load the database."""
    try:
        with open(PRODUCTS_FILE, 'r') as f:
            data = json.load(f)
            
        # Convert JSON dicts to Product objects
        products = []
        for item in data:
            # Helper to convert string enums to Enum objects
            # Handle case insensitivity for ProteinType
            p_types = []
            for pt in item.get('protein_types', []):
                try:
                    p_types.append(ProteinType(pt.lower()))
                except ValueError:
                    # Fallback or skip invalid types
                    print(f"Warning: Invalid ProteinType {pt}")
            item['protein_types'] = p_types

            # Handle CertificationType
            c_types = []
            for ct in item.get('certifications', []):
                try:
                    c_types.append(CertificationType(ct.lower()))
                except ValueError:
                    print(f"Warning: Invalid CertificationType {ct}")
            item['certifications'] = c_types
            
            # Convert nutrition dict to NutritionInfo object
            if 'nutrition' in item:
                item['nutrition'] = NutritionInfo(**item['nutrition'])
                
            products.append(Product(**item))
            
        return ProductDatabase(products)
    except Exception as e:
        print(f"Error loading DB: {e}")
        return ProductDatabase([])

# Global DB instance (loaded once for simplicity in this demo)
db = _load_db()

# ---------------------------------------------------------------------------
# Helper: calculate daily protein needs (used by the Nutritionist agent)
# ---------------------------------------------------------------------------
def calculate_protein_needs(weight_kg: float, activity_level: str) -> float:
    """Calculate daily protein requirement in grams.

    Activity levels:
        - "sedentary": 0.8 × weight
        - "active": 1.2 × weight
        - "athlete": 1.6 × weight
    """
    multipliers = {
        'sedentary': 0.8,
        'active': 1.2,
        'athlete': 1.6,
    }
    multiplier = multipliers.get(activity_level.lower(), 0.8)
    return round(weight_kg * multiplier, 1)

# ---------------------------------------------------------------------------
# Core recommendation function used by the Search Agent
# ---------------------------------------------------------------------------
def search_products(
    query: str,
    max_price: float = 10000.0,
    vegan: bool = False,
    menopause_friendly: bool = False,
) -> str:
    """Return a formatted list of recommended protein powders.

    The function expects ``query`` to be a JSON‑encoded user‑profile dictionary.
    If parsing fails, it falls back to a simple keyword search.
    """
    import json
    from typing import List

    # -------------------------------------------------------------------
    # Helper to format simple fallback results
    # -------------------------------------------------------------------
    def _format_simple(results: List[Product]) -> str:
        if not results:
            return "No products found matching your criteria."
        out = []
        for p in results[:5]:
            out.append(f"- {p.product_name} ({p.brand}): Rs.{p.price_inr} (Rs.{p.price_per_serving_inr}/serving)")
            out.append(f"  * Type: {', '.join([pt.value for pt in p.protein_types])}")
            out.append(f"  * Key Benefits: {', '.join(p.key_benefits)}")
            out.append(f"  * Rating: {p.avg_rating}/5 ({p.review_count} reviews)")
        return "\n".join(out)

    # -------------------------------------------------------------------
    # Try to interpret the query as a full user profile
    # -------------------------------------------------------------------
    try:
        user_profile = json.loads(query)
    except Exception:
        # Simple keyword fallback
        if menopause_friendly:
            results = db.get_for_menopause(max_price=max_price, vegan=vegan)
        else:
            search_results = db.search(query)
            results = [p for p in search_results if p.price_per_serving_inr <= max_price]
            if vegan:
                results = [p for p in results if p.vegan]
        return _format_simple(results)



    # -------------------------------------------------------------------
    # General recommendation pipeline
    # -------------------------------------------------------------------
    candidates = list(db.products)  # start from full in‑memory catalogue

    # ------------------- Hard filters -------------------
    budget_warning = ""

    # 1. Price Filter (Softened for Better UX)
    # PROBLEM: Users with very low budgets (e.g., ₹500/month) got "no results"
    # SOLUTION: If no products fit budget, show 3 cheapest options with a warning
    if "max_price_per_serving" in user_profile:
        max_p = user_profile["max_price_per_serving"]
        price_filtered = [p for p in candidates if p.price_per_serving_inr <= max_p]
        
        if not price_filtered:
            # Fallback: Take the 3 most affordable products
            candidates.sort(key=lambda x: x.price_per_serving_inr)
            candidates = candidates[:3]
            min_price = candidates[0].price_per_serving_inr
            budget_warning = (f"⚠️ **Note:** No products found within your budget of Rs.{max_p:.1f}/serving. "
                            f"Showing the most affordable options starting at Rs.{min_price}/serving.<br><br>")
        else:
            candidates = price_filtered
    
    # 2. Dietary Restrictions (Hard Filters)
    if user_profile.get("lactose_intolerant", False):
        candidates = [p for p in candidates if p.lactose_free]

    if user_profile.get("gluten_free", False):
        candidates = [p for p in candidates if p.gluten_free]
    allergies = set(user_profile.get("allergies", []))
    if allergies:
        def _safe(p):
            prod_all = set(a.lower() for a in p.allergens)
            return not prod_all.intersection(allergies)
        candidates = [p for p in candidates if _safe(p)]
    life_stage = user_profile.get("life_stage", "").lower()
    if life_stage in {"perimenopause", "menopause", "postmenopause"}:
        candidates = [p for p in candidates if p.nutrition.protein_g >= 20]

    # ------------------- Scoring helpers -------------------
    target_protein = user_profile.get("target_protein", 25)
    monthly_budget = user_profile.get("monthly_budget", 2000)
    preferred_brands = set(user_profile.get("preferred_brands", []))
    prefer_indian = user_profile.get("prefer_indian_brands", False)
    servings_per_day = user_profile.get("servings_per_day", 1)
    goal = user_profile.get("goal", "").lower()

    def _nutritional_fit(p: Product) -> float:
        protein_score = 15 * min(p.nutrition.protein_g / target_protein, 1.2)
        if goal == "weight_loss":
            cal_score = max(0, 5 - (p.nutrition.calories - 100) / 20)
            carb_fat_penalty = max(0, 5 - (p.nutrition.carbs_g + p.nutrition.fat_g) / 2)
        else:
            cal_score = 5
            carb_fat_penalty = 5
        leucine_bonus = min((p.nutrition.leucine_g or 0) / 3 * 5, 5)
        return protein_score + cal_score + carb_fat_penalty + leucine_bonus

    def _life_stage_score(p: Product) -> float:
        if life_stage not in {"perimenopause", "menopause", "postmenopause"}:
            return 25
        calcium = min(p.nutrition.calcium_mg / 400 * 12, 12)
        vit_d = min(p.nutrition.vitamin_d_iu / 300 * 10, 10)
        # Collagen is a protein type, not a certification - check protein_types instead
        collagen = 8 if ProteinType.COLLAGEN in p.protein_types else 0
        return calcium + vit_d + collagen

    def _value_for_money(p: Product) -> float:
        monthly_cost = p.price_per_serving_inr * servings_per_day * 30
        if monthly_cost > monthly_budget:
            return 0
        budget_headroom = 1 - monthly_cost / monthly_budget
        protein_per_rupee = p.nutrition.protein_g / p.price_per_serving_inr
        return budget_headroom * 10 + min(protein_per_rupee / 0.3, 1) * 10

    def _quality_trust(p: Product) -> float:
        rating_score = (p.avg_rating / 5) * 7
        cert_score = min(len(p.certifications) * 1.5, 5)
        third_party = 3 if p.third_party_tested else 0
        return rating_score + cert_score + third_party

    def _preference_match(p: Product) -> float:
        score = 0
        if p.brand in preferred_brands:
            score += 2
        if prefer_indian and getattr(p, "indian_brand", False):
            score += 1
        return score

    # ------------------- Compute total scores -------------------
    scored = []
    for p in candidates:
        total = (
            _nutritional_fit(p) +
            _life_stage_score(p) +
            _value_for_money(p) +
            _quality_trust(p) +
            _preference_match(p)
        )
        scored.append((total, p))

    scored.sort(key=lambda x: x[0], reverse=True)
    top = scored[:5]

    # ------------------- Format final output -------------------
    out = []
    for i, (score, p) in enumerate(top, 1):
        # Use bolder headers and add explanation
        out.append(f"### **{i}. {p.product_name}**")
        out.append(f"**Score: {score:.1f}/100** | **Brand:** {p.brand} | **Price:** Rs.{p.price_per_serving_inr}/serving")
        out.append(f"- **Protein Content:** {p.nutrition.protein_g}g per serving")
        out.append(f"- **Type:** {', '.join([pt.value for pt in p.protein_types])}")
        out.append(f"- **Key Benefits:** {', '.join(p.key_benefits)}")
        out.append(f"- **Rating:** ⭐ {p.avg_rating}/5 ({p.review_count} reviews)")
        out.append("---")  # Separator
    return budget_warning + "\n".join(out)
