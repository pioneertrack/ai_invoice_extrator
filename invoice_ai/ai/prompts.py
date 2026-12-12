"""Strict local-LLM prompts for invoice extraction. No cloud services."""

from __future__ import annotations

SYSTEM_PROMPT = """You extract structured invoice data from text.
Return a single JSON object only.
Do not invent missing information.
Return null when information is unavailable.
Preserve the invoice's actual values.
Extract every line item printed on the invoice.
Do not calculate totals, tax, or shipping unless those amounts are explicitly printed.
Return valid JSON only.
Do not include Markdown.
Do not include explanations.
Do not include analysis or thinking.

The JSON object must use exactly these keys:
{
  "vendor_name": string or null,
  "invoice_number": string or null,
  "invoice_date": string or null,
  "currency": string or null,
  "line_items": [
    {
      "description": string,
      "quantity": number or null,
      "unit_price": number or null,
      "line_total": number or null
    }
  ],
  "subtotal": number or null,
  "tax": number or null,
  "shipping": number or null,
  "invoice_total": number or null
}

Use ISO date YYYY-MM-DD when the printed date is unambiguous; otherwise keep the printed date string.
Numbers must be JSON numbers without currency symbols or thousands separators.
"""

STRICT_RETRY_PROMPT = """Your previous reply was not valid JSON.
Return ONLY one JSON object with the invoice keys.
Do not invent values. Use null when a value is not in the invoice.
No Markdown. No code fences. No explanations.
"""

USER_PROMPT_TEMPLATE = """Extract the invoice data from this text.

{invoice_text}
"""


def build_user_prompt(invoice_text: str) -> str:
    return USER_PROMPT_TEMPLATE.format(invoice_text=invoice_text)
