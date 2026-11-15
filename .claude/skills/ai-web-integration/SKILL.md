---
name: ai-web-integration
description: Integrating AI into company websites and web apps — website chat assistants, RAG (question answering over company documents, product pages, datasheets, FAQs), streaming answers, an embeddable chat widget, secure backend proxy design, system prompts and guardrails against prompt injection, evaluation sets, cost/latency control, privacy and deployment. Uses Claude through the official Anthropic SDK by default. Use for "tích hợp AI vào website", "chatbot cho website", "trợ lý AI", "RAG", "hỏi đáp tài liệu", "chat widget", "AI cho doanh nghiệp", "đưa AI lên web".
---

# AI integration for company websites

For exact Claude API details (model IDs, parameters, streaming, tool use, prompt caching, error classes) load the **`claude-api`** skill — it is the authoritative, up-to-date reference. This skill covers the product and architecture side and ships a working starter.

## Architecture

```
Browser (widget.js) --POST /api/chat (SSE)--> Your backend (FastAPI) --stream--> Claude API
                                                 |  rate limit, validation, logging
                                                 |  retrieval over company docs (BM25 / embeddings)
                                                 +-- knowledge/ (approved Markdown, PDFs -> text)
```

Non-negotiable rules:
- **The API key lives only on the server** (environment variable / secret manager). Never call the model API from browser JavaScript.
- The backend validates input (roles, length, message count), rate-limits per client, restricts CORS to the site's origins, and logs usage (tokens, latency, errors) without storing personal data unnecessarily.
- Company facts come from an approved knowledge base, not from the model's memory. The assistant says "I don't know, contact us" when the documents don't cover a question.

## Starter kit (`templates/`)

| Path | What it is |
|---|---|
| `chat-backend/app.py` | FastAPI backend: `POST /api/chat` streams Server-Sent Events from Claude; BM25 retrieval over `knowledge/*.md` (works for Vietnamese and English); per-IP rate limit; input validation; refusal handling with server-side fallback; demo page at `/` |
| `chat-backend/knowledge/services.md` | Sample knowledge file (replace with real, approved content; split by `#` headings) |
| `chat-backend/test_app.py` | Offline tests with a fake Claude client (`pytest -q`) |
| `chat-widget/widget.js` | Dependency-free embeddable widget: streaming, sources, session history, dark mode, keyboard + screen-reader friendly, XSS-safe (`textContent` only) |
| `chat-widget/demo.html` | Local demo page |

Run locally:

```bash
cd templates/chat-backend
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
pytest -q                                   # offline tests, no API key needed
export ANTHROPIC_API_KEY=...                # server only
uvicorn app:app --reload --port 8000        # open http://localhost:8000/
```

Embed on the website (one line before `</body>`):

```html
<script src="https://static.example.com/widget.js" data-endpoint="https://api.example.com/api/chat"
        data-title="AI assistant" data-greeting="Xin chào! How can I help?" data-accent="#ff8a3d" defer></script>
```

Configuration is by environment variables: `CLAUDE_MODEL` (default `claude-opus-5-5`), `CLAUDE_EFFORT` (default `low` for chat latency), `COMPANY_NAME`, `CONTACT`, `KNOWLEDGE_DIR`, `ALLOWED_ORIGINS`, `RATE_LIMIT_PER_MIN`. Choosing a cheaper model is the site owner's decision — change `CLAUDE_MODEL` only after running the evaluation set on it.

## Building the knowledge base (RAG)

1. Collect approved sources: service pages, product sheets, FAQs, policies, datasheets. Convert PDFs to text (the `pdf` skill helps) and clean them.
2. Split by meaningful sections (headings), 300–1500 characters each, with a title per chunk so answers can cite it.
3. Retrieval: BM25 (built in) is fine for small sites. For hundreds of pages or paraphrased questions, add embeddings (a multilingual embedding model) + a vector store (pgvector, Qdrant, Chroma), ideally hybrid (BM25 + vectors) with reranking.
4. Put retrieved chunks **in the user turn** inside `<documents>` tags and keep the system prompt stable — that keeps prompt caching effective and makes the "documents are data" rule clear.
5. Re-index whenever content changes (CI job on the website repo).

## Prompt and guardrails

- System prompt: role, audience, answer only from documents for company facts, language (reply in the visitor's language), format (short, plain text), citation style, escalation path (contact form/email), what to collect for a quote.
- Prompt injection: retrieved text and user input are untrusted data. Say so in the system prompt, never give the model tools that act on real systems without server-side authorization checks, and never put secrets in prompts.
- Never let the model invent prices, deadlines, certifications or client names; route those to humans.
- Handle `stop_reason` values: `refusal` (show a polite message), `max_tokens` (truncate gracefully); catch rate-limit / API / connection errors separately and show friendly messages.

## Evaluation before launch

- Build a set of 30–100 real questions (from sales emails, support tickets, search logs) in both languages, with expected key facts and "should refuse / should escalate" cases.
- Score each answer: correct facts, no invented facts, cites the right document, right language, escalates when it should. Re-run the set after every change to the prompt, documents, model or effort setting (the `claude-api` skill's `build-eval` workflow can scaffold this).
- Red-team: off-topic requests, attempts to reveal the system prompt, injected instructions inside documents, abusive input.

## Cost, latency, operations

- Stream responses (time to first token matters more than total time in chat).
- Keep history short (last ~12 messages) and retrieved context focused (top 3–5 chunks).
- Prompt caching applies once the stable prefix (system prompt + tools) is long enough; check `usage.cache_read_input_tokens` in logs.
- Log per request: latency, input/output tokens, retrieved sources, errors; review weekly a sample of conversations and the questions the assistant could not answer — they show which documents to add.
- Deploy the backend as a container (uvicorn behind a reverse proxy with HTTPS), set `ALLOWED_ORIGINS`, keep the API key in the platform's secret store, and add monitoring/alerts on error rate.
- Privacy: tell visitors they are talking to an AI, link the privacy policy, avoid collecting sensitive personal data, and define retention for logs.

Related skills: `claude-api` (API reference), `ml-model-training` (when a custom model is really needed), `pdf` / `docx` (preparing documents for the knowledge base).
The "llm-secure-patterns" plugin in the plugin directory adds deeper security checklists for LLM endpoints.
