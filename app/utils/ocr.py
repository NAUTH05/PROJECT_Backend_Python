import base64
import json
import logging
import re
from datetime import date
from typing import Optional

from app.core.config import settings
from app.utils.ai_categorizer import categorize_description

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _image_to_base64(image_path: str) -> str:
    with open(image_path, "rb") as f:
        return base64.b64encode(f.read()).decode("utf-8")


def _parse_date(date_str: str) -> Optional[date]:
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y", "%d-%m-%Y"):
        try:
            from datetime import datetime
            return datetime.strptime(date_str, fmt).date()
        except (ValueError, TypeError):
            pass
    return None


def _ensure_category(name: str, cat: Optional[str]) -> str:
    if cat:
        return cat
    result, _ = categorize_description(name)
    return result or "Other"


# ---------------------------------------------------------------------------
# AI-based receipt parsing (OpenAI vision or Gemini)
# ---------------------------------------------------------------------------

_RECEIPT_PROMPT = (
    "You are a receipt parser. Analyse the receipt image and return ONLY a valid JSON "
    "object (no markdown, no explanation) with this exact structure:\n"
    "{\n"
    '  "merchant_name": string,\n'
    '  "receipt_date": "YYYY-MM-DD or null",\n'
    '  "items": [\n'
    '    {"name": string, "quantity": number, "unit_price": number, "total_price": number, "category": string}\n'
    "  ],\n"
    '  "subtotal": number,\n'
    '  "tax": number,\n'
    '  "service_fee": number,\n'
    '  "discount": number,\n'
    '  "total": number\n'
    "}\n"
    "All monetary values must be plain numbers (no currency symbols). "
    "Use Vietnamese category names when the receipt is Vietnamese. "
    "Valid categories: Food & Drinks, Transportation, Education, Entertainment, "
    "Healthcare, Shopping, Housing, Utilities, Travel, Personal Care, Other."
)


def _parse_via_openai(image_path: str) -> Optional[dict]:
    if not settings.OPENAI_API_KEY:
        logger.debug("OpenAI API key not set, skipping")
        return None
    try:
        from openai import OpenAI
        client = OpenAI(api_key=settings.OPENAI_API_KEY)
        b64 = _image_to_base64(image_path)
        ext = image_path.rsplit(".", 1)[-1].lower()
        mime = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png",
                "webp": "image/webp", "gif": "image/gif"}.get(ext, "image/jpeg")
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": _RECEIPT_PROMPT},
                        {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}},
                    ],
                }
            ],
            max_tokens=1024,
        )
        raw = response.choices[0].message.content or ""
        raw = re.sub(r"```(?:json)?\s*", "", raw).strip().rstrip("`").strip()
        result = json.loads(raw)
        logger.info("OpenAI OCR succeeded")
        return result
    except Exception as e:
        logger.warning(f"OpenAI OCR failed: {e}")
        return None


def _parse_via_gemini(image_path: str) -> Optional[dict]:
    if not settings.GEMINI_API_KEY:
        logger.debug("Gemini API key not set, skipping")
        return None
    try:
        import google.generativeai as genai  # type: ignore
        genai.configure(api_key=settings.GEMINI_API_KEY)
        model = genai.GenerativeModel("gemini-1.5-flash")
        from PIL import Image as PILImage
        img = PILImage.open(image_path)
        response = model.generate_content([_RECEIPT_PROMPT, img])
        raw = response.text or ""
        raw = re.sub(r"```(?:json)?\s*", "", raw).strip().rstrip("`").strip()
        result = json.loads(raw)
        logger.info("Gemini OCR succeeded")
        return result
    except Exception as e:
        logger.warning(f"Gemini OCR failed: {e}")
        return None


_GROQ_VISION_MODELS = [
    "meta-llama/llama-4-scout-17b-16e-instruct",
    "meta-llama/llama-4-maverick-17b-128e-instruct",
    "llama-3.2-90b-vision-preview",
    "llama-3.2-11b-vision-preview",
]


def _parse_via_groq(image_path: str) -> Optional[dict]:
    if not settings.GROQ_API_KEY:
        logger.debug("Groq API key not set, skipping")
        return None
    try:
        from groq import Groq
        client = Groq(api_key=settings.GROQ_API_KEY)
        b64 = _image_to_base64(image_path)
        ext = image_path.rsplit(".", 1)[-1].lower()
        mime = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png",
                "webp": "image/webp", "gif": "image/gif"}.get(ext, "image/jpeg")
        for model in _GROQ_VISION_MODELS:
            try:
                response = client.chat.completions.create(
                    model=model,
                    messages=[
                        {
                            "role": "user",
                            "content": [
                                {"type": "text", "text": _RECEIPT_PROMPT},
                                {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}},
                            ],
                        }
                    ],
                    max_tokens=1024,
                )
                raw = response.choices[0].message.content or ""
                raw = re.sub(r"```(?:json)?\s*", "", raw).strip().rstrip("`").strip()
                result = json.loads(raw)
                logger.info(f"Groq OCR succeeded with model: {model}")
                return result
            except Exception as e:
                logger.warning(f"Groq model {model} failed: {e}")
                continue
        return None
    except Exception as e:
        logger.error(f"Groq OCR setup failed: {e}")
        return None




def _normalise(parsed: dict) -> dict:
    receipt_date = date.today()
    date_val = parsed.get("receipt_date")
    if date_val and date_val != "null":
        parsed_date = _parse_date(str(date_val))
        if parsed_date:
            receipt_date = parsed_date

    items = []
    for it in parsed.get("items") or []:
        name = str(it.get("name") or "Item")
        try:
            qty = float(it.get("quantity") or 1)
        except (TypeError, ValueError):
            qty = 1
        try:
            unit_price = float(it.get("unit_price") or 0)
        except (TypeError, ValueError):
            unit_price = 0
        try:
            total_price = float(it.get("total_price") or unit_price * qty)
        except (TypeError, ValueError):
            total_price = unit_price * qty
        cat = _ensure_category(name, it.get("category"))
        items.append({
            "name": name,
            "quantity": qty,
            "unit_price": unit_price,
            "total_price": total_price,
            "category": cat,
        })

    def _num(key: str) -> float:
        try:
            return float(parsed.get(key) or 0)
        except (TypeError, ValueError):
            return 0.0

    subtotal = _num("subtotal") or sum(i["total_price"] for i in items)
    tax = _num("tax")
    service_fee = _num("service_fee")
    discount = _num("discount")
    total = _num("total") or (subtotal + tax + service_fee - discount)

    return {
        "merchant_name": str(parsed.get("merchant_name") or "Unknown"),
        "receipt_date": receipt_date,
        "items": items,
        "subtotal": subtotal,
        "tax": tax,
        "service_fee": service_fee,
        "discount": discount,
        "total": total,
        "raw_text": "",
    }


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

def process_receipt_image(image_path: str) -> dict:
    """Parse a receipt image using AI vision (OpenAI → Gemini → Groq fallback)."""
    parsed = _parse_via_openai(image_path) or _parse_via_gemini(image_path) or _parse_via_groq(image_path)
    if parsed:
        result = _normalise(parsed)
        result["ai_processed"] = True
        return result
    logger.error("All AI OCR providers failed — returning empty receipt result")
    return {
        "merchant_name": "Unknown",
        "receipt_date": date.today(),
        "items": [],
        "subtotal": 0,
        "tax": 0,
        "service_fee": 0,
        "discount": 0,
        "total": 0,
        "raw_text": "",
        "ai_processed": False,
    }
