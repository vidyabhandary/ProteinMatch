"""
Simple caching mechanism for search results.
Stores results in memory with profile hash as key.
"""
import hashlib
import json
from typing import Optional

class SearchCache:
    def __init__(self, max_size: int = 100):
        self.cache = {}
        self.max_size = max_size
        self.access_order = []  # For LRU eviction
    
    def _hash_profile(self, profile: dict) -> str:
        """Create a hash key from the user profile."""
        # Include all profile fields (including include_recipe) in hash
        profile_str = json.dumps(profile, sort_keys=True)
        return hashlib.md5(profile_str.encode()).hexdigest()
    
    def get(self, profile: dict) -> Optional[str]:
        """Retrieve cached results if available."""
        key = self._hash_profile(profile)
        if key in self.cache:
            # Move to end (most recently used)
            self.access_order.remove(key)
            self.access_order.append(key)
            return self.cache[key]
        return None
    
    def set(self, profile: dict, results: str):
        """Store results in cache."""
        key = self._hash_profile(profile)
        
        # Evict oldest if at capacity
        if len(self.cache) >= self.max_size and key not in self.cache:
            oldest = self.access_order.pop(0)
            del self.cache[oldest]
        
        self.cache[key] = results
        if key not in self.access_order:
            self.access_order.append(key)
    
    def clear(self):
        """Clear all cached results."""
        self.cache.clear()
        self.access_order.clear()

# Global cache instance
search_cache = SearchCache(max_size=100)
