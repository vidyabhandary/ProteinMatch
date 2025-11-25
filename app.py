"""
ProteinMatch - Streamlit Application

Main entry point for the multi-agent protein recommendation system.
This UI demonstrates:
  - Streamlit form design with 13 input fields (age, weight, dietary restrictions, etc.)
  - Caching strategy via SearchCache (MD5-based cache keys for instant repeat queries)
  - Integration with multi-agent orchestration (Router agent)
  - Observability (TraceLog for agent debugging)

User Flow:
  1. Fill profile form → Submit
  2. Check cache (if hit: instant results, if miss: run agents)
  3. Router decides which agents to call based on profile
  4. Display results (health advice + 5 ranked products + optional recipe)
"""
import streamlit as st
import os
import json
from agents import create_router, tracer, run_agent
from tools import calculate_protein_needs
from search_cache import SearchCache
from dotenv import load_dotenv

load_dotenv()

st.set_page_config(page_title="Protein Match", page_icon="💪", layout="wide")

st.title("💪 ProteinMatch")
st.caption("AI-Powered Smart Protein Finder for Indian Women")


# Sidebar - API Key Configuration (Hidden if set)
with st.sidebar:
    if not os.getenv("GOOGLE_API_KEY"):
        st.warning("⚠️ API Key: Not configured")
        api_key = st.text_input("Enter Google API Key", type="password", key="api_key_input", 
                                help="Get your free API key from https://aistudio.google.com/apikey")
        if api_key:
            os.environ["GOOGLE_API_KEY"] = api_key
            st.rerun()

# Initialize Router
# Initialize Router
if os.getenv("GOOGLE_API_KEY"):
    try:
        # Always recreate the router to ensure it uses the latest tracer instance
        # (Fixes issue where logs don't show up after code changes)
        st.session_state.router = create_router()
    except Exception as e:
        st.error(f"Error initializing: {e}")

# Initialize Search Cache (persists across reruns)
if "search_cache" not in st.session_state:
    st.session_state.search_cache = SearchCache(max_size=100)

# Main Content - Compact Header
h1, h2 = st.columns([2, 3])
with h1:
    st.markdown("### 📋 Your Profile")
with h2:
    st.info("💡 **Tip:** Fill the form below for personalized recommendations.")


with st.form("user_profile_form"):
    # Row 1: Personal Details (5 cols)
    c1, c2, c3, c4, c5 = st.columns(5)
    with c1:
        age = st.number_input("Age", 18, 100, 30)
    with c2:
        weight = st.number_input("Weight (kg)", 30.0, 200.0, 60.0, step=0.5)
    with c3:
        life_stage = st.selectbox("Life Stage", ["Not Applicable", "Perimenopause", "Menopause", "Postmenopause"])
    with c4:
        goal = st.selectbox("Goal", ["General Health", "Weight Loss", "Muscle Building", "Recovery"])
    with c5:
        activity_level = st.selectbox("Activity", ["Sedentary", "Active", "Athlete"])

    # Row 2: Dietary (5 cols)
    d1, d2, d3, d4, d5 = st.columns(5)
    with d1:
        vegan = st.checkbox("🌱 Vegan")
    with d2:
        vegetarian = st.checkbox("🥛 Vegetarian")
    with d3:
        lactose_intolerant = st.checkbox("🚫 Lactose Free")
    with d4:
        gluten_free = st.checkbox("🌾 Gluten Free")
    with d5:
        prefer_indian = st.checkbox("🇮🇳 Indian Brands")

    # Row 2.5: Recipe Option (1 col)
    st.checkbox("🥤 Include Smoothie Recipe", key="include_recipe", help="Get a personalized smoothie recipe with your recommendations")

    # Row 3: Budget & Allergies (2 cols)
    b1, b2 = st.columns([1, 2])
    with b1:
        monthly_budget = st.number_input("Monthly Budget (Rs)", 500, 10000, 2000, step=100)
    with b2:
        allergies = st.multiselect("Allergies", ["Soy", "Dairy", "Nuts", "Eggs", "Gluten"])

    # Row 4: Brands & Servings (2 cols)
    e1, e2 = st.columns([3, 1])
    with e1:
        preferred_brands = st.multiselect("Preferred Brands", 
            ["MuscleBlaze", "Optimum Nutrition", "MyProtein", "Oziva", "Wellbeing Nutrition", "Nakpro", "HealthKart"])
    with e2:
        servings_per_day = st.number_input("Servings/Day", 1, 3, 1)

    # Submit
    st.markdown("---")
    submit = st.form_submit_button("🔍 Find My Perfect Protein", type="primary", use_container_width=True)

