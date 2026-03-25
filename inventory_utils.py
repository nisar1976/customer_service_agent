"""
Inventory and transaction utilities using pandas DataFrames.
Provides CRUD operations, plan execution, and plan-with-reflection support.
"""

import copy
import json
import random
from datetime import datetime

import pandas as pd
from openai import OpenAI


# ── DataFrame creation ───────────────────────────────────
def create_inventory_dataframe():
    """Create the sunglasses inventory as a pandas DataFrame."""
    random.seed(42)
    data = {
        "name": ["Aviator", "Wayfarer", "Mystique", "Sport", "Round"],
        "item_id": ["SG001", "SG002", "SG003", "SG004", "SG005"],
        "description": [
            "Teardrop-shaped lenses with thin metal frames. Timeless pilot-inspired design.",
            "Thick angular acetate frames combining retro charm with modern edge.",
            "Upswept cat-eye frames with elegant feminine silhouette.",
            "Wraparound design with curved lens for maximum coverage.",
            "Circular lenses in minimalist frames for a versatile artistic look.",
        ],
        "quantity_in_stock": [random.randint(3, 25) for _ in range(5)],
        "price": [random.randint(75, 150) for _ in range(5)],
    }
    return pd.DataFrame(data)


def create_transaction_dataframe(opening_balance: float = 500.00):
    """Create the transaction log with an opening balance entry."""
    return pd.DataFrame(
        {
            "transaction_id": ["TXN001"],
            "customer_name": ["OPENING_BALANCE"],
            "transaction_summary": ["Daily opening register balance"],
            "transaction_amount": [opening_balance],
            "balance_after_transaction": [opening_balance],
        }
    )


def create_ledger_dataframe():
    """Create an empty sales ledger DataFrame."""
    return pd.DataFrame(columns=["transaction_date", "item_id", "quantity", "transaction_type"])


# ── Inventory query helpers ──────────────────────────────
def get_formatted_item_names(df):
    """Return all item names in the inventory."""
    return df["name"].tolist()


def check_inventory_by_name(df, item_name):
    """Check stock for an item by name (case-insensitive). Returns -1 if not found."""
    matches = df[df["name"].str.lower() == item_name.lower()]
    if matches.empty:
        return -1
    return matches.iloc[0]["quantity_in_stock"]


def update_stock(df, item_name, transaction_type, quantity):
    """Update stock quantity for a sale or return. Returns True on success."""
    if quantity <= 0 or transaction_type.lower() not in ["sale", "return"]:
        return False
    mask = df["name"].str.lower() == item_name.lower()
    if not mask.any():
        return False
    if transaction_type.lower() == "sale":
        df.loc[mask, "quantity_in_stock"] -= quantity
    else:
        df.loc[mask, "quantity_in_stock"] += quantity
    df.loc[mask, "quantity_in_stock"] = df.loc[mask, "quantity_in_stock"].clip(lower=0)
    return True


# ── Plan execution ───────────────────────────────────────
def execute_step(step, inventory_df, available_functions):
    """Execute a single plan step."""
    task_name = step["task"]
    task_args = step["args"].copy()
    if "df" in task_args and task_args["df"] == "inventory_df":
        task_args["df"] = inventory_df
    return available_functions[task_name](**task_args)


def execute_plan(plan, inventory_df, available_functions):
    """Execute a plan by running each step sequentially."""
    results = []
    for step in plan:
        result = execute_step(step, inventory_df, available_functions)
        results.append(result)
    return results


# ── Plan execution with reflection ───────────────────────
def execute_plan_with_reflection(
    client,
    user_query,
    context,
    planning_instruction,
    initial_plan,
    available_functions,
    inventory_df,
    max_reflections_per_step=2,
):
    """
    Execute a plan with LLM reflection after each step.
    The agent can revise remaining steps based on execution results.
    """
    current_plan = copy.deepcopy(initial_plan)
    execution_history = []

    while current_plan:
        current_task = current_plan[0]
        remaining_plan = current_plan[1:]

        try:
            func = available_functions[current_task["task"]]
            args = copy.deepcopy(current_task["args"])
            if "df" in args and args["df"] == "inventory_df":
                args["df"] = inventory_df
            result = func(**args)
            status = "SUCCESS"
        except Exception as e:
            result = str(e)
            status = "FAILED"

        execution_history.append({"task": current_task, "result": result, "status": status})

        if remaining_plan:
            reflection_count = 0
            plan_updated = True
            while plan_updated and reflection_count < max_reflections_per_step:
                prompt = _build_reflection_prompt(user_query, execution_history, remaining_plan)
                response = _call_llm_for_reflection(client, context, planning_instruction, prompt)
                if "NO_CHANGES_NEEDED" in response:
                    plan_updated = False
                else:
                    new_plan = _extract_plan_from_response(response)
                    if new_plan and new_plan != remaining_plan:
                        remaining_plan = new_plan
                        reflection_count += 1
                        execution_history.append({
                            "task": "REFLECTION",
                            "result": f"Plan updated after step {len(execution_history)}",
                            "status": "PLAN_REVISION",
                        })
                    else:
                        plan_updated = False

        current_plan = remaining_plan

    return execution_history


def _build_reflection_prompt(user_query, execution_history, remaining_plan):
    history_text = _format_execution_history(execution_history)
    return f"""
ORIGINAL REQUEST: {user_query}

EXECUTION HISTORY:
{history_text}

CURRENT REMAINING PLAN:
{json.dumps(remaining_plan, indent=2)}

Based on the execution results above, do any of the remaining planned tasks need to be updated?

Consider:
- Did the last execution reveal information that affects upcoming tasks?
- Are there any parameter mismatches?
- Should any tasks be added, removed, or modified?

If changes are needed, provide a new plan for the remaining tasks.
If no changes needed, respond with "NO_CHANGES_NEEDED"

REASONING: [explain if and why changes are needed]
PLAN: [updated JSON array of remaining tasks, or "NO_CHANGES_NEEDED"]
"""


def _format_execution_history(history):
    formatted = ""
    for i, record in enumerate(history):
        if record.get("status") == "PLAN_REVISION":
            formatted += f"Step {i+1}: {record['task']} - {record['result']}\n"
        else:
            formatted += f"Step {i+1}: Called {record['task']['task']} with args {record['task']['args']}\n"
            formatted += f"         Result: {record['result']}\n"
            formatted += f"         Status: {record['status']}\n\n"
    return formatted


def _call_llm_for_reflection(client, context, planning_instruction, reflection_prompt):
    full_prompt = f"{context}\n{planning_instruction}\n\n{reflection_prompt}"
    try:
        response = client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {"role": "system", "content": "You are an assistant that reflects on task execution and updates plans when needed."},
                {"role": "user", "content": full_prompt},
            ],
            temperature=0.1,
            max_tokens=2000,
        )
        return response.choices[0].message.content.strip()
    except Exception:
        return "NO_CHANGES_NEEDED"


def _extract_plan_from_response(llm_response):
    try:
        if "PLAN:" in llm_response:
            plan_json = llm_response.split("PLAN:")[1].strip()
            if plan_json.startswith("```json"):
                plan_json = plan_json.strip("```json").strip("```").strip()
            return json.loads(plan_json)
        return None
    except json.JSONDecodeError:
        return None
