# 💪 ProteinMatch: AI-Powered Protein Finder for Indian Women
**Submission Track**: Concierge Agents

> Personalized protein powder recommendations powered by a multi-agent AI system that understands women's unique health needs.

---

## 🎯 Problem Statement

**Why This Matters**

Indian women face a critical challenge when selecting protein supplements:
- **Information overload**: 100+ products with conflicting claims and jargon-heavy descriptions
- **Unique health needs**: Menopause, PCOS, and hormonal changes require specialized nutrition, but generic product reviews ignore these factors
- **Budget constraints**: Indian consumers need value-for-money analysis, not just "best product" lists
- **Dietary restrictions**: Vegetarian/vegan options, lactose intolerance, and allergen safety are often overlooked

**The Pain Point**: A 45-year-old woman entering menopause needs calcium-enriched protein for bone health, but search engines and e-commerce sites return generic "whey protein" results without considering her life stage, budget (₹2000/month), or lactose intolerance.

**Impact**: Poor protein choices lead to wasted money, unmet health goals, and missed opportunities for preventive health care.

---

## ✨ Solution: Multi-Agent Orchestration

ProteinMatch solves this through **intelligent agent coordination** where each AI specialist adds real value:

### Why Agents?
Unlike a single LLM that tries to do everything, our system uses **four specialized agents** that work together conditionally:

1. **Router Agent** (Orchestrator): Analyzes the user profile and decides which experts to call
2. **Nutritionist Agent** (Conditional): Provides menopause-specific advice *only when needed*
3. **Searcher Agent** (Always): Translates health needs into database queries and ranks products using a 100-point scoring system
4. **Recipe Chef Agent** (Optional): Creates personalized smoothie recipes *on request*

**Key Differentiator**: Agents are called **conditionally**, not sequentially. The system adapts to user needs:
- Regular users get fast results (1 agent, ~3s)
- Menopause users get health advice + products (2 agents, ~7s)
- Recipe requests trigger the chef (3 agents, ~10s)

This is **not** a simple RAG chatbot. It's an orchestrated workflow where agents use tools, maintain context, and synthesize outputs.

---

## 🏗️ Architecture

### Multi-Agent System Design

```
┌─────────────────────────────────────────────────────────────┐
│                     USER PROFILE                            │
│  {age: 45, menopause, budget: ₹2000, lactose_intolerant}   │
└────────────────────┬────────────────────────────────────────┘
                     │
                     ▼
        ┌────────────────────────┐
        │   ROUTER AGENT         │  ← Gemini 2.0 Flash
        │  (Orchestrator)        │     (Intelligent routing)
        └───────┬────────────────┘
                │
      ┌─────────┴─────────┐
      │                   │
      ▼                   ▼
┌─────────────┐     ┌──────────────┐
│NUTRITIONIST │     │   SEARCHER   │ ← Gemini 2.0 Flash
│   AGENT     │     │    AGENT     │    (Tool usage)
│(Conditional)│     │  (Always)    │
└─────┬───────┘     └──────┬───────┘
      │                    │
      │ Menopause Advice   │ Calls search_products()
      │                    ▼
      │              ┌──────────────┐
      │              │Product DB    │
      │              │(30 products) │
      │              └──────┬───────┘
      │                     │
      │              Scored Results
      │                     │
      └─────────┬───────────┘
                │
         Synthesize Response
                │
                ▼
      ┌──────────────────┐
      │  RECIPE CHEF     │ ← Gemini 2.0 Flash
      │  (On Request)    │    (Creative generation)
      └────────┬─────────┘
               │
               ▼
    ┌──────────────────────┐
    │  FINAL OUTPUT        │
    │ • Health advice      │
    │ • 5 ranked products  │
    │ • Optional recipe    │
    └──────────────────────┘
```

### Key Concepts Applied

This project demonstrates **3+ core agent concepts** from the course:

1. **Multi-Agent Workflows** ✅
   - Router coordinates specialist agents (Nutritionist, Searcher, Chef)
   - Conditional calling based on user profile parsing
   - Response synthesis from multiple agents

2. **Tools/Function Calling** ✅
   - `search_products()`: Filters 30 products using a 100-point scoring algorithm
   - `calculate_protein_needs()`: Computes daily protein targets based on weight/activity
   - Agents call tools via Google ADK's function calling

3. **Sequential Agent Chains** ✅
   - Nutritionist → Searcher (health advice informs product ranking)
   - Searcher → Recipe Chef (top product becomes recipe ingredient)

**Bonus Features**:
- **Caching**: SearchCache stores results (MD5 hash of profile) for instant repeat queries
- **Error Handling**: Graceful fallbacks for API rate limits, async event loop conflicts (nest_asyncio)
- **Observability**: TraceLog system tracks all agent calls for debugging

---

## 🚀 Setup Instructions

