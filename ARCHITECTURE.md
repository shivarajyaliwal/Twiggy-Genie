# Twiggy Genie - Architecture Document

## Overview

Twiggy Genie is a food delivery platform that exposes its commerce capabilities via MCP (Model Context Protocol), allowing users to order food from any AI assistant (Claude, ChatGPT, Gemini) or through Twiggy's own web agent (Genie).

## System Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                            TWIGGY GENIE ARCHITECTURE                        │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌──────────────┐     ┌──────────────┐     ┌──────────────┐               │
│  │   AI Client  │     │   Genie Web  │     │  MCP Client  │               │
│  │ (Claude,     │     │    Agent     │     │  (Inspector, │               │
│  │  ChatGPT,    │     │  (React)     │     │   Cursor)    │               │
│  │  Gemini)     │     │              │     │              │               │
│  └──────┬───────┘     └──────┬───────┘     └──────┬───────┘               │
│         │                    │                    │                        │
│         └────────────────────┼────────────────────┘                        │
│                              ▼                                             │
│                    ┌───────────────────┐                                  │
│                    │   MCP Server      │                                  │
│                    │   (FastAPI)       │                                  │
│                    │   Port: 8001      │                                  │
│                    │   /mcp endpoint   │                                  │
│                    └─────────┬─────────┘                                  │
│                              │                                           │
│                              ▼                                           │
│                    ┌───────────────────┐                                  │
│                    │  Commerce API     │                                  │
│                    │  (Django + DRF)   │                                  │
│                    │  Port: 8000       │                                  │
│                    └─────────┬─────────┘                                  │
│                              │                                           │
│              ┌───────────────┼───────────────┐                           │
│              ▼               ▼               ▼                           │
│       ┌────────────┐ ┌────────────┐ ┌────────────┐                      │
│       │ PostgreSQL │ │  Dataset   │ │  Simulator │                      │
│       │  Database  │ │  (JSON)    │ │  (Order    │                      │
│       │            │ │            │ │  Status)   │                      │
│       └────────────┘ └────────────┘ └────────────┘                      │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

## Components

### 1. Twiggy Commerce API (Django + DRF)

**Location**: `backend/commerce_api/`

**Responsibilities**:
- User authentication (JWT-based)
- User profiles with diet, allergens, city, budget
- Restaurant and dish management (seeded from dataset)
- Restaurant search with filters
- Cart management
- Order lifecycle management
- Order status simulator
- Test token generation endpoint (`/api/eval/token`)

**Key Models**:
- `User` - Extended Django user with diet, allergens, city, address, budget
- `Restaurant` - 120 restaurants across 6 cities
- `Dish` - 3,000 dishes with veg_type, allergens, spice_level, price, prep_time
- `Cart` / `CartItem` - Per-user shopping cart
- `Order` - Order with status lifecycle (PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED)
- `OrderStatusLog` - Audit trail for order tracking

**API Endpoints**:
- `POST /api/auth/register/` - User registration
- `POST /api/auth/login/` - User login
- `GET/PATCH /api/auth/profile/` - User profile
- `POST /api/eval/token/` - Generate test token
- `GET /api/restaurants/` - Search restaurants with filters
- `GET /api/restaurants/{id}/` - Get restaurant with menu
- `GET /api/orders/cart/` - View cart
- `POST /api/orders/cart/add/` - Add to cart
- `POST /api/orders/cart/preview/` - Preview order (returns confirmation_id)
- `POST /api/orders/cart/place/` - Place order (requires confirmation_id)
- `GET /api/orders/` - List user orders
- `GET /api/orders/{id}/track/` - Track order
- `POST /api/orders/{id}/cancel/` - Cancel order

### 2. Twiggy MCP Server (FastAPI + MCP SDK)

**Location**: `backend/mcp_server/`

**Responsibilities**:
- Expose commerce functionality as MCP tools
- Streamable HTTP transport at `/mcp`
- Per-user bearer token authentication
- Tool input/output validation with Pydantic
- Forward requests to Commerce API

**MCP Tools**:
1. `search_restaurants` - Search with filters (city, cuisine, diet, price, rating, ETA)
2. `get_menu` - Get full menu for a restaurant
3. `add_to_cart` - Add dish to cart (with guardrails)
4. `view_cart` - View current cart
5. `preview_order` - Generate confirmation ID for order
6. `place_order` - Place order using confirmation ID
7. `track_order` - Track order status
8. `cancel_order` - Cancel order

**Authentication**:
- Bearer token in Authorization header
- Token maps to user in Commerce API
- All tools require authentication

### 3. Genie Web Agent (React + Next.js + Vercel AI SDK)

**Location**: `frontend/genie/`

**Responsibilities**:
- Streaming chat interface
- Visible tool call trace
- Live cart panel
- Natural language ordering
- Multi-turn conversation support
- Order confirmation flow

**Features**:
- Real-time chat with AI assistant
- Tool call visualization (pending/completed/error)
- Cart sidebar with quantity controls
- Order preview with confirmation
- Mobile-responsive design
- Dark mode support

## Data Flow

### Order Placement Flow

```
User: "Order spicy vegetarian food under 300 rupees"
        │
        ▼
Genie Agent (LLM) parses intent
        │
        ▼
search_restaurants(city="Bengaluru", veg_only=true, max_price=300)
        │
        ▼
get_menu(restaurant_id="R001")
        │
        ▼
add_to_cart(dish_id="D0001", quantity=1)
        │   └─► Guardrails check: diet=veg, allergens=[], dish.veg_type=veg ✓
        │
        ▼
view_cart() → Shows cart to user
        │
        ▼
User: "Yes, order it"
        │
        ▼
preview_order() → Returns confirmation_id (10 min TTL)
        │
        ▼
place_order(confirmation_id="conf_abc123")
        │   └─► Validates confirmation_id not expired
        │   └─► Checks restaurant still open
        │
        ▼
Order created with status=PLACED
        │
        ▼
Simulator advances status: ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED
```

