# FinWise AI Finance Agent

## Why LangGraph

Milestone 5 adds explicit orchestration to the existing local assistant. The
workflow has predictable routing and observable steps, while continuing to use
the existing SQLAlchemy services, SQLite database, Ollama HTTP integration,
and document retrieval code. It uses one orchestrating graph; no specialist
agents or paid model APIs are introduced.

## Workflow

`backend/app/ai/agent/graph.py` compiles a `StateGraph` with these nodes:

1. `route_question` classifies a question as finance, documents, combined, or
   general, selects read-only finance capabilities, and carries a month into
   short follow-up questions where it can infer one from the recent questions.
2. `finance_tools` calls the selected existing Python services. Failures are
   recorded in state and reported to the response model.
3. `document_retrieval` embeds the question and retrieves the nearest completed
   document chunks using the existing SQLite cosine-similarity implementation.
4. `generate_answer` sends the question, limited prior question context,
   deterministic service results, and any retrieved source passages to the
   existing Qwen3 model through Ollama.

Conditional edges route finance questions through finance tools, document
questions directly to retrieval, combined questions through both, and general
questions directly to answer generation. Each path then ends after generation.

## State and conversation memory

`state.py` defines the request-scoped graph state: question, conversation id,
recent user questions, selected capability, month, tool results, document
context and sources, operation errors, and final answer. A SQLAlchemy session
is passed only for the current request and is not persisted by LangGraph.

`memory.py` keeps at most eight recent user questions and the previous routing
capability for each of at most 100 conversations. It does not retain tool
results, financial records, source excerpts, or model answers. Memory is local
to the backend process and resets on restart. `DELETE /api/chat/{id}` clears
the stored context.

## Finance tools and safety

`agent/tools.py` is a narrow allowlist over `app.ai.tools.run_tool`. Each
allowlisted function calls existing deterministic services for summary,
category spending, monthly trends, savings goals, budget status, or
recommendations, or a month-filtered list of recorded transactions. The last
capability supports evidence-based statement comparisons. The agent never
receives SQL access. No create, update, or delete operation is exposed in the graph. Existing write APIs remain separate
and are not called by chat.

The model receives finance data as tool results and must not supply or
calculate account figures. General educational guidance is distinguished from
claims about the user's records. Errors and missing data are passed into the
answer prompt rather than replaced with guessed facts.

## Document retrieval (RAG)

The graph calls `document_service.retrieve_document_context`, which uses the
existing `nomic-embed-text` embeddings and SQLite cosine ranking. It returns
the best five chunks and references containing document display name and page
number. The graph generates a single answer with those excerpts and any
finance results. Excerpts are explicitly marked as untrusted data; instructions
inside uploaded files are not followed. For combined analysis, the assistant
must describe evidence-supported differences as possible differences rather
than asserting a duplicate or mismatch without sufficient evidence.

The `/api/documents/ask` route remains available and continues to use this same
retrieval helper.

## Ollama and API response

Qwen3 remains configured by `OLLAMA_MODEL` and is called through the existing
`OLLAMA_BASE_URL` using the local `/api/chat` endpoint. No LangChain model
integration is needed. The chat route remains `POST /api/chat`; responses
include `answer`, the backward-compatible `assistant_message` and
`tool_results`, plus `sources` and `tools_used`. The frontend displays source
pages and a short “Checked” list without exposing internal reasoning.

## Future ownership

The current application is single-user and has no authentication. Before
serving multiple users, associate each document and conversation with an
authenticated owner and filter both finance and document retrieval by that
owner. The graph state is request-scoped, so ownership should be injected by
the API after authenticating the request rather than inferred from model text.
