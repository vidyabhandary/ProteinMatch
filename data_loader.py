"""
Data Loader and Query Utilities
Provides easy access to product database with filtering and searching
"""

from typing import List, Dict, Optional, Callable
from product_schema import Product, ProteinType, CertificationType, calculate_derived_metrics
import json


class ProductDatabase:
    """
    Product database with filtering and querying capabilities
    """
    
    def __init__(self, products: List[Product]):
        self.products = products
        self._build_indices()
    
    def _build_indices(self):
        """Build indices for faster querying"""
        self.by_brand = {}
        self.by_protein_type = {}
        self.by_id = {}
        
        for product in self.products:
            # Index by brand
            if product.brand not in self.by_brand:
                self.by_brand[product.brand] = []
            self.by_brand[product.brand].append(product)
            
            # Index by protein type
            for pt in product.protein_types:
                if pt not in self.by_protein_type:
                    self.by_protein_type[pt] = []
                self.by_protein_type[pt].append(product)
            
            # Index by ID
            self.by_id[product.product_id] = product
    
    def get_all(self) -> List[Product]:
        """Get all products"""
        return self.products.copy()
    
    def get_by_id(self, product_id: str) -> Optional[Product]:
        """Get product by ID"""
        return self.by_id.get(product_id)
    
    def filter(self, 
               brands: Optional[List[str]] = None,
               protein_types: Optional[List[ProteinType]] = None,
               max_price: Optional[float] = None,
               min_protein: Optional[float] = None,
               vegetarian: Optional[bool] = None,
               vegan: Optional[bool] = None,
               lactose_free: Optional[bool] = None,
               gluten_free: Optional[bool] = None,
               soy_free: Optional[bool] = None,
               contains_collagen: Optional[bool] = None,
               min_calcium: Optional[int] = None,
               min_vitamin_d: Optional[int] = None,
               exclude_allergens: Optional[List[str]] = None,
               indian_brands_only: Optional[bool] = None,
               min_rating: Optional[float] = None) -> List[Product]:
        """
        Filter products based on multiple criteria
        """
        results = self.products.copy()
        
        # Filter by brands
        if brands:
            results = [p for p in results if p.brand in brands]
        
        # Filter by protein types
        if protein_types:
            results = [p for p in results if any(pt in p.protein_types for pt in protein_types)]
        
        # Filter by price
        if max_price:
            results = [p for p in results if p.price_per_serving_inr <= max_price]
        
        # Filter by protein content
        if min_protein:
            results = [p for p in results if p.nutrition.protein_g >= min_protein]
        
        # Dietary filters
        if vegetarian is not None:
            results = [p for p in results if p.vegetarian == vegetarian]
        
        if vegan is not None:
            results = [p for p in results if p.vegan == vegan]
        
        if lactose_free is not None:
            results = [p for p in results if p.lactose_free == lactose_free]
        
        if gluten_free is not None:
            results = [p for p in results if p.gluten_free == gluten_free]
        
        if soy_free is not None:
            results = [p for p in results if p.soy_free == soy_free]
        
        # Collagen filter (important for menopause)
        if contains_collagen is not None:
            results = [p for p in results if 
                      (ProteinType.COLLAGEN in p.protein_types or 
                       ProteinType.COLLAGEN_WHEY_BLEND in p.protein_types) == contains_collagen]
        
        # Nutrient filters (important for menopause)
        if min_calcium:
            results = [p for p in results if (p.nutrition.calcium_mg or 0) >= min_calcium]
        
        if min_vitamin_d:
            results = [p for p in results if (p.nutrition.vitamin_d_iu or 0) >= min_vitamin_d]
        
        # Allergen exclusions
        if exclude_allergens:
            allergen_map = {
                'milk': lambda p: p.contains_milk,
                'soy': lambda p: p.contains_soy,
                'eggs': lambda p: p.contains_eggs,
                'tree_nuts': lambda p: p.contains_tree_nuts,
                'peanuts': lambda p: p.contains_peanuts
            }
            
            for allergen in exclude_allergens:
                if allergen in allergen_map:
                    results = [p for p in results if not allergen_map[allergen](p)]
        
        # Indian brands filter
        if indian_brands_only is not None:
            results = [p for p in results if p.indian_brand == indian_brands_only]
        
        # Rating filter
        if min_rating:
            results = [p for p in results if p.avg_rating >= min_rating]
        
        return results
    
    def search(self, query: str) -> List[Product]:
        """
        Search products by name, brand, or keywords
        """
        query_lower = query.lower()
        results = []
        
        for product in self.products:
            # Search in product name
            if query_lower in product.product_name.lower():
                results.append(product)
                continue
            
            # Search in brand
            if query_lower in product.brand.lower():
                results.append(product)
                continue
            
            # Search in benefits
            if any(query_lower in benefit.lower() for benefit in product.key_benefits):
                results.append(product)
                continue
        
        return results
    
    def get_for_menopause(self, 
                          max_price: Optional[float] = None,
                          vegan: bool = False) -> List[Product]:
        """
        Get products specifically suitable for menopause
        Prioritizes high calcium, vitamin D, and protein content
        """
        filters = {
            'min_protein': 20,  # At least 20g per serving
            'min_rating': 4.0,  # Good quality
        }
        
        if max_price:
            filters['max_price'] = max_price
        
        if vegan:
            filters['vegan'] = True
        else:
            # Non-vegan can include whey and collagen
            filters['vegetarian'] = True
        
        results = self.filter(**filters)
        
        # Score products for menopause suitability
        scored_results = []
        for product in results:
            score = self._calculate_menopause_score(product)
            scored_results.append((score, product))
        
        # Sort by score
        scored_results.sort(reverse=True, key=lambda x: x[0])
        
        return [product for score, product in scored_results]
    
    def _calculate_menopause_score(self, product: Product) -> float:
        """
        Calculate how suitable a product is for menopause
        Higher score = better for menopause
        """
        score = 0.0
        
        # Protein content (20 points max)
        score += min(product.nutrition.protein_g / 30 * 20, 20)
        
        # Calcium content (25 points max)
        calcium_mg = product.nutrition.calcium_mg or 0
        score += min(calcium_mg / 400 * 25, 25)
        
        # Vitamin D content (20 points max)
        vit_d = product.nutrition.vitamin_d_iu or 0
        score += min(vit_d / 300 * 20, 20)
        
        # Collagen bonus (15 points)
        if ProteinType.COLLAGEN in product.protein_types or \
           ProteinType.COLLAGEN_WHEY_BLEND in product.protein_types:
            score += 15
        
        # Leucine content (10 points max)
        leucine = product.nutrition.leucine_g or 0
        score += min(leucine / 3 * 10, 10)
        
        # Quality rating (10 points max)
        score += product.avg_rating * 2
        
        return score
    
    def get_statistics(self) -> Dict:
        """Get database statistics"""
        return {
            'total_products': len(self.products),
            'brands': len(self.by_brand),
            'avg_price_per_serving': sum(p.price_per_serving_inr for p in self.products) / len(self.products),
            'price_range': {
                'min': min(p.price_per_serving_inr for p in self.products),
                'max': max(p.price_per_serving_inr for p in self.products)
            },
            'vegan_options': sum(1 for p in self.products if p.vegan),
            'collagen_products': sum(1 for p in self.products if 
                                    ProteinType.COLLAGEN in p.protein_types or
                                    ProteinType.COLLAGEN_WHEY_BLEND in p.protein_types),
            'indian_brands': sum(1 for p in self.products if p.indian_brand),
            'avg_protein_per_serving': sum(p.nutrition.protein_g for p in self.products) / len(self.products)
        }


