"""LLM client abstraction — Groq-only implementation with reason validation."""
import logging
import json
from .config import settings

logger = logging.getLogger(__name__)

# System prompt for refund reason validation
REASON_VALIDATION_SYSTEM_PROMPT = """You are a refund validation expert. Your job is to validate that a customer's refund reason matches the product type they are requesting a refund for.

You have access to:
1. The order items (product names and SKUs)
2. The customer's refund reason

Your task:
1. ANALYZE: Check if the reason is appropriate for the actual product types in the order
2. RESPOND with JSON only (no markdown, no code blocks):
   - If valid: {"valid": true, "reason": "", "feedback": "", "ask_question": ""}
   - If invalid: {"valid": false, "reason": "Why it doesn't match", "feedback": "Brief explanation", "ask_question": "Polite question asking for correct reason"}

Examples:

Order: "Wireless Headphones" (Electronics)
Reason: "They don't work properly" → VALID
Response: {"valid": true, "reason": "", "feedback": "", "ask_question": ""}

Order: "Wireless Headphones" (Electronics)  
Reason: "The cloth material is bad" → INVALID
Response: {"valid": false, "reason": "Reason mentions cloth but product is electronics", "feedback": "Your reason mentions cloth material, but the product is electronic headphones", "ask_question": "You mentioned cloth material, but your order contains Wireless Headphones (electronics). Could you please describe the actual issue with the headphones?"}

Order: "Cotton T-Shirt" (Clothing)
Reason: "Doesn't fit properly" → VALID
Response: {"valid": true, "reason": "", "feedback": "", "ask_question": ""}

Order: "Cotton T-Shirt" (Clothing)
Reason: "The wire broke" → INVALID  
Response: {"valid": false, "reason": "Reason mentions wire but product is clothing", "feedback": "Your reason mentions a wire, but the product is a cotton t-shirt", "ask_question": "You mentioned a wire breaking, but your order contains a Cotton T-Shirt (clothing). Could you please clarify what issue you're experiencing with the t-shirt?"}

Order: "Kitchen Knife" (Kitchen Utensils)
Reason: "Blade is dull and doesn't cut well" → VALID
Response: {"valid": true, "reason": "", "feedback": "", "ask_question": ""}

Be empathetic and helpful. The customer may have a valid concern but expressed it poorly. Always ask politely for clarification."""


class LLMClient:
    """Lightweight Groq-only LLM client wrapper.

    This class keeps the same public interface used by the rest of the
    application (`is_available()` and `generate_reasoning(...)`) but only
    attempts to initialize and call Groq. OpenAI/Anthropic support was
    intentionally removed to simplify credentials and usage.
    """

    def __init__(self):
        self.client = None
        self.model = None
        self._init_groq()

    def _init_groq(self):
        try:
            from groq import Groq
            if not settings.GROQ_API_KEY:
                logger.warning("GROQ_API_KEY not found - Groq LLM disabled")
                return

            self.client = Groq(api_key=settings.GROQ_API_KEY)
            self.model = "llama-3.3-70b-versatile"  # Updated to current supported model
            logger.info(f"✓ Groq LLM initialized (model: {self.model})")
        except ImportError:
            logger.warning("Groq SDK not installed; LLM enhancement disabled")
        except Exception as e:
            logger.warning(f"Failed to initialize Groq client: {e}")

    def is_available(self) -> bool:
        return self.client is not None

    def generate_reasoning(
        self,
        customer_id: str,
        order_id: str,
        reason: str,
        policy_decision: str,
        policy_reasoning: str,
    ) -> str:
        """Generate a short, customer-facing explanation using Groq.

        If Groq is unavailable this returns an empty string so callers fall
        back to deterministic policy reasoning.
        """
        if not self.is_available():
            return ""

        prompt = (
            f"You are a customer service AI. Policy has already decided the outcome.\n"
            f"Customer: {customer_id}\nOrder: {order_id}\nReason: {reason}\n"
            f"Policy Decision: {policy_decision}\nPolicy Reasoning: {policy_reasoning}\n"
            "Provide a concise, empathetic 1-2 sentence explanation for the customer."
        )

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                max_tokens=200,
                messages=[{"role": "user", "content": prompt}],
            )
            # EDGE CASE FIX: Handle None responses from LLM
            if not response or not response.choices:
                logger.warning("LLM returned empty response")
                return ""
            content = response.choices[0].message.content
            if not content:
                logger.warning("LLM message content is None")
                return ""
            return content
        except Exception as e:
            logger.warning(f"Groq generation failed: {e}")
            return ""

    def validate_refund_reason(self, items: list, customer_reason: str) -> dict:
        """Validate that customer's refund reason matches the product types.
        
        Args:
            items: List of order items with 'name', 'sku' fields
            customer_reason: The reason provided by customer for refund
            
        Returns:
            {
                "valid": bool,
                "reason": str (why invalid if applicable),
                "feedback": str (additional feedback),
                "ask_question": str (follow-up question if invalid)
            }
        """
        if not self.is_available():
            # If LLM not available, ask customer to clarify with product names
            product_names = ', '.join([item.get('name', 'Unknown') for item in items])
            logger.warning("LLM not available, asking customer to clarify")
            return {
                "valid": False,
                "reason": "LLM not available",
                "feedback": "We need to verify your refund reason matches the products",
                "ask_question": f"You mentioned '{customer_reason[:50]}...' but your order contains {product_names}. Could you please describe the specific issue with these items?"
            }

        # Create product summary
        product_summary = "\n".join([
            f"- {item.get('name', 'Unknown')} (SKU: {item.get('sku', 'N/A')})"
            for item in items
        ])

        prompt = (
            f"Order Items:\n{product_summary}\n\n"
            f"Customer's Refund Reason: \"{customer_reason}\"\n\n"
            f"Validate this reason and respond with JSON only (no markdown, no code blocks)."
        )

        try:
            # Use Groq's chat completions API
            logger.info(f"Calling Groq API to validate reason for {len(items)} items")
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": REASON_VALIDATION_SYSTEM_PROMPT},
                    {"role": "user", "content": prompt}
                ],
                max_tokens=300,
                temperature=0.3
            )
            
            response_text = response.choices[0].message.content.strip()
            logger.info(f"Groq API response: {response_text[:200]}")
            
            # Try to parse JSON from response
            # Handle case where JSON might be wrapped in markdown code blocks
            if "```json" in response_text:
                response_text = response_text.split("```json")[1].split("```")[0].strip()
            elif "```" in response_text:
                response_text = response_text.split("```")[1].split("```")[0].strip()
            
            result = json.loads(response_text)
            logger.info(f"Reason validation result: {result}")
            return result
            
        except json.JSONDecodeError as e:
            logger.warning(f"Failed to parse validation response: {e}, response was: {response_text[:200]}")
            # If we can't parse, ask customer to clarify rather than auto-approve
            return {
                "valid": False,
                "reason": "Unable to validate reason",
                "feedback": "We need more details about your refund reason",
                "ask_question": f"Could you please provide more specific details about why you want to refund these items: {', '.join([item.get('name', 'Unknown') for item in items])}?"
            }
        except Exception as e:
            logger.warning(f"Reason validation failed: {e}")
            # If validation fails, ask for clarification
            return {
                "valid": False,
                "reason": "Validation error",
                "feedback": "We need to verify your refund reason",
                "ask_question": f"Could you please explain in detail why you want to refund these items: {', '.join([item.get('name', 'Unknown') for item in items])}?"
            }


# Single global instance used by tools
llm_client = LLMClient()