# Handle Form Submission
if submit:
    if "router" not in st.session_state:
        st.error("❌ Please configure your Google API Key in the sidebar first.")
    else:
        # Calculate protein needs
        target_protein = calculate_protein_needs(weight, activity_level.lower())
        
        # Budget Calculation: Convert monthly budget to max price per serving
        # Formula: max_price_per_serving = monthly_budget / (servings_per_day × 30 days)
        # Example: ₹2000/month ÷ (1 serving/day × 30) = ₹66.67/serving
        # This ensures recommended products fit within the user's budget
        max_price = monthly_budget / (servings_per_day * 30)
        
        # Build user profile (JSON format for Router agent)
        user_profile = {
            "age": age,
            "life_stage": life_stage.lower() if life_stage != "Not Applicable" else "",
            "goal": goal.lower().replace(" ", "_"),
            "activity_level": activity_level.lower(),
            "weight_kg": weight,
            "target_protein": target_protein,
            "vegan": vegan,
            "vegetarian": vegetarian,
            "lactose_intolerant": lactose_intolerant,
            "gluten_free": gluten_free,
            "prefer_indian_brands": prefer_indian,
            "allergies": [a.lower() for a in allergies],
            "max_price_per_serving": max_price,
            "monthly_budget": monthly_budget,
            "preferred_brands": preferred_brands,
            "servings_per_day": servings_per_day,
            "include_recipe": st.session_state.get("include_recipe", False),
        }

        
        st.session_state.user_profile = user_profile
        st.session_state.show_results = True
        st.rerun()

# Results Section
if st.session_state.get("show_results", False):
    st.divider()
    st.subheader("🎯 Recommendations")
    
    # Get the profile
    profile = st.session_state.get("user_profile", {})
    # Show summary
    st.info(f"📊 **Your Profile**: {profile.get('age')} years old, {profile.get('activity_level')} activity level, "
           f"Target: {profile.get('target_protein', 'N/A')}g protein/day, Budget: Rs.{profile.get('max_price_per_serving')}/serving")
    
    # CACHING STRATEGY
    # Cache Key: MD5 hash of profile JSON + recipe flag
    # Why? Same profile should return same results instantly (no API calls)
    # Cache invalidation: Different profile or recipe toggle creates new key
    # Performance: Cache hit = ~0.1s (vs 3-10s for agent calls)
    profile_json = json.dumps(profile)
    
    # Create cache key with recipe flag (separate caches for with/without recipe)
    cache_key_profile = profile.copy()
    cache_key_profile['_cache_recipe'] = profile.get("include_recipe", False)
    
    cached_results = st.session_state.search_cache.get(cache_key_profile)
    
    if cached_results:
        # Cache hit - show results instantly (no agents called)
        st.markdown("⚡")  # Subtle cache indicator
        tracer.logs = []
        tracer.log("Cache", "Hit", "Retrieved results from cache")
        st.markdown(cached_results)
    else:
        # Cache miss - run multi-agent orchestration
        with st.spinner("🧠 AI Agents working..."):
            try:
                tracer.logs = []
                
                # Build query for Router with full profile
                query = f"Find protein powders for this user profile. Here is the profile JSON: {profile_json}"
                
                # Router will intelligently decide which agents to call
                # Example flows:
                #   - Regular user: Searcher only (~3s)
                #   - Menopause user: Nutritionist → Searcher (~7s)
                #   - With recipe: Nutritionist → Searcher → Chef (~10s)
                response_text = run_agent(st.session_state.router, query, session_id="streamlit_session")
                
                # Cache the complete response for future identical queries
                st.session_state.search_cache.set(cache_key_profile, response_text)
                
                if response_text:
                    st.markdown(response_text)
                else:
                    st.warning("⚠️ No recommendations found.")
                
            except Exception as e:
                st.error(f"Error: {str(e)}")

    
    if st.button("🔄 New Search", use_container_width=True):
        st.session_state.show_results = False
        if "quick_search" in st.session_state: del st.session_state.quick_search
        st.rerun()

# Footer info
with st.expander("ℹ️ How It Works"):
    st.markdown("We analyze your profile (Age, Goal, Diet) against 30+ products using a 100-point scoring system.")

# Agent Logs (Moved to bottom)
if st.session_state.get("show_results", False):
    with st.expander("🔍 View Agent Logs"):
        st.code(tracer.get_logs(), language="text")

st.caption("💪 ProteinMatch | Powered by Google ADK")
