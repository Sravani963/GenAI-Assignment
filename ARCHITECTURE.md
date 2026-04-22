# Architecture Document

## 1. System Overview

The VoltEdge Warranty & Claims Agent is a **multimodal autonomous agent** that
handles end-to-end warranty claim processing through conversational AI, policy
retrieval (RAG), and visual damage verification.

```
┌─────────────────────────────────────────────────────────────────────┐
│                        Client (Web / Mobile)                        │
└──────────────────────────────┬──────────────────────────────────────┘
                               │  HTTPS
                               ▼
┌─────────────────────────────────────────────────────────────────────┐
│                    API Gateway / Load Balancer                       │
│              (NGINX / AWS ALB — rate limiting, TLS)                  │
└──────────────────────────────┬──────────────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────────┐
│                     FastAPI Application Server                       │
│                                                                      │
│  ┌──────────────┐   ┌──────────────┐   ┌───────────────────────┐   │
│  │  Chat Router  │   │ Image Router │   │   Health / Metrics    │   │
│  └──────┬───────┘   └──────┬───────┘   └───────────────────────┘   │
│         │                  │                                        │
│         ▼                  ▼                                        │
│  ┌──────────────────────────────────────────┐                      │
│  │         Agent Reasoning Engine            │                      │
│  │   (Conversation state + LLM orchestration)│                      │
│  └──────┬──────────────────┬────────────────┘                      │
│         │                  │                                        │
│         ▼                  ▼                                        │
│  ┌──────────────┐   ┌──────────────┐                               │
│  │ RAG Retriever│   │   Vision     │                               │
│  │  (ChromaDB)  │   │  Validator   │                               │
│  └──────┬───────┘   └──────┬───────┘                               │
│         │                  │                                        │
└─────────┼──────────────────┼────────────────────────────────────────┘
          │                  │
          ▼                  ▼
   ┌─────────────┐    ┌──────────────┐
   │  ChromaDB   │    │  OpenAI API  │
   │  (Vectors)  │    │  (GPT-4o)    │
   └─────────────┘    └──────────────┘
```

## 2. Component Details

### 2.1 API Layer (FastAPI)

| Endpoint                | Method | Purpose                                    |
| ----------------------- | ------ | ------------------------------------------ |
| `/health`               | GET    | Liveness / readiness probe                 |
| `/claims/chat`          | POST   | Conversational warranty agent              |
| `/claims/upload-image`  | POST   | Multipart image upload (damage/receipt/SN) |
| `/claims/session/{id}`  | GET    | Retrieve current session claim context     |

- **Input validation** via Pydantic v2 schemas.
- **CORS middleware** for cross-origin browser clients.
- **Structured logging** (loguru) on every request for observability.

### 2.2 Reasoning Engine

The agent follows a **state-machine conversational flow**:

```
START ──► Greet ──► Gather Info ──► Request Evidence ──► Evaluate ──► Decision
              ▲                          │
              └──────── Loop ────────────┘
```

- Maintains per-session `ConversationState` with full message history and
  accumulated `ClaimContext`.
- On each turn, the engine:
  1. Appends the user message to history.
  2. Queries RAG for relevant policy sections.
  3. Injects any available damage report from the vision system.
  4. Calls GPT-4o with the full context.
  5. Parses structured decision blocks from the response.

### 2.3 RAG Pipeline

| Stage       | Tool                      | Details                                 |
| ----------- | ------------------------- | --------------------------------------- |
| Ingestion   | Custom Markdown splitter  | Splits by `## ` headings, then by size  |
| Embedding   | OpenAI `text-embedding-3-small` | 1536-dim vectors               |
| Storage     | ChromaDB (persistent)     | Local vector DB, zero infrastructure    |
| Retrieval   | Cosine similarity, top-4  | Returns ranked `PolicyChunk` objects     |

**Chunking strategy**: Section-aware splitting preserves semantic coherence of
policy clauses (e.g., the entire "Exclusions" section stays in one chunk).

### 2.4 Vision Validator

Three specialised analysis pipelines:

| Pipeline        | Input         | Output                | Model   |
| --------------- | ------------- | --------------------- | ------- |
| Damage analysis | Device photo  | `DamageReport` (JSON) | GPT-4o  |
| Receipt OCR     | Receipt photo | Extracted text + fields| GPT-4o  |
| Serial reader   | Barcode photo | Serial number string  | GPT-4o  |

