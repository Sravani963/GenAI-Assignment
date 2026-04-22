# VoltEdge Warranty & Claims Agent

An **autonomous multimodal agent** that handles customer warranty claims through
conversational AI, policy retrieval (RAG), and visual damage verification.

Built with **FastAPI + GPT-4o + ChromaDB**.

---

## Features

- **Conversational Agent** — State-driven LLM that guides customers through the
  warranty claim process step by step.
- **RAG-Powered Policy Reasoning** — Retrieves and cites specific VoltEdge
  warranty clauses to justify every decision.
- **Visual Damage Verification** — Analyses uploaded photos of damaged devices,
  receipts, and serial numbers using GPT-4o vision.
- **Structured Outputs** — All vision and decision results are typed JSON
  (Pydantic models), enabling programmatic downstream workflows.

---

## Quick Start

### Prerequisites

- Python 3.12+
- An OpenAI API key with GPT-4o access
- Docker & Docker Compose (for containerised setup)

### Option 1: Docker (Recommended)

```bash
# 1. Clone the repository
git clone https://github.com/your-username/voltedge-warranty-agent.git
cd voltedge-warranty-agent

# 2. Configure environment
cp .env.example .env
# Edit .env and add your OPENAI_API_KEY

# 3. Build and run
docker-compose up --build
```

The API will be available at `http://localhost:8000`.

### Option 2: Local Development

```bash
# 1. Create a virtual environment
python -m venv venv
source venv/bin/activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Configure environment
cp .env.example .env
# Edit .env and add your OPENAI_API_KEY

# 4. Run the server
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

---

## API Endpoints

| Endpoint                      | Method | Description                          |
| ----------------------------- | ------ | ------------------------------------ |
| `GET  /health`                | GET    | Health check                         |
| `POST /claims/chat`           | POST   | Send a message to the warranty agent |
| `POST /claims/upload-image`   | POST   | Upload damage/receipt/serial photo   |
| `GET  /claims/session/{id}`   | GET    | Get current session claim context    |

### Example: Start a Conversation

```bash
curl -X POST http://localhost:8000/claims/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "My device screen is cracked"}'
```

### Example: Upload a Damage Photo

```bash
curl -X POST http://localhost:8000/claims/upload-image \
  -F "session_id=YOUR_SESSION_ID" \
  -F "image_type=damage" \
  -F "file=@photo.jpg"
```

---

## Project Structure

```
├── main.py                  # FastAPI entry point (startup/shutdown events)
├── app/
│   ├── config.py            # Settings (env vars via pydantic-settings)
│   ├── enums.py             # Shared enums (ClaimStatus, DamageSeverity, …)
│   └── claims/              # Feature module
│       ├── api/
│       │   ├── claims_router.py   # HTTP layer — JSONResponse only
│       │   ├── claims_service.py  # Business logic — returns dicts
│       │   ├── claims_models.py   # Pydantic data models
│       │   └── claims_requests.py # Request / response schemas
│       └── modules/
│           ├── agent_llm.py       # LLM reasoning engine
│           ├── vision_llm.py      # Image analysis (damage/receipt/serial)
│           ├── rag_indexer.py     # Policy document chunking & indexing
│           ├── rag_retriever.py   # Vector similarity search
│           ├── session_store.py   # In-memory conversation session store
│           └── prompts/
│               ├── agent_prompts.py  # Agent system prompt
│               └── vision_prompts.py # Vision analysis prompts
├── test_images/             # Sample images for testing
├── sample-policy.md         # VoltEdge warranty policy (RAG source)
├── ARCHITECTURE.md          # Production system design document
├── EVALS.md                 # Evaluation & observability framework
├── AI_USAGE.md              # AI tool usage documentation
├── Dockerfile               # Container image definition
├── docker-compose.yml       # One-command deployment
├── requirements.txt         # Python dependencies
├── .env.example             # Environment variable template
└── .gitignore
```

---

---

## Documentation

- [ARCHITECTURE.md](ARCHITECTURE.md) — Production design, model selection,
  scaling strategy, and guardrails.
- [EVALS.md](EVALS.md) — Metrics, LLM-as-a-Judge pipeline, and vision
  drift monitoring.
- [AI_USAGE.md](AI_USAGE.md) — How AI tools were used and where engineering
  judgment overrode AI suggestions.

---

## Environment Variables

| Variable                | Default                 | Description                    |
| ----------------------- | ----------------------- | ------------------------------ |
| `OPENAI_API_KEY`        | —                       | OpenAI API key (required)      |
| `OPENAI_MODEL`          | `gpt-4o`                | LLM model for reasoning/vision |
| `OPENAI_EMBEDDING_MODEL`| `text-embedding-3-small`| Embedding model for RAG        |
| `CHROMA_PERSIST_DIR`    | `./data/chroma`         | ChromaDB storage directory     |
| `POLICY_DOCUMENT_PATH`  | `./sample-policy.md`    | Path to the policy document    |
| `APP_PORT`              | `8000`                  | Server port                    |
| `LOG_LEVEL`             | `INFO`                  | Logging level                  |

---

## License

This project is submitted as a technical assessment for evaluation purposes.
