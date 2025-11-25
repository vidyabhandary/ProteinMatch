"""
Multi-Agent Orchestration System for ProteinMatch

This module implements a hierarchical multi-agent system using Google's Agent Development Kit (ADK).
The architecture demonstrates key agent concepts:
  - Agent coordination (Router orchestrates specialist agents)
  - Conditional agent calling (intelligence, not just pipelines)
  - Tool usage (agents call search_products, calculate_protein_needs)
  - Sequential workflows (Nutritionist → Searcher → Recipe Chef)

Architecture:
  Router Agent (Orchestrator)
    ├── Nutritionist Agent (Conditional: menopause/perimenopause users only)
    ├── Searcher Agent (Always: product recommendations)
    └── Recipe Chef Agent (Conditional: when user requests recipe)

Technical Notes:
  - All agents use Gemini 2.0 Flash via Google ADK
  - Retry logic handled internally by ADK's HTTP client
  - Async/sync interop via nest_asyncio (avoids event loop conflicts)
"""
import os
from google.adk import Agent
from google.adk.runners import InMemoryRunner, types
from tools import search_products, calculate_protein_needs
from dotenv import load_dotenv

load_dotenv()



# Ensure API Key is set for ADK
# RETRY CONFIGURATION (Reference Only)
# Google ADK handles retries internally via the model's HTTP client.
# This configuration documents the retry behavior for reference:
#   - Max 5 retry attempts with exponential backoff (7x multiplier)
#   - Initial delay: 1 second
#   - Retries on: 429 (rate limit), 500/503/504 (server errors)
# Note: RETRY_CONFIG cannot be passed to Agent() constructor; ADK manages retries automatically.
RETRY_CONFIG = types.HttpRetryOptions(
    attempts=5,  # Maximum retry attempts
    exp_base=7,  # Delay multiplier
    initial_delay=1,  # Initial delay before first retry (in seconds)
    http_status_codes=[429, 500, 503, 504]  # Retry on these HTTP errors
)

if not os.getenv("GOOGLE_API_KEY"):
    print("Warning: GOOGLE_API_KEY not found.")


# --- Observability: Tracing ---
class TraceLog:
    def __init__(self):
        self.logs = []

    def log(self, agent_name, action, details):
        entry = f"[{agent_name}] {action}: {details}"
        self.logs.append(entry)
        try:
            print(entry)
        except UnicodeEncodeError:
            # Fallback for consoles that don't support special characters
            print(entry.encode('ascii', 'replace').decode('ascii'))

    def get_logs(self):
        return "\n".join(self.logs)

tracer = TraceLog()

# --- Helper to run agent ---
async def run_agent_async(agent, user_input, session_id="default"):
    """
    Async version of run_agent using Google ADK's recommended async methods.
    
    This function handles the complexity of:
      1. Creating/reusing sessions
      2. Running the agent asynchronously (returns an event stream)
      3. Extracting the final model response from the event history
    
    Why async? Google ADK's InMemoryRunner uses async I/O for Gemini API calls,
    which is more efficient than blocking synchronous calls.
    
    Args:
        agent: The Agent instance to run
        user_input: The user's message (string)
        session_id: Unique session ID for conversation history
    
    Returns:
        str: The agent's final response text
    """
    # Note: RETRY_CONFIG is defined but Google ADK handles retries internally
    # The retry configuration is built into the model's HTTP client
    runner = InMemoryRunner(agent=agent, app_name="default")
    
    # Ensure session exists (async)
    try:
        await runner.session_service.create_session(app_name="default", user_id="user", session_id=session_id)
    except Exception:
        # Session might already exist, which is fine
        pass
    
    # Create Content object
    message = types.Content(role="user", parts=[types.Part(text=user_input)])
    
    # run_async returns an async generator of events (streaming)
    async for event in runner.run_async(user_id="user", session_id=session_id, new_message=message):
        pass
    
    # Get session to retrieve history (async)
    session = await runner.session_service.get_session(app_name="default", user_id="user", session_id=session_id)
    
    if session and session.events:
        # Extract the last model response from events
        # Events are stored in chronological order
        for event in reversed(session.events):
            # Check if this is a model turn complete event with content
            if hasattr(event, 'content') and event.content:
                if hasattr(event.content, 'role') and event.content.role == 'model':
                    if hasattr(event.content, 'parts') and event.content.parts:
                        return event.content.parts[0].text
    return "No response from agent."



