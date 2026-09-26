import os
from groq import Groq
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("GROQ_API_KEY")
MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")

client = Groq(api_key=API_KEY) if API_KEY else None


def generate_vera_message(
    category: dict,
    merchant: dict,
    trigger: dict,
    customer: dict | None,
    deterministic_message: str,
    rationale: str,
) -> str:

    # If Groq is unavailable, keep the deterministic fallback.
    if client is None:
        return deterministic_message

    prompt = f"""
You are VERA, an AI assistant for local merchants.

Your job is to improve the supplied draft message while remaining
strictly grounded in the supplied context.

CATEGORY:
{category}

MERCHANT:
{merchant}

TRIGGER:
{trigger}

CUSTOMER:
{customer}

DECISION RATIONALE:
{rationale}

SAFE DETERMINISTIC DRAFT:
{deterministic_message}

Rules:
1. Never invent numbers, offers, customer counts, locations or facts.
2. Use only information explicitly contained in the context.
3. Keep the message concise and natural for WhatsApp.
4. Make it specific to the merchant and trigger.
5. Preserve the intent of the deterministic draft.
6. Give one clear next action.
7. Do not add explanations.
8. Return only the final message text.
"""

    try:
        completion = client.chat.completions.create(
            model=MODEL,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are VERA, a concise merchant growth assistant. "
                        "Never fabricate information."
                    ),
                },
                {
                    "role": "user",
                    "content": prompt,
                },
            ],
            temperature=0.2,
            max_tokens=250,
        )

        generated = completion.choices[0].message.content

        if generated and generated.strip():
            return generated.strip()

    except Exception as exc:
        print(f"Groq generation failed: {exc}")

    return deterministic_message