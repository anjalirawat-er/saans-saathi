# Saans Saathi (साँस साथी) 🌬️
### Urban Air Quality & Health Navigator

**Saans Saathi** is a full-stack urban air quality assistant web application designed to help city residents navigate toxic air pollution. It combines live hyper-local air quality measurements from the Open-Meteo API with personalized, AI-driven advisory plans powered by Google's Gemini Flash model, backed by an offline-ready, deterministic clinical rules engine that ensures zero downtime.

---

## Features

1. **User Profiling & Vulnerability Matching**:
   - Location input with live Open-Meteo geocoding search and GPS quick detection.
   - Household vulnerability tracking (children, elderly, asthma/heart conditions).
   - Commute mode selection (walking, cycling, two-wheeler, public transport, auto-rickshaw, car with AC, car non-AC).
   - Air purifier ownership status.
   - Real-time **Hindi/English (हिन्दी / English)** language toggle.

2. **Live AQI & 24-Hour Forecasting**:
   - Fetches live PM2.5, PM10, and US AQI from the free **Open-Meteo Air Quality API** (no API key required).
   - Categorizes AQI into standard health bands: *Good*, *Moderate*, *Unhealthy for Sensitive Groups*, *Unhealthy*, *Very Unhealthy*, and *Hazardous*.
   - Displays 24-hour hourly trend trajectory.
   - In-memory thread-safe **10-minute TTL caching** to optimize external API calls and response latency.

3. **Personalized Action Advisory**:
   - **(a) Personalised Low-Emission Daily Routine**: identifies optimal outdoor hours based on daytime atmospheric thermal inversion dispersion, with morning, afternoon, and evening guidance.
   - **(b) Indoor Air Quality Hacks**: tailored specifically to whether the home has an air purifier (e.g. HEPA CADR optimization, pre-filter washing vs. wet microfiber mopping, eliminating agarbatti/dhoop, DIY MERV-13 fan filters).
   - **(c) Sustainable Swaps**: practical urban shifts (e.g. switching from open two-wheeler to electric transit, N95/N99 mask filtration, car AC internal recirculation) accompanied by **quantified impact metrics** (e.g., 65–80% emission or exposure reduction) and clear scientific explanations.

4. **Zero-Breakage Fallback Architecture**:
   - If the Gemini API key is missing, network fails, or rate limits are reached, the application automatically falls back to a deterministic **Clinical Rules Engine** with full English and Hindi parity.

5. **Security & Accessibility (a11y)**:
   - Strict Pydantic input validation and coordinate bounds checking.
   - In-memory rate limiting on API endpoints to prevent abuse.
   - **Zero-XSS Safe DOM Rendering**: dynamic content is injected strictly via `textContent` and `createElement`.
   - Accessible semantic HTML5 (`<header>`, `<main>`, `<form>`, `<fieldset>`, `<legend>`, `<section>`, `<footer>`), ARIA live regions (`aria-live="polite"`), high-contrast palette (WCAG AA/AAA compliant), and visible `:focus-visible` keyboard focus indicators.
   - Lightweight: total source code size is **under 400 KB** (far below the 10 MB limit).

---

## Architecture Overview

```mermaid
flowchart TD
    subgraph Frontend["Frontend (Vanilla HTML5 / Modern CSS / ES6 JS)"]
        UI["Accessible Semantic UI (High Contrast, ARIA, Keyboard Nav)"]
        I18N["Bilingual Toggle (EN / HI)"]
        SafeDOM["Safe DOM Renderer (Zero XSS)"]
        UI --> SafeDOM
        I18N --> SafeDOM
    end

    subgraph Backend["FastAPI Backend"]
        Router["API Endpoints (/api/aqi, /api/advisory, /api/cities, /health)"]
        Limiter["Rate Limiter (SlowAPI)"]
        Validation["Pydantic Models (AdvisoryRequest, AQIReading)"]
        Cache["10-Min In-Memory TTL Cache"]
        AQIService["AQI Service (Open-Meteo Client)"]
        GeminiService["Gemini AI Service (Configurable Model)"]
        RuleEngine["Deterministic Rule Engine (Failover Engine)"]

        Router --> Limiter --> Validation
        Validation --> AQIService
        AQIService --> Cache
        Validation --> GeminiService
        GeminiService -.->|On Key Absent / Quota / Error| RuleEngine
    end

    subgraph External["External APIs"]
        OpenMeteo["Open-Meteo Air Quality & Geocoding API (Free)"]
        GeminiAPI["Google Gemini API (GEMINI_API_KEY)"]
    end

    SafeDOM <-->|REST JSON| Router
    AQIService <--> OpenMeteo
    GeminiService <--> GeminiAPI
```

---

## Prompt Engineering Strategy

The Gemini advisory generation uses a structured system and user prompt architecture:

1. **System Persona & Rules (`app/prompts/advisory_prompts.py`)**:
   - Establishes the agent as *Saans Saathi*, an urban air quality and public health expert.
   - Mandates strict JSON-only outputs matching the Pydantic schema structure (`DailyRoutinePlan`, `IndoorAirQualityHack`, `SustainableSwap`).
   - Requires quantified impact metrics and physiological explanations for all recommendations.
   - Enforces language fidelity: outputs fluent, natural Hindi when `language="hi"`, and English when `language="en"`.