Each pipeline:
- Validates the image (format, size, corruption).
- Encodes to base64 and sends to GPT-4o with a structured prompt.
- Parses the JSON response into typed Pydantic models.
- Uses `tenacity` retry with exponential backoff for resilience.

## 3. Production Design (Scaling to 1M+ Users)

### 3.1 Horizontal Scaling

```
                    ┌──────────────────┐
                    │   AWS ALB / NLB   │
                    └────────┬─────────┘
              ┌──────────────┼──────────────┐
              ▼              ▼              ▼
        ┌──────────┐  ┌──────────┐  ┌──────────┐
        │  Pod 1   │  │  Pod 2   │  │  Pod N   │
        │ (FastAPI)│  │ (FastAPI)│  │ (FastAPI)│
        └────┬─────┘  └────┬─────┘  └────┬─────┘
             │              │              │
             ▼              ▼              ▼
        ┌──────────────────────────────────────┐
        │          Redis (Session Store)         │
        └──────────────────────────────────────┘
        ┌──────────────────────────────────────┐
        │   Managed Qdrant / Pinecone (Vectors) │
        └──────────────────────────────────────┘
```

- **Stateless app servers** behind a load balancer (Kubernetes HPA).
- **Redis** replaces the in-memory session store for shared state.
- **Managed vector DB** (Pinecone / Qdrant Cloud) replaces local ChromaDB.
- **CDN** for static assets; **S3** for image storage.

### 3.2 Concurrency & Rate Limiting

| Layer           | Strategy                                               |
| --------------- | ------------------------------------------------------ |
| API Gateway     | Token-bucket rate limiting (60 req/min per user)       |
| LLM Calls       | Semaphore-limited concurrency pool (avoid API quota)   |
| Image Upload    | Max 10 MB per file; async processing via task queue    |
| Session TTL     | 30-minute inactivity timeout; Redis TTL auto-cleanup   |

### 3.3 Cost Optimisation

- **Caching**: Cache RAG results for identical queries (LRU with TTL).
- **Tiered models**: Use `gpt-4o-mini` for simple classification steps;
  reserve `gpt-4o` for complex reasoning and vision.
- **Batch embeddings**: Re-index policy documents only on content change
  (idempotent upsert with content-hash IDs).

## 4. Model Selection Rationale

| Model                  | Use Case          | Rationale                                                  |
| ---------------------- | ----------------- | ---------------------------------------------------------- |
| **GPT-4o**             | Reasoning + Vision| Best-in-class multimodal reasoning; native image input     |
| **text-embedding-3-small** | RAG embeddings | Cost-effective, high-quality embeddings (1536-dim)         |
| **Alternative: Llama 3 + LLaVA** | Self-hosted option | Lower cost at scale; requires GPU infrastructure; fine-tunable for domain-specific warranty language |

**Trade-off**: GPT-4o offers superior accuracy and zero infrastructure cost for
the prototype. At 1M+ scale, a fine-tuned open-source stack (Llama 3 for text,
LLaVA for vision) running on dedicated GPU nodes would reduce per-request cost
by ~80% while maintaining acceptable accuracy after domain fine-tuning.

## 5. Guardrails & Safety

### 5.1 Prompt Injection Prevention

- **System prompt isolation**: Policy context is injected as a separate system
  message, clearly delineated from user input.
- **Input sanitisation**: User messages are length-capped (5000 chars) and
  validated via Pydantic before reaching the LLM.
- **Output parsing**: Decision blocks are extracted via strict JSON parsing—
  malformed output is rejected, not executed.

### 5.2 Policy Hallucination Prevention

- **Grounded generation**: The system prompt explicitly instructs the agent to
  use ONLY the provided RAG context—never fabricate policy terms.
- **Source attribution**: Every claim decision must include `policy_references`
  linking back to specific retrieved chunks.
- **No-context fallback**: When RAG returns zero results, the agent escalates
  to a human reviewer instead of guessing.

### 5.3 Image Safety

- **Format & size validation** before any processing.
- **Content moderation**: GPT-4o's built-in content filters reject harmful images.
- **Confidence thresholds**: Low-confidence vision results trigger
  "needs_more_info" instead of auto-approving.
