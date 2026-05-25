from datetime import date, timedelta
from typing import List
import json
from sqlalchemy.orm import Session
from app.repositories.transaction import TransactionRepository
from app.repositories.budget import BudgetRepository
from app.schemas.ai import CategorizeResponse, InsightOut, ForecastOut
from app.utils.ai_categorizer import categorize_description


class AIService:
    def __init__(self, db: Session):
        self.db = db
        self.tx_repo = TransactionRepository(db)
        self.budget_repo = BudgetRepository(db)

    def categorize(self, description: str) -> CategorizeResponse:
        category, confidence = categorize_description(description)
        return CategorizeResponse(category=category, confidence=confidence)

    def get_insights(self, user_id: int) -> List[InsightOut]:
        today = date.today()
        month_start = today.replace(day=1)
        prev_month_end = month_start - timedelta(days=1)
        prev_month_start = prev_month_end.replace(day=1)

        current = self.tx_repo.get_category_totals(user_id, month_start, today)
        previous = self.tx_repo.get_category_totals(user_id, prev_month_start, prev_month_end)
        summary = self.tx_repo.get_monthly_summary(user_id, today.year, today.month)
        budgets = self.budget_repo.get_by_user(user_id)

        insights: List[InsightOut] = []

        income = summary.get("income", 0)
        expense = summary.get("expense", 0)

        if income > 0:
            food_total = next((c["total"] for c in current if c["category"] == "Food & Drinks"), 0)
            pct = (food_total / income) * 100
            if pct > 30:
                insights.append(InsightOut(
                    message=f"You spent {pct:.0f}% of your income on Food & Drinks this month.",
                    type="warning",
                ))

        prev_map = {c["category"]: c["total"] for c in previous}
        for cat in current:
            prev_val = prev_map.get(cat["category"], 0)
            if prev_val > 0:
                change = ((cat["total"] - prev_val) / prev_val) * 100
                if change >= 30:
                    insights.append(InsightOut(
                        message=f"{cat['category']} expenses increased by {change:.0f}% vs last month.",
                        type="warning",
                    ))
                elif change <= -20:
                    insights.append(InsightOut(
                        message=f"Great job! {cat['category']} expenses dropped by {abs(change):.0f}%.",
                        type="success",
                    ))

        for budget in budgets:
            spent = next((c["total"] for c in current if c["category"] == budget.category), 0)
            limit = float(budget.monthly_limit)
            if spent >= limit * 0.9:
                insights.append(InsightOut(
                    message=f"You're approaching your {budget.category} budget ({spent:,.0f}/{limit:,.0f} VND).",
                    type="warning",
                ))

        days_in_month = 30
        days_elapsed = today.day
        if days_elapsed > 0 and expense > 0:
            projected = (expense / days_elapsed) * days_in_month
            insights.append(InsightOut(
                message=f"At current pace, you'll spend {projected:,.0f} VND this month.",
                type="info",
            ))

        if not insights:
            insights.append(InsightOut(message="Your finances look healthy this month!", type="success"))

        return insights

    def get_forecast(self, user_id: int) -> List[ForecastOut]:
        today = date.today()
        month_start = today.replace(day=1)
        prev_start = (month_start - timedelta(days=1)).replace(day=1)
        prev2_start = (prev_start - timedelta(days=1)).replace(day=1)
        prev2_end = prev_start - timedelta(days=1)

        current = {c["category"]: c["total"] for c in self.tx_repo.get_category_totals(user_id, month_start, today)}
        prev = {c["category"]: c["total"] for c in self.tx_repo.get_category_totals(user_id, prev_start, month_start - timedelta(days=1))}
        prev2 = {c["category"]: c["total"] for c in self.tx_repo.get_category_totals(user_id, prev2_start, prev2_end)}

        all_cats = set(current) | set(prev) | set(prev2)
        forecasts = []
        for cat in all_cats:
            vals = [v for v in [prev2.get(cat), prev.get(cat), current.get(cat)] if v]
            if not vals:
                continue
            avg = sum(vals) / len(vals)
            latest = vals[-1]
            trend = "stable"
            if len(vals) >= 2 and vals[-1] > vals[-2] * 1.1:
                trend = "up"
            elif len(vals) >= 2 and vals[-1] < vals[-2] * 0.9:
                trend = "down"
            forecasts.append(ForecastOut(category=cat, predicted_amount=round(avg, 2), trend=trend))

        return sorted(forecasts, key=lambda x: -x.predicted_amount)

    def chat(self, user_id: int, messages: List[dict], language: str = "en") -> str:
        from app.core.config import settings

        if not settings.GROQ_API_KEY:
            return "Groq API key is not configured. Please set GROQ_API_KEY in your environment."

        try:
            from openai import OpenAI
        except ImportError:
            return "The 'openai' package is not installed on the server. Run: pip install openai"

        try:
            return self._call_groq(user_id, messages, language, settings.GROQ_API_KEY)
        except Exception as exc:
            import logging
            logging.getLogger(__name__).error("Groq chat error: %s", exc, exc_info=True)
            lang_err = "Đã xảy ra lỗi khi kết nối với AI. Vui lòng thử lại." if language == "vi" \
                else "An error occurred while connecting to the AI. Please try again."
            return lang_err

    def _call_groq(self, user_id: int, messages: List[dict], language: str, api_key: str) -> str:
        from openai import OpenAI
        client = OpenAI(api_key=api_key, base_url="https://api.groq.com/openai/v1")

        CATEGORIES = [
            "Food & Drinks", "Transportation", "Education", "Entertainment",
            "Healthcare", "Shopping", "Housing", "Utilities", "Personal Care",
            "Travel", "Investment", "Salary", "Freelance", "Other",
        ]

        tools = [
            {
                "type": "function",
                "function": {
                    "name": "get_transactions",
                    "description": "Get user's recent transactions with id, date, type, amount, category, description",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "limit": {"type": "integer", "description": "Max number of transactions", "default": 20},
                            "days": {"type": "integer", "description": "Look back N days", "default": 30},
                        },
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "get_budget_summary",
                    "description": "Get user's budget limits and current spending per category",
                    "parameters": {"type": "object", "properties": {}},
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "get_monthly_summary",
                    "description": "Get total income and expense for a specific month",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "year": {"type": "integer"},
                            "month": {"type": "integer"},
                        },
                        "required": ["year", "month"],
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "add_transaction",
                    "description": "Add a new income or expense transaction for the user",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "type": {"type": "string", "enum": ["income", "expense"], "description": "Transaction type"},
                            "amount": {"type": "number", "description": "Amount in VND"},
                            "category": {"type": "string", "enum": CATEGORIES, "description": "Spending/income category"},
                            "description": {"type": "string", "description": "Short description of the transaction"},
                            "date": {"type": "string", "description": "Date in YYYY-MM-DD format, defaults to today"},
                        },
                        "required": ["type", "amount", "category", "description"],
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "update_transaction",
                    "description": "Update an existing transaction by its ID. Only pass fields that need to change.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "transaction_id": {"type": "integer", "description": "ID of the transaction to update"},
                            "type": {"type": "string", "enum": ["income", "expense"]},
                            "amount": {"type": "number"},
                            "category": {"type": "string", "enum": CATEGORIES},
                            "description": {"type": "string"},
                            "date": {"type": "string", "description": "Date in YYYY-MM-DD format"},
                        },
                        "required": ["transaction_id"],
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "delete_transaction",
                    "description": "Permanently delete a transaction by its ID",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "transaction_id": {"type": "integer", "description": "ID of the transaction to delete"},
                        },
                        "required": ["transaction_id"],
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "set_budget",
                    "description": "Create or update a monthly budget limit for a category",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "category": {"type": "string", "enum": CATEGORIES},
                            "monthly_limit": {"type": "number", "description": "Monthly budget limit in VND"},
                        },
                        "required": ["category", "monthly_limit"],
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "delete_budget",
                    "description": "Remove the budget limit for a category",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "category": {"type": "string", "enum": CATEGORIES},
                        },
                        "required": ["category"],
                    },
                },
            },
        ]

        lang_instruction = "Vietnamese" if language == "vi" else "English"
        from datetime import date as _date
        today_str = _date.today().isoformat()
        system_msg = {
            "role": "system",
            "content": (
                f"You are a helpful personal finance AI Agent. Always respond in {lang_instruction}. "
                f"Today's date is {today_str}. "
                "You have access to tools to READ and WRITE data: you can add, update, and delete transactions, "
                "and set or remove budget limits. "
                "When the user asks to add/record/log a transaction, use the add_transaction tool directly — "
                "do NOT ask for confirmation unless critical info (amount or type) is missing. "
                "After any write operation, confirm what was done in a friendly way. "
                "Format currency values in VND clearly (e.g. 50,000 VND). Be concise and helpful."
            ),
        }

        msgs = [system_msg] + messages

        for _ in range(5):
            response = client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=msgs,
                tools=tools,
                tool_choice="auto",
            )
            choice = response.choices[0]
            msg = choice.message

            if choice.finish_reason != "tool_calls":
                return msg.content or ""

            msgs.append(msg.model_dump(exclude_none=True))

            for tool_call in (msg.tool_calls or []):
                fn_name = tool_call.function.name
                args = json.loads(tool_call.function.arguments or "{}")

                if fn_name == "get_transactions":
                    result = self._tool_get_transactions(user_id, **args)
                elif fn_name == "get_budget_summary":
                    result = self._tool_get_budget_summary(user_id)
                elif fn_name == "get_monthly_summary":
                    result = self._tool_get_monthly_summary(user_id, **args)
                elif fn_name == "add_transaction":
                    result = self._tool_add_transaction(user_id, **args)
                elif fn_name == "update_transaction":
                    result = self._tool_update_transaction(user_id, **args)
                elif fn_name == "delete_transaction":
                    result = self._tool_delete_transaction(user_id, **args)
                elif fn_name == "set_budget":
                    result = self._tool_set_budget(user_id, **args)
                elif fn_name == "delete_budget":
                    result = self._tool_delete_budget(user_id, **args)
                else:
                    result = {"error": "Unknown tool"}

                msgs.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": json.dumps(result, ensure_ascii=False, default=str),
                })

        return "Sorry, I could not complete this request."

    def _tool_get_transactions(self, user_id: int, limit: int = 20, days: int = 30) -> dict:
        from datetime import date, timedelta
        end = date.today()
        start = end - timedelta(days=days)
        items, total = self.tx_repo.get_all(user_id, skip=0, limit=limit, start_date=start, end_date=end)
        return {
            "total_count": total,
            "transactions": [
                {
                    "id": t.id,
                    "date": str(t.transaction_date),
                    "type": t.type,
                    "category": t.category,
                    "amount": float(t.amount),
                    "description": t.description,
                }
                for t in items
            ],
        }

    def _tool_get_budget_summary(self, user_id: int) -> dict:
        from datetime import date
        today = date.today()
        month_start = today.replace(day=1)
        budgets = self.budget_repo.get_by_user(user_id)
        spending = {c["category"]: c["total"] for c in self.tx_repo.get_category_totals(user_id, month_start, today)}
        return {
            "budgets": [
                {
                    "category": b.category,
                    "limit": float(b.monthly_limit),
                    "spent": spending.get(b.category, 0),
                    "remaining": float(b.monthly_limit) - spending.get(b.category, 0),
                }
                for b in budgets
            ]
        }

    def _tool_get_monthly_summary(self, user_id: int, year: int, month: int) -> dict:
        summary = self.tx_repo.get_monthly_summary(user_id, year, month)
        return {"year": year, "month": month, **summary, "net": summary["income"] - summary["expense"]}

    def _tool_add_transaction(
        self, user_id: int, type: str, amount: float,
        category: str, description: str, date: str = None,
    ) -> dict:
        from datetime import date as date_cls
        tx_date = date_cls.fromisoformat(date) if date else date_cls.today()
        tx = self.tx_repo.create(
            user_id,
            type=type,
            amount=amount,
            category=category,
            description=description,
            transaction_date=tx_date,
        )
        return {"success": True, "transaction_id": tx.id, "message": f"Added {type} of {amount:,.0f} VND for {category}"}

    def _tool_update_transaction(self, user_id: int, transaction_id: int, **kwargs) -> dict:
        tx = self.tx_repo.get_by_id(transaction_id, user_id)
        if not tx:
            return {"success": False, "message": f"Transaction {transaction_id} not found"}
        if "date" in kwargs:
            from datetime import date as date_cls
            kwargs["transaction_date"] = date_cls.fromisoformat(kwargs.pop("date"))
        self.tx_repo.update(tx, **kwargs)
        return {"success": True, "message": f"Transaction {transaction_id} updated"}

    def _tool_delete_transaction(self, user_id: int, transaction_id: int) -> dict:
        tx = self.tx_repo.get_by_id(transaction_id, user_id)
        if not tx:
            return {"success": False, "message": f"Transaction {transaction_id} not found"}
        self.tx_repo.delete(tx)
        return {"success": True, "message": f"Transaction {transaction_id} deleted"}

    def _tool_set_budget(self, user_id: int, category: str, monthly_limit: float) -> dict:
        existing = self.budget_repo.get_by_category(user_id, category)
        if existing:
            self.budget_repo.update(existing, monthly_limit)
            return {"success": True, "message": f"Updated budget for {category} to {monthly_limit:,.0f} VND/month"}
        self.budget_repo.create(user_id, category, monthly_limit)
        return {"success": True, "message": f"Created budget for {category}: {monthly_limit:,.0f} VND/month"}

    def _tool_delete_budget(self, user_id: int, category: str) -> dict:
        existing = self.budget_repo.get_by_category(user_id, category)
        if not existing:
            return {"success": False, "message": f"No budget found for {category}"}
        self.budget_repo.delete(existing)
        return {"success": True, "message": f"Deleted budget for {category}"}


    def categorize(self, description: str) -> CategorizeResponse:
        category, confidence = categorize_description(description)
        return CategorizeResponse(category=category, confidence=confidence)

    def get_insights(self, user_id: int) -> List[InsightOut]:
        today = date.today()
        month_start = today.replace(day=1)
        prev_month_end = month_start - timedelta(days=1)
        prev_month_start = prev_month_end.replace(day=1)

        current = self.tx_repo.get_category_totals(user_id, month_start, today)
        previous = self.tx_repo.get_category_totals(user_id, prev_month_start, prev_month_end)
        summary = self.tx_repo.get_monthly_summary(user_id, today.year, today.month)
        budgets = self.budget_repo.get_by_user(user_id)

        insights: List[InsightOut] = []

        income = summary.get("income", 0)
        expense = summary.get("expense", 0)

        if income > 0:
            food_total = next((c["total"] for c in current if c["category"] == "Food & Drinks"), 0)
            pct = (food_total / income) * 100
            if pct > 30:
                insights.append(InsightOut(
                    message=f"You spent {pct:.0f}% of your income on Food & Drinks this month.",
                    type="warning",
                ))

        prev_map = {c["category"]: c["total"] for c in previous}
        for cat in current:
            prev_val = prev_map.get(cat["category"], 0)
            if prev_val > 0:
                change = ((cat["total"] - prev_val) / prev_val) * 100
                if change >= 30:
                    insights.append(InsightOut(
                        message=f"{cat['category']} expenses increased by {change:.0f}% vs last month.",
                        type="warning",
                    ))
                elif change <= -20:
                    insights.append(InsightOut(
                        message=f"Great job! {cat['category']} expenses dropped by {abs(change):.0f}%.",
                        type="success",
                    ))

        for budget in budgets:
            spent = next((c["total"] for c in current if c["category"] == budget.category), 0)
            limit = float(budget.monthly_limit)
            if spent >= limit * 0.9:
                insights.append(InsightOut(
                    message=f"You're approaching your {budget.category} budget ({spent:,.0f}/{limit:,.0f} VND).",
                    type="warning",
                ))

        days_in_month = 30
        days_elapsed = today.day
        if days_elapsed > 0 and expense > 0:
            projected = (expense / days_elapsed) * days_in_month
            insights.append(InsightOut(
                message=f"At current pace, you'll spend {projected:,.0f} VND this month.",
                type="info",
            ))

        if not insights:
            insights.append(InsightOut(message="Your finances look healthy this month!", type="success"))

        return insights

    def get_forecast(self, user_id: int) -> List[ForecastOut]:
        today = date.today()
        month_start = today.replace(day=1)
        prev_start = (month_start - timedelta(days=1)).replace(day=1)
        prev2_start = (prev_start - timedelta(days=1)).replace(day=1)
        prev2_end = prev_start - timedelta(days=1)

        current = {c["category"]: c["total"] for c in self.tx_repo.get_category_totals(user_id, month_start, today)}
        prev = {c["category"]: c["total"] for c in self.tx_repo.get_category_totals(user_id, prev_start, month_start - timedelta(days=1))}
        prev2 = {c["category"]: c["total"] for c in self.tx_repo.get_category_totals(user_id, prev2_start, prev2_end)}

        all_cats = set(current) | set(prev) | set(prev2)
        forecasts = []
        for cat in all_cats:
            vals = [v for v in [prev2.get(cat), prev.get(cat), current.get(cat)] if v]
            if not vals:
                continue
            avg = sum(vals) / len(vals)
            latest = vals[-1]
            trend = "stable"
            if len(vals) >= 2 and vals[-1] > vals[-2] * 1.1:
                trend = "up"
            elif len(vals) >= 2 and vals[-1] < vals[-2] * 0.9:
                trend = "down"
            forecasts.append(ForecastOut(category=cat, predicted_amount=round(avg, 2), trend=trend))

        return sorted(forecasts, key=lambda x: -x.predicted_amount)
