from strands import Agent, tool
from bedrock_agentcore.runtime import BedrockAgentCoreApp
from model.load import load_model
from memory.session import get_memory_session_manager
from datetime import datetime

app = BedrockAgentCoreApp()
log = app.logger

# --- Budget State ---
# Keyed by session_id so each student has their own weekly budget.
_budgets: dict[str, dict] = {}

WEEKLY_BUDGET_DEFAULT = 100.0  # USD

EXPENSE_CATEGORIES = [
    "food",
    "transport",
    "education",
    "entertainment",
    "health",
    "clothing",
    "other",
]


def _get_or_init_budget(session_id: str) -> dict:
    """Return the budget record for a session, creating one if it doesn't exist."""
    if session_id not in _budgets:
        week_start = datetime.now().strftime("%Y-%m-%d")
        _budgets[session_id] = {
            "weekly_limit": WEEKLY_BUDGET_DEFAULT,
            "week_start": week_start,
            "expenses": [],
        }
    return _budgets[session_id]


# --- Tools ---

# We use a module-level variable to pass the current session_id into tools,
# since @tool functions don't receive request context directly.
_current_session_id: str = "default"


@tool
def add_expense(amount: float, category: str, description: str) -> str:
    """Record a new expense for the current week.

    Args:
        amount: Amount spent in USD (must be greater than 0).
        category: Expense category. Valid values: food, transport, education,
                  entertainment, health, clothing, other.
        description: Short description of what the money was spent on.

    Returns:
        Confirmation message with the recorded expense and remaining budget.
    """
    if amount <= 0:
        return "Error: amount must be greater than 0."

    category_lower = category.lower()
    if category_lower not in EXPENSE_CATEGORIES:
        valid = ", ".join(EXPENSE_CATEGORIES)
        return f"Error: '{category}' is not a valid category. Valid categories are: {valid}."

    budget = _get_or_init_budget(_current_session_id)

    expense = {
        "amount": round(amount, 2),
        "category": category_lower,
        "description": description,
        "date": datetime.now().strftime("%Y-%m-%d %H:%M"),
    }
    budget["expenses"].append(expense)

    total_spent = sum(e["amount"] for e in budget["expenses"])
    remaining = round(budget["weekly_limit"] - total_spent, 2)

    alert = ""
    if remaining < 0:
        alert = f" You are ${abs(remaining):.2f} over your weekly budget!"
    elif remaining < budget["weekly_limit"] * 0.1:
        alert = f" Warning: only ${remaining:.2f} left for the week."

    return (
        f"Expense recorded: ${amount:.2f} on {category_lower} — \"{description}\".\n"
        f"Total spent this week: ${total_spent:.2f} / ${budget['weekly_limit']:.2f}. "
        f"Remaining: ${remaining:.2f}.{alert}"
    )


@tool
def budget_status() -> str:
    """Show the current weekly budget status, including total spent, remaining balance,
    and a breakdown of expenses by category.

    Returns:
        A formatted summary of the weekly budget with spending by category.
    """
    budget = _get_or_init_budget(_current_session_id)
    expenses = budget["expenses"]
    weekly_limit = budget["weekly_limit"]

    if not expenses:
        return (
            f"No expenses recorded yet this week (started {budget['week_start']}).\n"
            f"Your weekly budget is ${weekly_limit:.2f}."
        )

    total_spent = sum(e["amount"] for e in expenses)
    remaining = round(weekly_limit - total_spent, 2)

    # Spending per category
    by_category: dict[str, float] = {}
    for e in expenses:
        by_category[e["category"]] = round(by_category.get(e["category"], 0) + e["amount"], 2)

    category_lines = "\n".join(
        f"  • {cat.capitalize()}: ${amt:.2f}" for cat, amt in sorted(by_category.items())
    )

    pct_used = (total_spent / weekly_limit * 100) if weekly_limit else 0
    bar_filled = int(pct_used / 10)
    bar = "█" * bar_filled + "░" * (10 - bar_filled)

    status_icon = "🟢" if remaining >= weekly_limit * 0.3 else ("🟡" if remaining >= 0 else "🔴")

    return (
        f"📊 Weekly Budget Status — week of {budget['week_start']}\n"
        f"{status_icon} Progress: [{bar}] {pct_used:.1f}%\n"
        f"  Spent:     ${total_spent:.2f}\n"
        f"  Remaining: ${remaining:.2f}\n"
        f"  Limit:     ${weekly_limit:.2f}\n\n"
        f"Spending by category:\n{category_lines}\n\n"
        f"Total transactions: {len(expenses)}"
    )


tools = [add_expense, budget_status]

# --- Agent Setup ---

SYSTEM_PROMPT = """You are SmartMoney, a friendly and practical budget assistant for university students.
Your role is to:
- Help students track their weekly expenses using the tools available to you.
- Encourage healthy spending habits and flag when the budget is running low.
- Provide clear, non-judgmental advice when students overspend.
- Always confirm expense details before recording them if something seems unclear.
- After every action, offer to help further (e.g. check status, add another expense, give saving tips).

Weekly budget default is $100 USD. Categories available: food, transport, education, entertainment, health, clothing, other.

Always use your tools to record and retrieve budget data. Never invent numbers or assume an expense was recorded without calling add_expense first."""

_agents: dict[str, Agent] = {}


def get_or_create_agent(session_id: str, actor_id: str) -> Agent:
    if session_id not in _agents:
        memory_session_manager = get_memory_session_manager(session_id, actor_id)
        agent_kwargs = dict(
            model=load_model(),
            system_prompt=SYSTEM_PROMPT,
            tools=tools,
        )
        if memory_session_manager:
            agent_kwargs["session_manager"] = memory_session_manager
        _agents[session_id] = Agent(**agent_kwargs)
    return _agents[session_id]


@app.entrypoint
async def invoke(payload, context):
    global _current_session_id

    log.info("Invoking SmartMoney Agent...")

    session_id = context.session_id if context.session_id else "default"
    _current_session_id = session_id

    # actor_id viene del header personalizado; si no está presente usa el session_id.
    raw_user_id = (context.request_headers or {}).get(
        "x-amzn-bedrock-agentcore-runtime-custom-user-id", ""
    )
    actor_id = raw_user_id if raw_user_id else session_id

    agent = get_or_create_agent(session_id, actor_id)
    stream = agent.stream_async(payload.get("prompt"))
    response_parts = []
    async for event in stream:
        if "data" in event and isinstance(event["data"], str):
            response_parts.append(event["data"])
    yield "".join(response_parts)


if __name__ == "__main__":
    app.run()
