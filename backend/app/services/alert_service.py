"""Alert generation service — evaluates signals and creates actionable alerts.

Alert generation rules (run on-demand or after each signal poll):
  1. Critical surge   → confidence > 0.85 AND impact_pct > 25
  2. High surge       → confidence > 0.70 AND impact_pct > 15
  3. Medium signal    → confidence > 0.50 AND impact_pct > 10
  4. Weather advisory → weather+ category signals with rainy/snowy indicators
  5. City cluster     → 3+ signals in same city within a 7-day window
"""

from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import datetime, timedelta
from typing import Any

from loguru import logger
from sqlalchemy import select, func, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.alert import Alert, AlertSeverity, AlertCategory
from app.models.signal import Signal, SignalCategory


# ── Thresholds (tunable) ──────────────────────────────────────────────────

_CRITICAL_CONFIDENCE = 0.85
_CRITICAL_IMPACT = 25.0
_HIGH_CONFIDENCE = 0.70
_HIGH_IMPACT = 15.0
_MEDIUM_CONFIDENCE = 0.50
_MEDIUM_IMPACT = 10.0
_CLUSTER_MIN_SIGNALS = 3


class AlertService:
    """Business logic for alert generation and management."""

    # ── Alert generation ──────────────────────────────────────────────

    async def generate_alerts(self, db: AsyncSession) -> dict[str, int]:
        """Scan recent signals and generate alerts for any that match rules.

        Returns a summary dict with counts of generated alerts, by severity.
        """
        cutoff = datetime.utcnow() - timedelta(days=7)
        result = await db.execute(
            select(Signal).where(Signal.detected_at >= cutoff)
            .order_by(Signal.detected_at.desc())
        )
        signals = result.scalars().all()

        if not signals:
            return {"generated": 0, "by_severity": {}, "total_active": 0}

        # Build existing (signal_id, alert_category) set for dedup
        existing_result = await db.execute(
            select(Alert.signal_id, Alert.category)
            .where(Alert.signal_id.isnot(None))
        )
        existing_alerts = {
            (row.signal_id, row.category)
            for row in existing_result.all()
        }

        generated: list[Alert] = []
        severity_counts: dict[str, int] = {}

        for signal in signals:
            alert = self._evaluate_signal(signal)
            if alert is None:
                continue

            if (signal.id, alert.category) in existing_alerts:
                continue

            db.add(alert)
            generated.append(alert)
            severity_counts[alert.severity.value] = (
                severity_counts.get(alert.severity.value, 0) + 1
            )

        # City-cluster aggregated alerts
        cluster_alerts = await self._generate_cluster_alerts(db, signals)
        for ca in cluster_alerts:
            db.add(ca)
            generated.append(ca)
            severity_counts[ca.severity.value] = (
                severity_counts.get(ca.severity.value, 0) + 1
            )

        if generated:
            await db.flush()

        active = await self._count_active(db)

        logger.info(
            f"alert generation: {len(generated)} new alerts "
            f"({severity_counts}) — {active} active total"
        )
        return {
            "generated": len(generated),
            "by_severity": severity_counts,
            "total_active": active,
        }

    def _evaluate_signal(self, signal: Signal) -> Alert | None:
        """Evaluate a single signal against alert rules. Returns an Alert or None."""
        confidence = signal.confidence or 0.0
        impact = signal.expected_impact_pct or 0.0
        cat = signal.category.value

        # Rule 1: Critical surge
        if confidence >= _CRITICAL_CONFIDENCE and impact >= _CRITICAL_IMPACT:
            return Alert(
                signal_id=signal.id,
                title=f"Critical demand surge: {signal.title[:240]}",
                description=f"Very high confidence ({confidence:.0%}) surge of "
                            f"{impact:.0f}% detected. Immediate action recommended.",
                severity=AlertSeverity.CRITICAL,
                category=AlertCategory.SURGE,
                confidence_pct=round(confidence * 100, 1),
                city=signal.city,
                state=signal.state,
                expected_impact_pct=impact,
                expires_at=signal.event_end_date,
                extra_data={"signal_title": signal.title, "signal_category": cat},
            )

        # Rule 2: High surge
        if confidence >= _HIGH_CONFIDENCE and impact >= _HIGH_IMPACT:
            return Alert(
                signal_id=signal.id,
                title=f"Demand surge: {signal.title[:240]}",
                description=f"High confidence ({confidence:.0%}) demand increase of "
                            f"{impact:.0f}% expected. Prepare pricing and staffing.",
                severity=AlertSeverity.HIGH,
                category=AlertCategory.SURGE,
                confidence_pct=round(confidence * 100, 1),
                city=signal.city,
                state=signal.state,
                expected_impact_pct=impact,
                expires_at=signal.event_end_date,
                extra_data={"signal_title": signal.title, "signal_category": cat},
            )

        # Rule 3: Medium signal
        if confidence >= _MEDIUM_CONFIDENCE and impact >= _MEDIUM_IMPACT:
            return Alert(
                signal_id=signal.id,
                title=f"Signal detected: {signal.title[:240]}",
                description=f"Medium confidence ({confidence:.0%}) event with "
                            f"{impact:.0f}% estimated impact. Monitor closely.",
                severity=AlertSeverity.MEDIUM,
                category=AlertCategory.EVENT_SIGNAL,
                confidence_pct=round(confidence * 100, 1),
                city=signal.city,
                state=signal.state,
                expected_impact_pct=impact,
                expires_at=signal.event_end_date,
                extra_data={"signal_title": signal.title, "signal_category": cat},
            )

        # Rule 4: Weather advisory
        if cat == SignalCategory.WEATHER.value and confidence >= 0.4:
            title_lower = (signal.title or "").lower()
            weather_keywords = ("rain", "storm", "flood", "cyclone", "heatwave",
                                "heavy", "thunderstorm", "landslide", "monsoon")
            if any(kw in title_lower for kw in weather_keywords):
                return Alert(
                    signal_id=signal.id,
                    title=f"Weather advisory: {signal.title[:240]}",
                    description=f"Weather event detected in {signal.city or 'your area'}: "
                                f"{signal.description or signal.title}. "
                                f"May impact travel and bookings.",
                    severity=AlertSeverity.LOW,
                    category=AlertCategory.WEATHER_ADVISORY,
                    confidence_pct=round(confidence * 100, 1),
                    city=signal.city,
                    state=signal.state,
                    expected_impact_pct=impact,
                    expires_at=signal.event_end_date,
                    extra_data={"signal_title": signal.title, "signal_category": cat},
                )

        return None

    async def _generate_cluster_alerts(
        self, db: AsyncSession, signals: list[Signal],
    ) -> list[Alert]:
        """Detect cities with 3+ signals within a 7-day window and create aggregated alerts."""
        city_groups: dict[str, list[Signal]] = defaultdict(list)
        for s in signals:
            if s.city:
                city_groups[s.city].append(s)

        new_alerts: list[Alert] = []

        for city, city_signals in city_groups.items():
            if len(city_signals) < _CLUSTER_MIN_SIGNALS:
                continue

            # Dedup: skip if cluster alert already exists for this city in the last day
            day_ago = datetime.utcnow() - timedelta(days=1)
            existing = await db.execute(
                select(Alert.id).where(
                    and_(
                        Alert.city == city,
                        Alert.category == AlertCategory.SYSTEM,
                        Alert.generated_at >= day_ago,
                    )
                )
            )
            if existing.first() is not None:
                continue

            total_impact = sum(s.expected_impact_pct or 0.0 for s in city_signals)
            avg_confidence = sum(s.confidence or 0.0 for s in city_signals) / len(city_signals)
            categories = list({s.category.value for s in city_signals})
            end_dates = [s.event_end_date for s in city_signals if s.event_end_date]

            severity = AlertSeverity.HIGH if total_impact > 40 else AlertSeverity.MEDIUM

            new_alerts.append(
                Alert(
                    title=f"Activity cluster: {len(city_signals)} signals in {city}",
                    description=f"{len(city_signals)} demand signals detected in {city} "
                                f"spanning {', '.join(categories)}. "
                                f"Combined estimated impact: {total_impact:.0f}%.",
                    severity=severity,
                    category=AlertCategory.SYSTEM,
                    confidence_pct=round(avg_confidence * 100, 1),
                    city=city,
                    expected_impact_pct=round(total_impact, 1),
                    expires_at=max(end_dates) if end_dates else None,
                    extra_data={
                        "signal_count": len(city_signals),
                        "categories": categories,
                        "aggregated": True,
                    },
                )
            )

        return new_alerts

    # ── Query helpers ────────────────────────────────────────────────

    async def get_active_alerts(
        self,
        db: AsyncSession,
        severity: str | None = None,
        city: str | None = None,
        category: str | None = None,
        page: int = 1,
        page_size: int = 20,
        include_acknowledged: bool = False,
    ) -> dict[str, Any]:
        """Retrieve alerts with optional filters.

        By default returns only non-acknowledged alerts.
        Set ``include_acknowledged=True`` to return all alerts.
        """
        count_q = select(func.count(Alert.id))
        q = select(Alert)

        if not include_acknowledged:
            count_q = count_q.where(Alert.is_acknowledged == False)
            q = q.where(Alert.is_acknowledged == False)

        if severity:
            try:
                sev = AlertSeverity(severity)
                count_q = count_q.where(Alert.severity == sev)
                q = q.where(Alert.severity == sev)
            except ValueError:
                pass
        if city:
            count_q = count_q.where(func.lower(Alert.city) == city.lower())
            q = q.where(func.lower(Alert.city) == city.lower())
        if category:
            try:
                cat = AlertCategory(category)
                count_q = count_q.where(Alert.category == cat)
                q = q.where(Alert.category == cat)
            except ValueError:
                pass

        total = (await db.execute(count_q)).scalar() or 0
        q = q.order_by(Alert.generated_at.desc()) \
             .offset((page - 1) * page_size).limit(page_size)
        result = await db.execute(q)
        items = result.scalars().all()

        return {"items": items, "total": total, "page": page, "page_size": page_size}

    async def get_alert_stats(self, db: AsyncSession) -> dict[str, Any]:
        """Get aggregate alert statistics."""
        # By severity
        sev_result = await db.execute(
            select(Alert.severity, func.count(Alert.id))
            .where(Alert.is_acknowledged == False)
            .group_by(Alert.severity)
        )
        by_severity = {row.severity.value: row[1] for row in sev_result.all()}

        # By category
        cat_result = await db.execute(
            select(Alert.category, func.count(Alert.id))
            .where(Alert.is_acknowledged == False)
            .group_by(Alert.category)
        )
        by_category = {row.category.value: row[1] for row in cat_result.all()}

        # By city
        city_result = await db.execute(
            select(Alert.city, func.count(Alert.id))
            .where(
                and_(
                    Alert.is_acknowledged == False,
                    Alert.city.isnot(None),
                )
            )
            .group_by(Alert.city)
        )
        by_city = {(row.city or "unknown"): row[1] for row in city_result.all()}

        # Acknowledged today
        today_start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
        acknowledged_today = (await db.execute(
            select(func.count(Alert.id))
            .where(
                and_(
                    Alert.is_acknowledged == True,
                    Alert.acknowledged_at >= today_start,
                )
            )
        )).scalar() or 0

        total_active = sum(by_severity.values())
        critical_count = by_severity.get("critical", 0)

        return {
            "total_active": total_active,
            "by_severity": by_severity,
            "by_category": by_category,
            "by_city": by_city,
            "acknowledged_today": acknowledged_today,
            "critical_count": critical_count,
        }

    async def acknowledge_alert(self, alert_id: uuid.UUID, db: AsyncSession) -> Alert | None:
        """Mark an alert as acknowledged."""
        alert = await db.get(Alert, alert_id)
        if not alert:
            return None
        alert.is_acknowledged = True
        alert.acknowledged_at = datetime.utcnow()
        await db.flush()
        await db.refresh(alert)
        logger.info(f"Alert {alert_id} acknowledged")
        return alert

    async def _count_active(self, db: AsyncSession) -> int:
        result = await db.execute(
            select(func.count(Alert.id)).where(Alert.is_acknowledged == False)
        )
        return result.scalar() or 0


alert_service = AlertService()
