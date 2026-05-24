"""Service layer — forecast explanation generation."""

from app.ml.explainer import explainer


class ExplainerService:
    """Service for generating LLM-powered forecast explanations."""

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
        """Generate a plain-English explanation for a forecast."""
        return await explainer.explain_forecast(
            spike_summary=spike_summary,
            confidence_pct=confidence_pct,
            confidence_reason=confidence_reason,
            cause_breakdown=cause_breakdown,
            timing_window=timing_window,
            actions=actions,
            city=city,
            property_name=property_name,
        )


explainer_service = ExplainerService()
