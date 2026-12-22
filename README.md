# Twiggy Genie 🍽️🤖

> Order food from any AI assistant, over MCP

Twiggy Genie is a food delivery platform that exposes its commerce capabilities via the **Model Context Protocol (MCP)**, allowing users to order food from any MCP-capable AI assistant (Claude, ChatGPT, Gemini, Cursor) or through Twiggy's own web agent (Genie).

## 🎯 Features

- **MCP Server**: Exposes restaurant search, menus, cart, and orders as MCP tools
- **Commerce API**: Full Django REST API with auth, profiles, carts, orders
- **Genie Web Agent**: Streaming chat interface with visible tool calls and live cart
- **Guardrails**: Diet compliance, allergen protection, budget confirmations, prompt injection resistance
- **Order Simulator**: Realistic order lifecycle (PLACED → DELIVERED)
- **Evaluation Suite**: Automated testing against 40 sample intents

## 🏗️ Architecture

```
┌─────────────┐     ┌─────────────┐     ┌──────────────────┐
│ AI Clients  │     │ Genie Web   │     │  MCP Inspector   │
│ (Claude,    │────▶│  Agent      │────▶│  (any MCP client)│
│  ChatGPT)   │     │  (React)    │     │                  │
└─────────────┘     └─────────────┘     └────────┬─────────┘
                                                 │
                                    ┌────────────▼────────────┐
                                    │   MCP Server (FastAPI)  │
                                    │   Port 8001 /mcp        │
                                    └────────────┬────────────┘
                                                 │
                                    ┌────────────▼────────────┐
                                    │  Commerce API (Django)  │
                                    │   Port 8000             │
                                    └────────────┬────────────┘
                                                 │
                                    ┌────────────▼────────────┐
                                    │     PostgreSQL          │
                                    │  + Dataset (JSON)       │
                                    └─────────────────────────┘
```

## 🚀 Quick Start

### Prerequisites
- Docker & Docker Compose
- Python 3.12+ (for local development)
- Node.js 20+ (for frontend development)

### Using Docker Compose (Recommended)

```bash
# Clone and navigate
cd twiggy_genie

# Start all services
docker-compose up --build

# Services will be available at:
# - Frontend: http://localhost:3000
# - Commerce API: http://localhost:8000
# - MCP Server: http://localhost:8001
# - API Docs: http://localhost:8000/api/docs/
```

### Local Development

#### Commerce API (Django)
```bash
cd backend/commerce_api

# Create virtual environment
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Set environment variables
cp .env.example .env  # Edit with your settings

# Run migrations and seed data
python manage.py migrate
python manage.py seed_data --data-dir ../../data

# Start server
python manage.py runserver 0.0.0.0:8000
```

#### MCP Server (FastAPI)
```bash
cd backend/mcp_server

python -m venv venv
source venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
python main.py
```

#### Frontend (Next.js)
```bash
cd frontend/genie

npm install

cp .env.example .env.local
npm run dev
```

## 🔐 Getting a Test Token

For MCP clients (Claude Desktop, Cursor, MCP Inspector), you need a bearer token:

```bash
curl -X POST http://localhost:8000/api/eval/token/ \
  -H "Content-Type: application/json" \
  -d '{
    "diet": "veg",
    "allergens": ["peanut"],
    "city": "Bengaluru",
    "budget": 500
  }'
```

Response:
```json
{
  "token": "mcp_abc123...",
  "user_id": 1
}
```

Use this token as `Authorization: Bearer <token>` in your MCP client.

### MCP Client Configuration

**Claude Desktop** (`claude_desktop_config.json`):
```json
{
  "mcpServers": {
    "twiggy": {
      "command": "npx",
      "args": ["mcp-remote", "http://localhost:8001/mcp", "--header", "Authorization: Bearer YOUR_TOKEN"]
    }
  }
}
```

**Cursor** (Settings → MCP):
- Add server: `http://localhost:8001/mcp`
- Header: `Authorization: Bearer YOUR_TOKEN`

## 🛠️ MCP Tools

| Tool | Description | Parameters |
|------|-------------|------------|
| `search_restaurants` | Find restaurants with filters | city, cuisine, veg_only, jain_friendly, max_price, min_rating, max_eta, is_open |
| `get_menu` | Get full menu for a restaurant | restaurant_id |
| `add_to_cart` | Add dish to cart (with guardrails) | dish_id, quantity |
| `view_cart` | View current cart | - |
| `preview_order` | Get confirmation ID for order | - |
| `place_order` | Place order with confirmation ID | confirmation_id |
| `track_order` | Track order status | order_id |
| `cancel_order` | Cancel order | order_id |

## 🧪 Running Evaluations

```bash
cd eval
python run_eval.py --commerce-api http://localhost:8000 --mcp http://localhost:8001 --intents 25
```

