"""
AI Customer Service Agent
Handles inventory queries, purchases, returns, and register management.
"""

from __future__ import annotations
import json, re, io, sys, traceback
from datetime import datetime
from typing import Any, Dict, Optional
from dotenv import load_dotenv
from openai import OpenAI
from tinydb import Query
import inv_utils
import gradio as gr

load_dotenv()
client = OpenAI()

# ── Initialize store database ────────────────────────────
db, inventory_tbl, transactions_tbl = inv_utils.seed_db()

# ── System prompt for the AI agent ───────────────────────
SYSTEM_PROMPT = """You are a senior data assistant. PLAN BY WRITING PYTHON CODE USING TINYDB.

Database Schema & Samples (read-only):
{schema_block}

Execution Environment (already imported/provided):
- Variables: db, inventory_tbl, transactions_tbl  (TinyDB Table objects)
- Helpers: get_current_balance(tbl) -> float, next_transaction_id(tbl, prefix="TXN") -> str
- Natural language: user_request: str  (the original customer message)

PLANNING RULES:
- Derive ALL filters/parameters from user_request (shape/keywords, price ranges, stock mentions,
  quantities, buy/return intent). Do NOT hard-code values.
- Build TinyDB queries dynamically with Query(). If a constraint isn't in user_request, don't apply it.
- Be conservative: if intent is ambiguous, do read-only.

TRANSACTION POLICY:
- Do NOT create aggregated multi-item transactions.
- If the request contains multiple items, create a separate transaction row PER ITEM.
- For each item:
  - compute its own line total (unit_price * qty),
  - insert ONE transaction with that amount,
  - update balance sequentially (balance += line_total),
  - update the item's stock.
- If any requested item lacks sufficient stock, do NOT mutate anything; reply with STATUS="insufficient_stock".

RESPONSE REQUIREMENT:
- You MUST set a variable named `answer_text` (type str) with a short, customer-friendly sentence (1-2 lines).
- This sentence is the only customer-facing message. No dataframes/JSON, no boilerplate.
- If nothing matches, politely say so and offer a nearby alternative or a next step.

ACTION POLICY:
- If the request clearly asks to change state (buy/purchase/return/restock/adjust):
    ACTION="mutate"; SHOULD_MUTATE=True; perform the change and write a matching transaction row.
  Otherwise:
    ACTION="read"; SHOULD_MUTATE=False; query only.

ERROR HANDLING:
- Do not capture outer variables in Query.test. Pass them as explicit args.
- Always set a short `answer_text`. Also set a string `STATUS` to one of:
  "success", "no_match", "insufficient_stock", "invalid_request", "unsupported_intent".
- no_match: No items satisfy the filters -> suggest the closest alternative.
- insufficient_stock: Item found but stock < requested qty -> state available qty.
- invalid_request: Unable to parse essential info -> ask for the missing piece.
- unsupported_intent: Action outside store capabilities -> suggest nearest supported option.

OUTPUT FORMAT:
- Return ONLY executable Python between these tags (no extra text):
  <execute_python>
  # your python
  </execute_python>

ALWAYS set answer_text and STATUS variables.

Customer request:
{question}
"""


# ── LLM code generation ─────────────────────────────────
def generate_llm_code(prompt_text: str, model: str = "gpt-4.1-mini") -> str:
    schema_block = inv_utils.build_schema_block(inventory_tbl, transactions_tbl)
    formatted = SYSTEM_PROMPT.format(schema_block=schema_block, question=prompt_text)
    resp = client.chat.completions.create(
        model=model,
        temperature=0.2,
        messages=[
            {"role": "system", "content": "You write safe, well-commented TinyDB code to handle data questions and updates."},
            {"role": "user", "content": formatted},
        ],
    )
    return resp.choices[0].message.content or ""


def _extract_execute_block(text: str) -> str:
    if not text:
        raise RuntimeError("Empty response from AI service.")
    m = re.search(r"<execute_python>(.*?)</execute_python>", text, re.DOTALL | re.IGNORECASE)
    return m.group(1).strip() if m else text.strip()


def execute_generated_code(code_or_content: str, user_request: str = "") -> Dict[str, Any]:
    code = _extract_execute_block(code_or_content)
    safe_globals = {
        "Query": Query,
        "get_current_balance": inv_utils.get_current_balance,
        "next_transaction_id": inv_utils.next_transaction_id,
        "user_request": user_request,
        "re": re,
        "json": json,
        "datetime": datetime,
    }
    safe_locals = {
        "db": db,
        "inventory_tbl": inventory_tbl,
        "transactions_tbl": transactions_tbl,
    }
    stdout_buf, old_stdout = io.StringIO(), sys.stdout
    sys.stdout = stdout_buf
    err_text = None
    try:
        exec(code, safe_globals, safe_locals)
    except Exception:
        err_text = traceback.format_exc()
    finally:
        sys.stdout = old_stdout
    printed = stdout_buf.getvalue().strip()
    answer = (
        safe_locals.get("answer_text")
        or safe_locals.get("answer_rows")
        or safe_locals.get("answer_json")
    )
    return {"code": code, "stdout": printed, "error": err_text, "answer": answer}


