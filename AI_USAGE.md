# AI Tool Usage

## 1. Where AI Accelerated Development

### Boilerplate & Scaffolding
- AI assisted in generating the initial FastAPI project structure, Pydantic
  schema definitions, and Docker configuration. This saved significant time on
  repetitive boilerplate that follows well-established patterns.

### Prompt Engineering
- AI helped iterate on the system prompts for the reasoning engine and vision
  validator. Drafting structured-output prompts (especially the damage analysis
  JSON schema) was accelerated by AI suggestions for edge-case handling.

### Documentation Drafting
- The initial drafts of ARCHITECTURE.md and EVALS.md were accelerated with AI,
  particularly the ASCII diagrams and metric tables. The content was then
  refined to ensure technical accuracy and alignment with the actual
  implementation.

---

## 2. Where AI Suggestions Were Overridden

### Architectural Decisions
- AI initially suggested using LangChain for the agent orchestration. This was
  overridden in favour of a lightweight custom implementation because:
  - The warranty workflow is well-defined and doesn't need LangChain's
    abstraction overhead.
  - Direct OpenAI SDK calls give better control over prompts, retries, and
    structured output parsing.
  - Fewer dependencies reduce supply-chain risk and debugging complexity.

### Session State Design
- AI suggested using a database (SQLite/PostgreSQL) for session storage in the
  prototype. This was overridden with a simple in-memory `SessionStore` because:
  - The prototype doesn't need persistence across restarts.
  - The ARCHITECTURE.md clearly documents the production upgrade path to Redis.
  - Avoiding a DB dependency keeps the Docker setup minimal.

### Vision Pipeline
- AI suggested using a dedicated vision model (CLIP or a fine-tuned
  classifier) for damage detection. This was overridden in favour of GPT-4o's
  native vision capability because:
  - GPT-4o can reason about damage context (not just classify).
  - It produces structured JSON reports in a single call.
  - For the prototype scope, a separate model adds unnecessary complexity.

### Security Guardrails
- AI-generated prompts did not initially include explicit guardrails against
  prompt injection or policy hallucination. These were manually added:
  - The system prompt now contains explicit instructions to ONLY reference
    provided policy context.
  - Input length limits and Pydantic validation were manually enforced.
  - The no-context fallback (escalation instead of guessing) was a deliberate
    architectural choice.

### Error Handling Strategy
- AI suggested wrapping every function in broad try/except blocks. This was
  overridden with targeted error handling:
  - Retry with exponential backoff for transient LLM API failures (tenacity).
  - Explicit validation at system boundaries (image upload, user input).
  - Internal functions trust their contracts—no defensive over-engineering.

---

## 3. Summary

AI was used as a **productivity multiplier** for well-understood patterns
(scaffolding, boilerplate, documentation structure) while all **architectural
decisions, security measures, and system design** were driven by engineering
judgment. The key principle: AI accelerates execution, but the engineer owns
the architecture.
