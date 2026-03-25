# AI Customer Service Agent — Project Overview

---

## What This Project Is

This is an AI-powered customer service agent for a sunglasses retail store. Customers interact through a chat interface to browse products, make purchases, and process returns — all in natural language. The system maintains a real-time inventory and financial ledger displayed alongside the conversation.

The agent uses a **planning-in-code** approach: rather than routing requests through a fixed set of API endpoints, it generates Python code on the fly to fulfill each request. This makes the system flexible enough to handle a wide range of customer queries without requiring a new tool for each one.

---

## Technology Stack

| Layer | Technology | Role |
|---|---|---|
| **Frontend** | [Gradio](https://www.gradio.app/) | Chat interface, inventory dashboard, transaction log, register balance display |
| **AI Model** | [OpenAI GPT-4.1-mini](https://platform.openai.com/) | Interprets customer intent and generates executable Python code |
| **Database** | [TinyDB](https://tinydb.readthedocs.io/) | Lightweight JSON-backed document store for inventory and transactions |
| **Runtime** | Python 3.10+ | Core language for the agent, sandbox execution, and all backend logic |
| **Environment** | [python-dotenv](https://pypi.org/project/python-dotenv/) | Secure API key management via `.env` file |
| **Query Engine** | [DuckDB](https://duckdb.org/) | SQL-based querying for the tools-only pipeline (alternative execution path) |
| **Data Processing** | [pandas](https://pandas.pydata.org/) | DataFrame operations for inventory and transaction manipulation |

### Why These Choices

- **Gradio** provides a production-ready chat UI with live-updating components out of the box — no frontend framework needed.
- **GPT-4.1-mini** balances capability and cost — strong enough to generate correct TinyDB code, fast enough for real-time chat.
- **TinyDB** requires zero setup (no database server) and stores everything in a single JSON file, making the project instantly portable.
- **DuckDB + pandas** power an alternative tools-only pipeline for structured, validated execution when stricter control is needed.

---

## Architecture

```
┌──────────────────────────────────────────────────────┐
│                   Gradio Web UI                       │
│                                                       │
│  ┌───────────┐  ┌──────────────┐  ┌───────────────┐  │
│  │  Chat      │  │  Inventory   │  │  Transaction  │  │
│  │  Panel     │  │  Dashboard   │  │  Log          │  │
│  └─────┬─────┘  └──────────────┘  └───────────────┘  │
│        │                                              │
└────────┼──────────────────────────────────────────────┘
         │  customer message
         v
┌────────────────────────┐     ┌──────────────────────┐
│  generate_llm_code()   │────>│  OpenAI GPT-4.1-mini │
│  (prompt + live schema)│<────│  (returns Python)    │
└────────┬───────────────┘     └──────────────────────┘
         │  extracted code
         v
┌────────────────────────┐
│  execute_generated_    │
│  code()                │
│  (sandboxed exec with  │
│   restricted globals)  │
└────────┬───────────────┘
         │  reads / writes
         v
┌────────────────────────┐
│  TinyDB                │
│  store_db.json         │
│  ├── inventory         │
│  └── transactions      │
└────────────────────────┘
```

**Data flow:** Customer message enters through Gradio. The system builds a prompt containing the current database schema and sends it to GPT-4.1-mini. The model returns Python code that queries or mutates the TinyDB tables. The code runs in a sandbox, and the resulting `answer_text` is displayed to the customer. Dashboard panels refresh automatically.

---

## Key Design Decisions

| Decision | Rationale | Trade-off |
|---|---|---|
| **Planning-in-code over function-calling** | The LLM generates executable Python instead of structured tool calls. Handles complex multi-step operations (filter + compute + update) without a growing tool registry. | Requires careful sandboxing; code quality depends on LLM capability. |
| **TinyDB over a relational database** | Zero-config, JSON-backed, pure Python. Ideal for single-user deployments and rapid prototyping. | Not thread-safe for concurrent writes. Not suitable for multi-user production without migration. |
| **Live schema introspection** | `build_schema_block()` reads actual table contents to generate the schema section of each prompt. The LLM always sees current data types, examples, and row counts. | Adds token overhead to every request. |
| **One transaction per item** | Multi-item purchases create separate transaction rows. Prevents aggregation errors and keeps the ledger auditable at the line-item level. | More rows in the transaction log for bulk orders. |
| **Restricted exec sandbox** | Only whitelisted modules and objects are available inside the execution environment. No filesystem, network, or system access. | Python `exec()` is not a true security boundary. Sufficient for controlled environments, not for untrusted users. |
| **Stateless conversations** | Each message is processed independently without memory of prior turns. | Simpler system design, but the agent cannot reference earlier parts of a conversation. |

---

## Current Status and Known Limitations

**Status:** Functional prototype, demo-ready.

| Area | Limitation |
|---|---|
| Conversation memory | None. Each request is independent. |
| Security | `exec()` is not a production-grade sandbox. |
| Concurrency | Single-user only. TinyDB does not support concurrent writes. |
| Authentication | No customer accounts or login. |
| Payments | Balance tracking only, no real payment processing. |
| Testing | No automated test suite in the repository. |
| Unused modules | `tools.py` and `inventory_utils.py` contain an alternative DuckDB/pandas execution path not wired into `app.py`. |

---

## Future Roadmap

| Priority | Initiative | Description |
|---|---|---|
| High | Multi-turn memory | Include recent message history in the prompt so the agent can reference prior turns. |
| High | Automated tests | Unit and integration tests for core functions, LLM output validation, and sandbox safety. |
| Medium | Containerized execution | Replace `exec()` with a Docker-based or subprocess-based sandbox for production safety. |
| Medium | Database migration | Move from TinyDB to SQLite or PostgreSQL for concurrent access and durability. |
| Medium | Customer authentication | Add user accounts with order history and personalized service. |
| Low | Admin dashboard | Separate interface for inventory management, reporting, and restock operations. |
| Low | Cloud deployment | Package for deployment on Hugging Face Spaces, Railway, or similar platforms. |
