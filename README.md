# HotelPulse 🏨📈

**Predict the Surge. Prepare Before It Peaks.**

HotelPulse is a smart predictive intelligence platform built for hotel management teams. It forecasts booking demand surges before they happen — telling hotel managers **why** demand is rising, **when** it will peak, **where** it will hit hardest, and **what operational actions** to take right now.

## Architecture

```
hotel_pulse/
├── backend/                # FastAPI Python backend
│   ├── app/
│   │   ├── api/           # REST API endpoints
│   │   ├── models/        # SQLAlchemy ORM models
│   │   ├── schemas/       # Pydantic request/response schemas
│   │   ├── services/      # Business logic layer
│   │   ├── ml/            # ML pipeline (forecaster, surge detector, explainer)
│   │   └── ingestion/     # Signal ingestion modules
│   ├── alembic/           # Database migrations
│   └── requirements.txt
├── frontend/               # Next.js 15 dashboard
│   └── src/
│       ├── app/           # Pages & routing
│       ├── components/    # React components
│       ├── lib/           # API client & utilities
│       └── types/         # TypeScript definitions
├── docker-compose.yml     # Local dev environment
└── README.md
```

## Quick Start

### Prerequisites
- Python 3.13+
- Node.js 18+ (v24 recommended)
- PostgreSQL 16 (or use Docker)
- Redis 7 (for caching, optional for dev)

### 1. Backend Setup

```bash
cd backend
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp ../.env.example ../.env  # Edit with your config
uvicorn app.main:app --reload --port 8000
```

### 2. Frontend Setup

```bash
cd frontend
npm install
npm run dev
```

### 3. Docker (Alternative — everything in one command)

```bash
docker compose up -d
```

The frontend will be available at **http://localhost:3000** and the API at **http://localhost:8000**.

## Signal Sources

HotelPulse monitors **12 categories** of demand signals:

| Category | Sources |
|---|---|
| Sports | IPL, ISL, Pro Kabaddi, Cricket World Cups |
| Festivals | Diwali, Holi, Eid, Durga Puja, Navratri |
| Weddings | Nov-Feb wedding season, muhurat dates |
| Corporate | MICE events, IT corridor demand |
| Tourism | Hill stations, beaches, heritage circuits |
| Weather | Monsoon, summer/winter peaks |
| Social Media | Instagram trends, viral destinations |
| Infrastructure | New flight routes, airport expansions |
| Geopolitical | Summits, delegations, rerouting |
| Academic | School vacations, exam travel |
| Health | Medical tourism, health events |
| Business | Trade expos, industry summits |

## ML Pipeline

```
Signals → FeatureStore → DemandForecaster → SurgeDetector → ForecastExplainer (LLM)
                                    ↓                    ↓
                            Occupancy Forecasts   Actionable Alerts
```

- **FeatureStore**: Engineers features from bookings, signals, and calendar data
- **DemandForecaster**: XGBoost primary model with Prophet fallback
- **SurgeDetector**: Statistical + rule-based surge identification
- **ForecastExplainer**: LLM-powered (GPT-4o-mini) plain-English explanations

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/health` | Health check |
| GET/POST | `/api/v1/properties` | List/Create properties |
| GET | `/api/v1/properties/{id}/dashboard` | Property dashboard data |
| GET/POST | `/api/v1/forecasts` | List/Create forecasts |
| POST | `/api/v1/forecasts/{id}/generate` | Run ML pipeline |
| POST | `/api/v1/forecasts/{id}/acknowledge` | Acknowledge alert |
| GET/POST | `/api/v1/signals` | List/Ingest signals |
| POST | `/api/v1/signals/poll/{source}` | Poll signal source |
| GET | `/api/v1/analytics/*` | Analytics endpoints |

## Monitoring & Success Metrics

| Metric | Target |
|---|---|
| Forecast Accuracy (MAPE) | < 15% at 3-week horizon |
| Lead Time | 80%+ spikes predicted 14+ days ahead |
| Action Rate | 60%+ alerts acted upon |
| RevPAR Improvement | 10-20% |
| False Positive Rate | < 20% |

---

Built with ❤️ for hotel management teams across India.