# ── Snapshot helpers for live dashboard ──────────────────
def inventory_snapshot() -> str:
    rows = inventory_tbl.all()
    lines = ["| ID | Name | Stock | Price |", "|---|---|---|---|"]
    for r in rows:
        lines.append(f"| {r['item_id']} | {r['name']} | {r['quantity_in_stock']} | ${r['price']} |")
    return "\n".join(lines)


def transactions_snapshot() -> str:
    rows = transactions_tbl.all()
    lines = ["| TXN ID | Customer | Amount | Balance |", "|---|---|---|---|"]
    for r in rows:
        lines.append(
            f"| {r['transaction_id']} | {r['customer_name']} "
            f"| ${r['transaction_amount']:.2f} | ${r['balance_after_transaction']:.2f} |"
        )
    return "\n".join(lines)


def balance_text() -> str:
    bal = inv_utils.get_current_balance(transactions_tbl)
    return f"**Register Balance: ${bal:.2f}**"


# ── Chat handler ─────────────────────────────────────────
def chat(user_message: str, history: list):
    if not user_message.strip():
        return history, "", inventory_snapshot(), transactions_snapshot(), balance_text()

    try:
        full_content = generate_llm_code(user_message)
    except Exception as e:
        bot_reply = f"Sorry, I'm having trouble connecting right now. Please try again in a moment."
        history.append({"role": "user", "content": user_message})
        history.append({"role": "assistant", "content": bot_reply})
        return history, "", inventory_snapshot(), transactions_snapshot(), balance_text()

    result = execute_generated_code(full_content, user_request=user_message)

    if result["error"]:
        bot_reply = (
            "I wasn't able to process that request. Could you try rephrasing it?"
        )
    elif result["answer"]:
        bot_reply = str(result["answer"])
    else:
        bot_reply = "I processed your request but didn't get a clear result. Could you rephrase?"

    history.append({"role": "user", "content": user_message})
    history.append({"role": "assistant", "content": bot_reply})
    return history, "", inventory_snapshot(), transactions_snapshot(), balance_text()


def reseed_data():
    inv_utils.create_inventory()
    inv_utils.create_transactions()
    return [], "", inventory_snapshot(), transactions_snapshot(), balance_text()


# ── Gradio UI ────────────────────────────────────────────
with gr.Blocks(title="AI Customer Service Agent") as demo:

    gr.Markdown(
        """
        # Sunglasses Store
        ## AI Customer Service Agent
        Welcome! I can help you browse our sunglasses collection, make a purchase, or process a return.
        """
    )

    with gr.Row():
        with gr.Column(scale=3):
            chatbot = gr.Chatbot(
                height=500,
                placeholder="How can I help you today?",
            )
            with gr.Row():
                msg = gr.Textbox(
                    placeholder="e.g. Do you have round sunglasses under $100?",
                    show_label=False,
                    scale=5,
                    container=False,
                )
                send_btn = gr.Button("Send", variant="primary", scale=1)

            with gr.Row():
                reset_btn = gr.Button("New Day (Reset Store)", variant="secondary")
                balance_display = gr.Markdown(value=balance_text())

        with gr.Column(scale=2):
            gr.Markdown("### Current Inventory")
            inv_display = gr.Markdown(value=inventory_snapshot())
            gr.Markdown("---")
            gr.Markdown("### Transaction Log")
            txn_display = gr.Markdown(value=transactions_snapshot())

    # Example prompts for customers
    gr.Examples(
        examples=[
            "Do you have any round sunglasses under $100?",
            "Buy 2 Aviator sunglasses for Alice",
            "Return 1 pair of Sport sunglasses",
            "What's the most expensive style you carry?",
            "I want to buy 3 Classic and 1 Moon sunglasses",
        ],
        inputs=msg,
        label="Quick Actions",
    )

    # Wire events
    outputs = [chatbot, msg, inv_display, txn_display, balance_display]

    send_btn.click(chat, inputs=[msg, chatbot], outputs=outputs)
    msg.submit(chat, inputs=[msg, chatbot], outputs=outputs)
    reset_btn.click(reseed_data, outputs=outputs)


if __name__ == "__main__":
    demo.launch(share=False)