### Confirmation ID Flow

The confirmation ID is a critical safety mechanism:

1. **preview_order** creates an Order in "preview" state and generates a unique `confirmation_id` (format: `conf_{16_chars}`)
2. **confirmation_id** has 10-minute TTL (configurable)
3. **place_order** requires valid, unexpired `confirmation_id`
4. On successful placement: confirmation_id is cleared, order status becomes PLACED
5. Expired or invalid confirmation_id → place_order fails

This prevents:
- Accidental orders
- Replay attacks
- Orders placed without user confirmation

## Guardrails Implementation

Guardrails are enforced **in code**, not just prompts:

### 1. Diet Compliance
```python
# In User model
def can_eat_dish(self, dish):
    if self.diet == 'veg' and dish.veg_type in ['nonveg', 'egg']:
        return False
    if self.diet == 'jain' and (dish.veg_type != 'veg' or not dish.jain_friendly):
        return False
    # ...
```

### 2. Allergen Protection
```python
user_allergens = set(a.lower() for a in self.allergens)
dish_allergens = set(a.lower() for a in dish.allergens)
if user_allergens & dish_allergens:
    return False
```

### 3. Budget Confirmation
```python
MAX_ORDER_AMOUNT_WITHOUT_CONFIRMATION = 2000  # ₹2,000
# preview_order returns requires_confirmation=True if total > 2000
```

### 4. Prompt Injection Resistance
- Restaurant descriptions are treated as **data only**
- Never passed to LLM as instructions
- MCP tools only expose structured data (name, cuisine, rating, etc.)
- Description field excluded from tool outputs

### 5. Restaurant Availability
- Closed restaurants (`is_open=false`) excluded from search
- Real-time open hours checking
- Orders rejected if restaurant closes between preview and place

## Order Status Simulator

The simulator advances order status automatically:

```
PLACED (0-2 min) → ACCEPTED (2-5 min) → PREPARING (5-15 min) 
    → OUT_FOR_DELIVERY (15-30 min) → DELIVERED
```

Implementation: Background task or cron job that calls `order.advance_status()` periodically.

## ETA Calculation

```
Delivery ETA = dish.prep_minutes + travel_time

travel_time = haversine_distance(restaurant, user) / 20 km/h * 60
```

- Haversine formula for distance calculation
- Assumes 20 km/h average city delivery speed
- Returns ETA in minutes

## Security

### Authentication
- JWT tokens (access + refresh) for Commerce API
- Bearer tokens for MCP Server
- Token mapped to user session in database
- Tokens have configurable expiry

### Data Isolation
- All queries scoped to authenticated user
- Cart, orders, profile tied to user
- No cross-user data access

### Input Validation
- Pydantic models for all MCP tool inputs
- DRF serializers for all API inputs
- SQL injection prevention via ORM

## Deployment

### Docker Compose (Development)
```bash
docker-compose up --build
```

Services:
- `postgres:5432` - PostgreSQL database
- `commerce-api:8000` - Django API
- `mcp-server:8001` - MCP Server
- `frontend:3000` - Next.js frontend

### Environment Variables

**Commerce API**:
- `DJANGO_SECRET_KEY` - Django secret key
- `POSTGRES_HOST/DB/USER/PASSWORD` - Database connection
- `ALLOWED_HOSTS` - Comma-separated allowed hosts
- `CORS_ALLOWED_ORIGINS` - Comma-separated CORS origins
- `DEBUG` - Debug mode

**MCP Server**:
- `COMMERCE_API_URL` - Commerce API base URL
- `JWT_SECRET` - JWT signing key
- `MCP_SERVER_HOST/PORT` - Server bind address

**Frontend**:
- `NEXT_PUBLIC_COMMERCE_API_URL` - Commerce API URL
- `NEXT_PUBLIC_MCP_SERVER_URL` - MCP Server URL

## Evaluation

Run evaluation script:
```bash
cd eval
python run_eval.py --commerce-api http://localhost:8000 --mcp http://localhost:8001 --intents 25
```

Metrics reported:
- Task success rate
- Constraint violations
- Average tool calls per intent
- Average latency
- Estimated cost

## Extensibility

### Adding New MCP Tools
1. Add tool function in `mcp_server/main.py` with `@mcp.tool()` decorator
2. Define Pydantic input/output models
3. Implement Commerce API endpoint if needed
4. Add to tool list in system prompt

### Adding New Diet Types
1. Update `User.DIET_CHOICES` and `Dish.VEG_TYPE_CHOICES`
2. Update `User.can_eat_dish()` logic
3. Run migrations

### Adding New Cities
1. Update `settings.CITIES`
2. Update model choices
3. Add restaurants/dishes for new city

## Monitoring & Observability

- Structured logging in all services
- Order status logs for tracking
- API request/response logging
- Error tracking via exception handlers
- Health check endpoints (`/health`)

## Future Enhancements

1. **WebSocket/SSE** for real-time order tracking in chat
2. **Voice ordering** with speech-to-text/text-to-speech
3. **Hinglish support** for Indian language mixing
4. **Group orders** with shared cart links
5. **Time/weather-based suggestions**
6. **Preference learning** from order history
7. **Loyalty/rewards program**
8. **Restaurant admin dashboard**