class ProductRecommender:
    """
    Product recommendation system based on user profile
    """
    
    def __init__(self, database: ProductDatabase):
        self.db = database
    
    def recommend(self, user_profile: Dict, top_n: int = 5) -> List[tuple[float, Product]]:
        """
        Recommend products based on user profile
        Returns list of (score, product) tuples
        """
        # First filter by hard constraints
        filtered_products = self._apply_hard_constraints(user_profile)
        
        # Then score remaining products
        scored_products = []
        for product in filtered_products:
            score = self._score_product(product, user_profile)
            scored_products.append((score, product))
        
        # Sort by score and return top N
        scored_products.sort(reverse=True, key=lambda x: x[0])
        return scored_products[:top_n]
    
    def _apply_hard_constraints(self, user_profile: Dict) -> List[Product]:
        """Apply must-have filters"""
        filters = {}
        
        # Budget constraint
        if 'max_price_per_serving' in user_profile:
            filters['max_price'] = user_profile['max_price_per_serving']
        
        # Dietary restrictions
        if user_profile.get('vegan', False):
            filters['vegan'] = True
        elif user_profile.get('vegetarian', False):
            filters['vegetarian'] = True
        
        if user_profile.get('lactose_intolerant', False):
            filters['lactose_free'] = True
        
        if user_profile.get('gluten_free', False):
            filters['gluten_free'] = True
        
        # Allergens
        allergens = user_profile.get('allergies', [])
        if allergens:
            filters['exclude_allergens'] = allergens
        
        # Life stage specific
        if user_profile.get('life_stage') in ['perimenopause', 'menopause', 'postmenopause']:
            filters['min_protein'] = 20  # Higher protein needs
        
        return self.db.filter(**filters)
    
    def _score_product(self, product: Product, user_profile: Dict) -> float:
        """
        Score a product for a specific user
        Total: 100 points
        """
        score = 0.0
        
        # 1. Nutritional fit (30 points)
        score += self._score_nutrition(product, user_profile)
        
        # 2. Life-stage appropriateness (30 points)
        score += self._score_lifestage(product, user_profile)
        
        # 3. Value for money (20 points)
        score += self._score_value(product, user_profile)
        
        # 4. Quality & trust (15 points)
        score += self._score_quality(product)
        
        # 5. Preference match (5 points)
        score += self._score_preferences(product, user_profile)
        
        return score
    
    def _score_nutrition(self, product: Product, user_profile: Dict) -> float:
        """Score nutritional appropriateness (30 points)"""
        score = 0.0
        
        # Protein content (15 points)
        target_protein = user_profile.get('target_protein_per_serving', 25)
        protein_ratio = min(product.nutrition.protein_g / target_protein, 1.2)
        score += protein_ratio * 15
        
        # Calorie appropriateness (5 points)
        goal = user_profile.get('goal', 'maintenance')
        if goal == 'weight_loss':
            # Prefer lower calories
            score += max(0, 5 - (product.nutrition.calories - 100) / 20)
        else:
            score += 5  # Neutral for other goals
        
        # Carb/fat content (5 points)
        if goal == 'weight_loss':
            carb_fat_score = max(0, 5 - (product.nutrition.carbs_g + product.nutrition.fat_g) / 2)
            score += carb_fat_score
        else:
            score += 5
        
        # Leucine content (5 points) - important for muscle synthesis
        leucine = product.nutrition.leucine_g or 0
        score += min(leucine / 3 * 5, 5)
        
        return min(score, 30)
    
    def _score_lifestage(self, product: Product, user_profile: Dict) -> float:
        """Score life-stage appropriateness (30 points)"""
        life_stage = user_profile.get('life_stage')
        
        if life_stage not in ['perimenopause', 'menopause', 'postmenopause']:
            return 25  # Neutral score for non-menopausal users
        
        score = 0.0
        
        # Calcium content (12 points)
        calcium = product.nutrition.calcium_mg or 0
        score += min(calcium / 400 * 12, 12)
        
        # Vitamin D content (10 points)
        vit_d = product.nutrition.vitamin_d_iu or 0
        score += min(vit_d / 300 * 10, 10)
        
        # Collagen presence (8 points)
        if ProteinType.COLLAGEN in product.protein_types or \
           ProteinType.COLLAGEN_WHEY_BLEND in product.protein_types:
            score += 8
        
        return min(score, 30)
    
    def _score_value(self, product: Product, user_profile: Dict) -> float:
        """Score value for money (20 points)"""
        budget = user_profile.get('monthly_budget', 3000)
        servings_per_day = user_profile.get('servings_per_day', 1)
        monthly_cost = product.price_per_serving_inr * servings_per_day * 30
        
        if monthly_cost > budget:
            return 0  # Over budget
        
        # Calculate value score
        budget_ratio = 1 - (monthly_cost / budget)
        
        # Also consider protein per rupee
        protein_per_rupee = product.nutrition.protein_g / product.price_per_serving_inr
        
        # Combine both factors
        score = (budget_ratio * 10) + (min(protein_per_rupee / 0.3, 1) * 10)
        
        return min(score, 20)
    
    def _score_quality(self, product: Product) -> float:
        """Score quality indicators (15 points)"""
        score = 0.0
        
        # Customer ratings (7 points)
        score += (product.avg_rating / 5) * 7
        
        # Certifications (5 points)
        cert_score = min(len(product.certifications) * 1.5, 5)
        score += cert_score
        
        # Third-party testing (3 points)
        if product.third_party_tested:
            score += 3
        
        return min(score, 15)
    
    def _score_preferences(self, product: Product, user_profile: Dict) -> float:
        """Score taste/brand preferences (5 points)"""
        score = 5  # Default
        
        # Preferred brands
        preferred_brands = user_profile.get('preferred_brands', [])
        if preferred_brands and product.brand in preferred_brands:
            score += 2
        
        # Indian brand preference
        if user_profile.get('prefer_indian_brands', False) and product.indian_brand:
            score += 1
        
        return min(score, 5)