def run_agent(agent, user_input, session_id="default"):
    """
    Synchronous wrapper for run_agent_async.
    
    TECHNICAL CHALLENGE: Router (async) calls this function from within an async context,
    but asyncio.run() cannot be called when an event loop is already running.
    
    SOLUTION: Use nest_asyncio to allow nested asyncio.run() calls.
    This is necessary because:
      1. Google ADK's InMemoryRunner is async
      2. Router agent (async) calls consult_nutritionist/consult_searcher
      3. Those functions call run_agent(), which needs to run async code
      4. We can't use 'await' because consult_* are called as tools (not coroutines)
    
    Implementation:
      - Detect if we're already in an async context (get_running_loop())
      - If yes: Apply nest_asyncio.apply() and use asyncio.run()
      - If no: Just use asyncio.run() normally
    
    Args:
        agent: The Agent instance to run
        user_input: The user's message (string)
        session_id: Unique session ID for conversation history
    
    Returns:
        str: The agent's final response text
    """
    import asyncio
    
    try:
        # Check if we're already in an async context
        loop = asyncio.get_running_loop()
        # If we get here, we're in an async context
        # We need to use nest_asyncio or create a task
        import nest_asyncio
        nest_asyncio.apply()
        return asyncio.run(run_agent_async(agent, user_input, session_id))
    except RuntimeError:
        # No event loop running, safe to use asyncio.run()
        return asyncio.run(run_agent_async(agent, user_input, session_id))


# --- 1. Nutritionist Agent ---
NUTRITIONIST_PROMPT = """
You are an Expert Nutritionist specializing in women's health in India.

Your role: Analyze the user's profile and provide personalized protein recommendations.

Focus areas:
1. **Life Stage Needs**:
   - Menopause/Perimenopause: Recommend calcium-rich, collagen-boosting proteins (whey isolate, collagen blends)
   - Postmenopause: Focus on bone health (calcium, vitamin D)
   - General: Standard protein recommendations

2. **Activity Level**:
   - Sedentary: 0.8g/kg body weight
   - Active: 1.2g/kg body weight
   - Athlete: 1.6-2.0g/kg body weight

3. **Dietary Restrictions**:
   - Vegan: Recommend pea, rice, or soy protein
   - Lactose intolerant: Recommend isolates or plant-based
   - Gluten-free: Ensure gluten-free options

Output Format:
Provide a brief analysis (2-3 sentences) with specific recommendations.
Example: "For a 45-year-old woman in perimenopause, I recommend whey protein isolate with added calcium. Focus on products with at least 200mg calcium per serving to support bone health. Consider collagen-boosting formulas."
"""

def create_nutritionist():
    return Agent(
        name="nutritionist",
        model='gemini-2.5-flash', 
        instruction=NUTRITIONIST_PROMPT
    )

# --- 2. Search Agent ---
SEARCH_PROMPT = """
You are an Intelligent Product Search Specialist for the Indian protein powder market.

Your role: Interpret user profiles and nutritionist recommendations to find the best matching products.

Tools:
- `search_products(query, max_price, vegan, menopause_friendly)` - Search the product database
- `calculate_protein_needs(weight_kg, activity_level)` - Calculate protein requirements

Intelligent Search Process:
1. **Analyze the input**: Look for JSON profile or nutritionist recommendations
2. **Extract key parameters**:
   - Life stage (menopause/perimenopause) → Set menopause_friendly=True
   - Dietary restrictions (vegan, lactose intolerant) → Set vegan=True if needed
   - Budget constraints → Extract max_price
3. **Call search_products**: Pass the JSON profile as the `query` parameter
4. **Present results**: Return the search results EXACTLY as provided by the tool

CRITICAL RULES:
- If input contains JSON (starts with '{'), pass it DIRECTLY to search_products(query='...')
- Do NOT parse or modify the JSON
- Do NOT use max_price, vegan, menopause_friendly parameters when passing JSON (the tool extracts them)
- ALWAYS call the search_products tool - never skip it

Example:
Input: "{"age": 45, "life_stage": "menopause", ...}"
Action: search_products(query='{"age": 45, "life_stage": "menopause", ...}')
"""