### Prerequisites
- Python 3.9+
- Google API Key ([Get free key](https://aistudio.google.com/apikey))

### Installation

1. **Clone the repository**:
   ```bash
   git clone https://github.com/vidyabhandary/ProteinMatch.git
   cd ProteinMatch
   ```

2. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

3. **Configure API Key**:
   Create a `.env` file in the project root:
   ```
   GOOGLE_API_KEY=your_api_key_here
   ```

4. **Run the app**:
   ```bash
   streamlit run app.py
   ```

5. **Open in browser**:
   Navigate to `http://localhost:8501`

---

## 🎬 Demo Flow

### Scenario 1: Regular User (Fast)
**Profile**: 30 years old, athlete, no menopause
- **Agents Called**: Searcher only
- **Response Time**: ~3-5 seconds
- **Output**: 5 ranked products optimized for athletic performance

### Scenario 2: Menopause User (Expert Advice)
**Profile**: 45 years old, menopause, sedentary, lactose intolerant
- **Agents Called**: Nutritionist → Searcher
- **Response Time**: ~5-7 seconds
- **Output**: 
  - Nutritionist advice: "Focus on calcium-rich whey isolate with 200mg+ calcium per serving"
  - 5 products ranked with menopause-friendly scoring (calcium, vitamin D, collagen)

### Scenario 3: Full Experience (Advice + Products + Recipe)
**Profile**: Same as above + "Include Smoothie Recipe" checked
- **Agents Called**: Nutritionist → Searcher → Recipe Chef
- **Response Time**: ~8-12 seconds
- **Output**: Everything from Scenario 2 + a personalized smoothie recipe using the #1 ranked product

---

## 🛠️ Tech Stack

- **AI Framework**: Google ADK (Agent Development Kit)
- **LLM**: Gemini 2.0 Flash (all agents)
- **Frontend**: Streamlit
- **Backend**: Python 3.11
- **Data**: JSON product database (30 curated protein powders)
- **Caching**: Custom SearchCache (MD5-based LRU)

---

## 📖 Project Journey

### Challenges \u0026 Solutions

1. **Challenge**: Nested async calls caused `RuntimeError` (event loop already running)
   - **Solution**: Implemented `nest_asyncio` to allow nested `asyncio.run()` calls when Router (async) calls other agents

2. **Challenge**: API rate limits (15 RPM on free tier) cause failures in complex flows
   - **Solution**: Implemented SearchCache to store results; cache hits return instantly (~0.1s)

3. **Challenge**: Generic product search returned irrelevant results
   - **Solution**: Built a 100-point scoring system with 5 categories:
     - Nutritional Fit (30 pts): Protein content, calories, leucine
     - Life Stage Match (25 pts): Calcium, vitamin D, collagen (for menopause)
     - Value for Money (20 pts): Budget headroom, protein-per-rupee
     - Quality \u0026 Trust (15 pts): Ratings, certifications, third-party testing
     - Preference Match (10 pts): Brand loyalty, Indian brands

4. **Challenge**: Users with very low budgets got "no results"
   - **Solution**: Softened price filter; if no products fit budget, show 3 cheapest options with a warning

### Development Process

1. **1**: Built single-agent prototype with hardcoded search
2. **2**: Implemented multi-agent architecture with Router
3. **3**: Added conditional routing (Nutritionist for menopause only)
4. **4**: Optimized with caching, error handling, and UI polish

---

## 📊 Evaluation Notes

### Scoring System Validation
- **Test Case 1** (Budget ₹2222/month, 1 serving/day): 
  - Top result: Nakpro Platinum Whey Isolate (₹65/serving, 28g protein) → Score: 72.7/100
  - Ranking logic: High protein (15 pts), fits budget perfectly (20 pts), excellent rating (12 pts)

- **Test Case 2** (Menopause, low budget ₹1000/month):
  - Top result: Oziva Protein \u0026 Herbs with Collagen (₹50/serving, 360mg calcium) → Score: 75.2/100
  - Ranking logic: Menopause-friendly (calcium 12 pts, collagen 8 pts), affordable (18 pts)

### Agent Orchestration Validation
- **Test Flow 1**: Regular user → Called Searcher only ✅
- **Test Flow 2**: Menopause user → Called Nutritionist + Searcher ✅
- **Test Flow 3**: Recipe request → Called all 3 agents ✅


---

## 🏆 Why This Solution Wins

1. **Real-World Impact**: Solves a genuine problem for 200M+ Indian women
2. **Intelligent Orchestration**: Agents add measurable value, not just complexity
3. **Performance Optimization**: Caching + conditional execution = fast UX
4. **Technical Depth**: Handles async complexity, rate limits, edge cases
5. **Scalability**: Modular design allows adding new agents (e.g., DietitianAgent, ExerciseAgent)

---

## 📝 License
MIT License

---

## 👥 Vidya Bhandary
Built with ❤️ for the Kaggle Agents Intensive Capstone Project