2. **Dynamic Context Assembly**:
   - Injects real-time metrics: city name, current US AQI, current PM2.5 (µg/m³), AQI category, and a 24-hour diurnal trend summary.
   - Transmits user context: family vulnerability profile (children, elderly, asthma/heart condition), primary commute mode, and whether the home has an air purifier.

3. **Configurable Model**:
   - Model name is configurable via the `GEMINI_MODEL` environment variable (defaults to `gemini-2.5-flash`).

4. **Resilience & Safe Parsing**:
   - The response text is cleaned of code fences and validated against Pydantic models.
   - If any exception occurs during the API call or schema parsing, execution delegates immediately to `generate_rule_advisory(...)`.

---

## Project Structure

```
saans-saathi/
│
├── .env.example                  # Environment configuration template
├── .gitignore                    # Git exclusion rules
├── requirements.txt              # Pinned Python package dependencies
├── pytest.ini                    # Pytest configuration
├── README.md                     # Documentation and setup guide
│
├── app/
│   ├── __init__.py
│   ├── config.py                 # Pydantic BaseSettings & environment configuration
│   ├── main.py                   # FastAPI application factory, security middleware, static mounts
│   │
│   ├── models/
│   │   ├── __init__.py
│   │   └── schemas.py            # Pydantic schemas (AdvisoryRequest, AQIReading, enums)
│   │
│   ├── prompts/
│   │   ├── __init__.py
│   │   └── advisory_prompts.py   # System instructions & structured prompt builder
│   │
│   ├── routes/
│   │   ├── __init__.py
│   │   └── api.py                # REST endpoints (/health, /api/cities, /api/aqi, /api/advisory)
│   │
│   └── services/
│       ├── __init__.py
│       ├── aqi_service.py        # Open-Meteo client & AQI/PM2.5 category mapper
│       ├── cache_service.py      # Async thread-safe 10-minute TTL cache
│       ├── gemini_service.py     # Gemini client with fallback delegation
│       └── rule_engine.py        # Deterministic clinical rules fallback engine
│
├── static/
│   ├── index.html                # Semantic HTML5 single page app
│   ├── css/
│   │   └── styles.css            # Accessible, responsive, high-contrast stylesheet
│   └── js/
│       ├── translations.js       # Complete English & Hindi UI dictionaries
│       └── app.js                # Safe DOM rendering, autocomplete, form integration
│
└── tests/
    ├── __init__.py
    ├── conftest.py               # Shared pytest fixtures
    ├── test_api.py               # Integration tests for API endpoints & rate limits
    ├── test_aqi_service.py       # Unit tests for AQI categorization & Open-Meteo parsing
    ├── test_cache.py             # TTL cache unit tests
    ├── test_fallback.py          # Clinical rules engine tests across all AQI bands & languages
    └── test_validation.py        # Pydantic input validation tests
```

---

## Setup & Running Locally

### 1. Prerequisites
- Python 3.10+ (tested with Python 3.13)
- Windows PowerShell or Bash terminal

### 2. Activate Virtual Environment & Install Dependencies

If not already active, activate the existing virtual environment:

**On Windows (PowerShell):**
```powershell
.\venv\Scripts\Activate.ps1
```

**On Linux / macOS:**
```bash
source venv/bin/activate
```

Install requirements (pinned in `requirements.txt`):
```bash
pip install -r requirements.txt
```

### 3. Environment Configuration

Copy `.env.example` to `.env`:
```powershell
cp .env.example .env
```

Edit `.env` to configure your settings:
```env
# Optional: Provide your Gemini API key (from https://aistudio.google.com/)
# If left blank, Saans Saathi seamlessly uses the built-in Clinical Rules Engine.
GEMINI_API_KEY=your_gemini_api_key_here

# Configurable Gemini Model (defaults to gemini-2.5-flash)
GEMINI_MODEL=gemini-2.5-flash

# Cache TTL in seconds (10 minutes = 600s)
CACHE_TTL_SECONDS=600

# Rate Limits
RATE_LIMIT_ADVISORY=20/minute
RATE_LIMIT_AQI=30/minute
```

### 4. Run the Application

Start the FastAPI server with Uvicorn:
```powershell
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Open your browser at:
- **Web App**: [http://127.0.0.1:8000](http://127.0.0.1:8000)
- **Interactive API Documentation (Swagger)**: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
- **Health Check**: [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health)

---

## Running Tests

Run the full pytest suite:

```powershell
.\venv\Scripts\pytest -v
```

All 34 tests cover:
- **AQI Categorization**: boundary threshold tests for all 6 severity bands (Good to Hazardous).
- **Caching**: 10-minute TTL expiry, cache hits/misses, and coordinate clustering.
- **Input Validation**: Pydantic validation for coordinates, city strings, commute modes, and vulnerability profiles.
- **Fallback Rule Engine**: complete coverage across all AQI bands, air purifier configurations, commute modes, and English/Hindi parity.
- **REST Endpoints & Security**: health check, city search, AQI retrieval, Gemini fallback mocking, and deterministic rate limit enforcement.
