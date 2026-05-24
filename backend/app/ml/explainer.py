"""LLM-powered explanation generator for HotelPulse forecasts.

Turns ML prediction outputs into plain-English explanations that
hotel managers can understand and act on.
"""

from typing import Any

from loguru import logger

from app.config import settings


class ForecastExplainer:
    """Generates natural-language explanations for demand forecasts.

    Uses an LLM (default: GPT-4o-mini via LiteLLM) to translate
    prediction outputs into actionable, jargon-free explanations
    tailored for hotel General Managers.
    """

    def __init__(self):
        self._llm_available = bool(settings.LLM_API_KEY)

    async def explain_forecast(
        self,
        spike_summary: str,
        confidence_pct: float,
        confidence_reason: str,
        cause_breakdown: list[dict],
        timing_window: dict,
        actions: list[dict],
        city: str,
        property_name: str,
    ) -> str:
        """Generate a full explanation for a forecast alert.

        Args:
            spike_summary: One-line summary of the surge
            confidence_pct: Confidence percentage (0-100)
            confidence_reason: Brief reason for confidence level
            cause_breakdown: List of {signal_name, weight, details} dicts
            timing_window: {start, peak, end, lead_time_days}
            actions: List of {category, action_text} dicts
            city: Property city
            property_name: Property name

        Returns:
            Plain-English explanation string
        """
        if not self._llm_available:
            return self._generate_fallback_explanation(
                spike_summary, confidence_pct, confidence_reason,
                cause_breakdown, timing_window, city,
            )

        try:
            return await self._generate_llm_explanation(
                spike_summary, confidence_pct, confidence_reason,
                cause_breakdown, timing_window, actions,
                city, property_name,
            )
        except Exception as e:
            logger.warning(f"LLM explanation failed: {e}")
            return self._generate_fallback_explanation(
                spike_summary, confidence_pct, confidence_reason,
                cause_breakdown, timing_window, city,
            )

    async def _generate_llm_explanation(
        self,
        spike_summary: str,
        confidence_pct: float,
        confidence_reason: str,
        cause_breakdown: list[dict],
        timing_window: dict,
        actions: list[dict],
        city: str,
        property_name: str,
    ) -> str:
        """Use LLM to generate a rich, contextual explanation."""
        from litellm import acompletion

        causes_text = "\n".join(
            f"- {c.get('signal_name', 'Unknown')} (weight: {c.get('weight', 'N/A')})"
            for c in cause_breakdown
        )

        actions_text = "\n".join(
            f"- [{a.get('category', 'general')}] {a.get('action_text', '')}"
            for a in actions
        )

        prompt = f"""You are HotelPulse, an AI forecasting assistant for hotel managers.
Explain the following demand forecast in plain, actionable language.

**Spike summary:** {spike_summary}
**Confidence:** {confidence_pct}% — {confidence_reason}
**City:** {city}
**Property:** {property_name}

**Contributing signals/causes:**
{causes_text or "None identified"}

**Timing window:**
- Start: {timing_window.get('start', 'N/A')}
- Peak: {timing_window.get('peak', 'N/A')}
- End: {timing_window.get('end', 'N/A')}
- Lead time: {timing_window.get('lead_time_days', 'N/A')} days

**Recommended actions:**
{actions_text or "None specified"}

Write a concise, operational explanation (2-3 paragraphs) that a hotel GM can read in 30 seconds.
Focus on: what is happening, why, when to act, and what to do. Use Indian context naturally.
Do NOT use jargon. Be specific and actionable."""

        response = await acompletion(
            model=settings.LLM_MODEL,
            api_key=settings.LLM_API_KEY,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=500,
            temperature=0.3,
        )

        return response.choices[0].message.content.strip()

    def _generate_fallback_explanation(
        self,
        spike_summary: str,
        confidence_pct: float,
        confidence_reason: str,
        cause_breakdown: list[dict],
        timing_window: dict,
        city: str,
    ) -> str:
        """Generate a template-based explanation when LLM is unavailable."""
        causes_text = ""
        if cause_breakdown:
            causes = [c.get("signal_name", "Unknown") for c in cause_breakdown[:3]]
            causes_text = f" Key drivers: {'; '.join(causes)}."

        timing_text = ""
        if timing_window.get("lead_time_days") is not None:
            timing_text = (
                f" You have approximately {timing_window['lead_time_days']} days "
                f"lead time before the surge begins on {timing_window.get('start', 'N/A')}."
            )

        return (
            f"{spike_summary}. "
            f"Confidence: {confidence_pct}% ({confidence_reason})."
            f"{causes_text}"
            f"{timing_text}"
            f" Recommended actions are listed below."
        )


explainer = ForecastExplainer()