def create_search_agent():
    return Agent(
        name="searcher",
        model='gemini-2.5-flash', 
        instruction=SEARCH_PROMPT,
        tools=[search_products, calculate_protein_needs]
    )

# --- 3. Recipe Agent (Parallel) ---
RECIPE_PROMPT = """
You are a Culinary Expert in Indian Foods.
Input: A type of protein (e.g., "Pea Protein", "Whey").
Output: A delicious, simple smoothie recipe using that protein.
"""

def create_recipe_agent():
    return Agent(
        name="recipe_chef",
        model='gemini-2.5-flash', 
        instruction=RECIPE_PROMPT
    )

# --- 4. Router Agent (Orchestrator) ---
ROUTER_PROMPT = """
You are the "Protein Concierge" Router - an intelligent orchestrator for women's protein powder recommendations.

Your goal: Coordinate a team of specialist agents to provide personalized, accurate recommendations.

Team:
1. **Nutritionist**: Provides personalized health recommendations (menopause support, dietary needs)
2. **Searcher**: Finds matching products from the database
3. **RecipeChef**: Creates personalized smoothie recipes

Intelligent Orchestration Rules:

1. **Analyze the user profile** (from JSON input):
   - Check life_stage field
   - Check dietary restrictions
   - Check if recipe is requested (include_recipe field)

2. **Conditional Agent Calling**:
   - **Nutritionist**: Call ONLY if life_stage is "perimenopause", "menopause", or "postmenopause"
     → Provides specialized recommendations for hormonal health
   - **Searcher**: ALWAYS call with the full profile JSON
     → Finds matching products
   - **RecipeChef**: Call ONLY if include_recipe=true in the profile
     → Creates recipe using the top recommended product

3. **Response Synthesis**:
   - If Nutritionist was called: Start with their recommendations
   - ALWAYS include Searcher's product list EXACTLY as provided (do not reformat)
   - If RecipeChef was called: Append the recipe at the end

CRITICAL:
- NEVER skip the Searcher - it must ALWAYS be called
- Pass the FULL JSON profile to Searcher without modification
- Preserve the exact formatting of product recommendations from Searcher

Example Flow:
Input: {"age": 45, "life_stage": "menopause", "include_recipe": true, ...}
1. Call Nutritionist (because life_stage = menopause)
2. Call Searcher (always)
3. Call RecipeChef (because include_recipe = true)
4. Synthesize: Nutritionist advice + Product list + Recipe
"""

def consult_nutritionist(user_profile: str):
    tracer.log("Router", "Calling", "Nutritionist Agent")
    agent = create_nutritionist()
    response_text = run_agent(agent, user_profile, session_id="nutritionist_session")
    tracer.log("Nutritionist", "Response", response_text[:50] + "...")
    return response_text

def consult_searcher(criteria: str):
    tracer.log("Router", "Calling", "Search Agent")
    agent = create_search_agent()
    response_text = run_agent(agent, criteria, session_id="searcher_session")
    
    # Handle None response
    if not response_text:
        tracer.log("Searcher", "Error", "No response from Searcher agent")
        return "No products found. Please try adjusting your criteria."
    
    if "no products" in response_text.lower():
        tracer.log("Router", "Loop Triggered", "No products found. Retrying.")
        broader_criteria = criteria + " (Ignore specific flavors)"
        response_text = run_agent(agent, broader_criteria, session_id="searcher_session")
        tracer.log("Searcher", "Retry Response", response_text[:50] + "..." if response_text else "Still no response")
        
    tracer.log("Searcher", "Response", response_text[:50] + "..." if response_text else "No response")
    return response_text if response_text else "No products found."

def consult_recipe_chef(protein_type: str):
    tracer.log("Router", "Calling", "Recipe Agent")
    agent = create_recipe_agent()
    response_text = run_agent(agent, protein_type, session_id="recipe_session")
    tracer.log("RecipeChef", "Response", response_text[:50] + "...")
    return response_text

def create_router():
    return Agent(
        name="router",
        model='gemini-2.5-flash',
        instruction=ROUTER_PROMPT,
        tools=[consult_nutritionist, consult_searcher, consult_recipe_chef]
    )