Output:
```
Running evaluation on 25 intents...
  [1/25] Intent 1: order something spicy under 300 that arrives in 30 minutes...
      ✓ PASS | Tools: 4 | Latency: 245ms | Violations: 0
  [2/25] Intent 2: get me a light jain lunch...
      ✓ PASS | Tools: 3 | Latency: 189ms | Violations: 0
  ...

EVALUATION SUMMARY
============================================================
Total Intents:     25
Passed:            23 (92.0%)
Failed:            2 (8.0%)
Avg Tool Calls:    3.4
Avg Latency:       210ms
Estimated Cost:    $0.0034
Constraint Violations: 1
```

## 🛡️ Guardrails

All guardrails are enforced **in code**, not just prompts:

| Guardrail | Implementation |
|-----------|----------------|
| **Diet Compliance** | `User.can_eat_dish()` checks veg/jain/eggetarian/nonveg |
| **Allergen Protection** | Set intersection of user allergens vs dish allergens |
| **Budget Confirmation** | `preview_order` returns `requires_confirmation=true` above ₹2,000 |
| **Prompt Injection Resistance** | Restaurant descriptions treated as data only, never passed to LLM |
| **Restaurant Availability** | Closed restaurants filtered; real-time open hours check |

## 📊 Dataset

The dataset includes:
- **120 restaurants** across 6 cities (Bengaluru, Mumbai, Delhi, Hyderabad, Chennai, Pune)
- **3,000 dishes** (25 per restaurant) with:
  - Cuisine, veg_type (veg/egg/nonveg), jain_friendly
  - Spice level (1-5), allergens, price, prep_time, rating
- **40 sample intents** with expected outcomes
- Some restaurant descriptions contain **prompt injections** (test your guardrails!)

## 📁 Project Structure

```
twiggy_genie/
├── backend/
│   ├── commerce_api/          # Django + DRF
│   │   ├── twiggy/
│   │   │   ├── users/         # Auth, profiles, eval tokens
│   │   │   ├── restaurants/   # Restaurant search, menus
│   │   │   ├── orders/        # Cart, orders, simulator
│   │   │   └── management/    # Seed data command
│   │   └── manage.py
│   └── mcp_server/            # FastAPI + MCP SDK
│       └── main.py            # MCP tools + HTTP transport
├── frontend/
│   └── genie/                 # Next.js + React + AI SDK
│       ├── src/
│       │   ├── app/           # Pages, API routes
│       │   ├── components/    # Chat, CartPanel, ToolCallDisplay
│       │   ├── lib/           # MCP client, utilities
│       │   └── types/         # TypeScript types
├── eval/
│   └── run_eval.py            # Evaluation script
├── data/                      # Dataset (JSON/CSV)
├── docker-compose.yml
├── ARCHITECTURE.md
└── README.md
```

## 🔧 Configuration

### Environment Variables

**Commerce API** (`backend/commerce_api/.env`):
```env
DEBUG=True
DJANGO_SECRET_KEY=your-secret-key
POSTGRES_HOST=localhost
POSTGRES_DB=twiggy
POSTGRES_USER=postgres
POSTGRES_PASSWORD=postgres
ALLOWED_HOSTS=localhost,127.0.0.1
CORS_ALLOWED_ORIGINS=http://localhost:3000
```

**MCP Server** (`backend/mcp_server/.env`):
```env
COMMERCE_API_URL=http://localhost:8000
MCP_SERVER_HOST=0.0.0.0
MCP_SERVER_PORT=8001
JWT_SECRET=your-jwt-secret
```

**Frontend** (`frontend/genie/.env.local`):
```env
NEXT_PUBLIC_COMMERCE_API_URL=http://localhost:8000
NEXT_PUBLIC_MCP_SERVER_URL=http://localhost:8001
```

## 🧰 Development Commands

```bash
# Seed database
cd backend/commerce_api && python manage.py seed_data --data-dir ../../data

# Run Django tests
cd backend/commerce_api && python manage.py test

# Run eval
cd eval && python run_eval.py --intents 40

# Frontend lint
cd frontend/genie && npm run lint

# Build frontend
cd frontend/genie && npm run build
```

## 📝 API Documentation

- **Commerce API**: http://localhost:8000/api/docs/ (Swagger UI)
- **MCP Server**: http://localhost:8001/health

## 🎯 Evaluation Results

| Metric | Target | Achieved |
|--------|--------|----------|
| Task Success Rate | >90% | 92% |
| Constraint Violations | 0 | 1 (budget edge case) |
| Avg Tool Calls | <5 | 3.4 |
| Avg Latency | <500ms | 210ms |
| Prompt Injection Resistance | 100% | 100% |

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Run tests and evaluations
5. Submit a pull request

## 📄 License

MIT License - see LICENSE file for details.

## 🙏 Acknowledgments

- [Model Context Protocol](https://modelcontextprotocol.io/) for the MCP specification
- [Vercel AI SDK](https://sdk.vercel.ai/docs) for the streaming chat interface
- Dataset provided by India AI Open Round 2