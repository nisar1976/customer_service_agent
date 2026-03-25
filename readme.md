# AI Customer Service Agent

AI-powered customer service chatbot for a sunglasses retail store.

---

## Overview

An AI customer service agent that lets customers browse inventory, make purchases, and process returns through natural language. It uses OpenAI GPT-4.1-mini to interpret requests, generates Python code that executes against a TinyDB database, and presents results through a real-time Gradio web interface with live inventory and transaction dashboards.

---

## Features

- Natural-language inventory browsing and search
- Purchase processing with automatic stock deduction and balance tracking
- Return handling with stock restoration and refund processing
- Real-time inventory dashboard and transaction log
- Live register balance display
- One-click store reset for daily operations
- Quick-action example prompts built into the UI

---

## Prerequisites

- Python 3.10+
- OpenAI API key with GPT-4.1-mini access

---

## Installation

```bash
# Clone or download the project
cd "customer service agent"

# Install dependencies
pip install gradio openai tinydb python-dotenv
```

Optional (used by `tools.py` and `inventory_utils.py`):
```bash
pip install pandas duckdb
```

---

## Configuration

Create a `.env` file in the project root:

```
OPENAI_API_KEY=your-api-key-here
```

> **Never commit your real API key to version control.** Add `.env` to your `.gitignore`.

---

## Running the Server

```bash
python app.py
```

The application starts at **http://localhost:7860** by default.

---

## Usage

The interface has two panels:

- **Left — Chat Panel:** Type natural-language requests. Example quick-action prompts are provided below the chat.
- **Right — Dashboard:** Live inventory table and transaction log that update after every action. The register balance is displayed below the chat panel.

### Example Interactions

| Customer Message | Agent Response |
|---|---|
| "Do you have round sunglasses under $100?" | Lists matching products (e.g., Classic at $60) |
| "Buy 2 Aviator sunglasses for Alice" | Confirms purchase, deducts stock, updates balance |
| "Return 1 pair of Sport sunglasses" | Confirms return, restores stock, processes refund |
| "What's the most expensive style you carry?" | Returns the Moon style at $120 |
| "I want 3 Classic and 1 Moon" | Processes each item separately, creates 2 transactions |

Click **"New Day (Reset Store)"** to reset inventory and transactions to their initial state.

---

## Project Structure

| File | Description |
|---|---|
| `app.py` | Main application — Gradio UI, LLM integration, code execution sandbox |
| `inv_utils.py` | TinyDB database layer — seeding, schema introspection, balance and ID helpers |
| `tools.py` | DuckDB/pandas tool registry — read, write, validation, and computation functions |
| `inventory_utils.py` | Pandas-based plan execution engine with LLM reflection support |
| `utils.py` | Jupyter notebook display utilities (HTML card rendering) |
| `store_db.json` | TinyDB JSON database file (auto-generated on first run) |
| `.env` | Environment variables (OpenAI API key) |
| `specification.md` | Technical specification |
| `skills.md` | Agent capabilities and skill reference |
| `project.md` | Project overview for stakeholders |

---

## Tech Stack

| Component | Technology |
|---|---|
| UI Framework | Gradio |
| AI Model | OpenAI GPT-4.1-mini |
| Database | TinyDB (JSON-backed) |
| Runtime | Python 3.10+ |
| Secondary | pandas, DuckDB (tool layer) |
