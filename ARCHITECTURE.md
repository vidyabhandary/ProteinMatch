# Multi-Agent Architecture - ProteinMatch

## Overview
ProteinMatch uses an intelligent multi-agent system where each agent adds real value and is called conditionally based on user needs.

## Agent Roles

### 1. **Router Agent** (Orchestrator)
**Purpose**: Intelligent workflow coordination
- Analyzes user profile to determine which agents to call
- Coordinates agent interactions
- Synthesizes multi-agent responses into coherent output

**Intelligence**: 
- Calls Nutritionist ONLY for menopause/perimenopause users
- ALWAYS calls Searcher for product recommendations
- Calls Recipe Chef ONLY when user requests a recipe

### 2. **Nutritionist Agent** (Conditional)
**Purpose**: Personalized health recommendations for women
- Specializes in menopause/perimenopause nutritional needs
- Provides calcium, vitamin D, and collagen recommendations
- Suggests protein types based on life stage and dietary restrictions

**When Called**:
- Life stage = "perimenopause", "menopause", or "postmenopause"
- Provides 2-3 sentence analysis with specific recommendations

**Value Added**: Expert nutritional context for hormonal health

### 3. **Searcher Agent** (Always)
**Purpose**: Intelligent product search
- Interprets user profiles and nutritionist recommendations
- Calls `search_products` tool with optimized parameters
- Returns formatted product recommendations

**Intelligence**:
- Extracts key parameters from JSON profile
- Auto-enables menopause_friendly flag for relevant users
- Handles dietary restrictions intelligently

**Value Added**: Query understanding and intelligent filtering

### 4. **Recipe Chef Agent** (Conditional)
**Purpose**: Personalized smoothie recipes
- Creates recipes using the top recommended product
- Tailored to user's dietary restrictions

**When Called**:
- User checks "Include Smoothie Recipe" checkbox
- Uses the #1 ranked product from search results

**Value Added**: Practical usage guidance

## Execution Flows

### Flow 1: Regular User (No Menopause, No Recipe)
```
User Profile → Router
               ↓
           Searcher → search_products()
               ↓
           5 Product Recommendations
```
**Time**: ~3-5s (1 agent + 1 tool)

### Flow 2: Menopause User (No Recipe)
```
User Profile → Router
               ↓
           Nutritionist → Health Analysis
               ↓
           Searcher → search_products()
               ↓
           Nutritionist Advice + 5 Products
```
**Time**: ~5-7s (2 agents + 1 tool)

### Flow 3: Menopause User + Recipe
```
User Profile → Router
               ↓
           Nutritionist → Health Analysis
               ↓
           Searcher → search_products()
               ↓
           Recipe Chef → Smoothie Recipe
               ↓
           Advice + Products + Recipe
```
**Time**: ~8-12s (3 agents + 1 tool)

## Performance Optimization

### Caching Strategy
- **Cache Key**: MD5 hash of profile + recipe flag
- **Cache Storage**: Streamlit session_state (persists across reruns)
- **Cache Hit**: Instant results (~0.1s) with ⚡ indicator
- **Cache Miss**: Full agent orchestration

### Cache Benefits
- Repeat searches are instant
- Reduces API costs
- Improves user experience
- Separate caches for recipe/no-recipe variants

## Why This Architecture is NOT Superfluous

### Each Agent Adds Real Value:

1. **Nutritionist**: 
   - NOT called for general users (saves time)
   - ONLY called when expertise is needed (menopause)
   - Provides specialized recommendations that affect product scoring

2. **Searcher**:
   - Interprets complex user profiles
   - Handles edge cases intelligently
   - More than just a pass-through to search_products

3. **Recipe Chef**:
   - Optional, user-controlled
   - Adds practical value when requested
   - Uses actual recommended products

4. **Router**:
   - Intelligent orchestration (not just sequential calling)
   - Conditional logic based on user needs
   - Response synthesis

## Competition Value

This architecture demonstrates:
- ✅ **Multi-agent orchestration** (Router coordinates 3 specialist agents)
- ✅ **Conditional agent calling** (intelligence, not just pipelines)
- ✅ **Real-world value** (each agent serves a purpose)
- ✅ **Performance optimization** (caching, conditional execution)
- ✅ **Tool integration** (agents use tools effectively)
- ✅ **Error handling** (graceful degradation)

## Technical Implementation

### Agent Communication
- Router calls agents via `consult_*` functions
- Agents receive JSON profiles or natural language
- Agents return formatted text responses
- Router synthesizes into final output

### Tool Usage
- `search_products`: Core product search (called by Searcher)
- `calculate_protein_needs`: Protein calculation (available to all)
- Agents wrap tools with intelligence and context

### State Management
- Session state for cache persistence
- Tracer logs for observability
- Clean separation of concerns
