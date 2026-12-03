"""Emit one crowding alert per continuous region occupancy episode."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from fazenda_cv.areas import MonitoringArea
from fazenda_cv.integration_events import EventType, IntegrationEvent


@dataclass(frozen=True, slots=True)
class CrowdingRule:
    threshold: int
    duration_ms: int
    max_gap_ms: int

    def __post_init__(self) -> None:
        if any(
            type(value) is not int or value <= 0
            for value in (self.threshold, self.duration_ms, self.max_gap_ms)
        ):
            raise ValueError("threshold, duration_ms e max_gap_ms devem ser inteiros positivos")


def load_crowding_rules(path: Path, area: MonitoringArea) -> dict[str, CrowdingRule]:
    document = json.loads(path.read_text())
    if not isinstance(document, dict) or set(document) != {"source_id", "regions"}:
        raise ValueError("Configuração exige source_id e regions")
    if document["source_id"] != area.source_id:
        raise ValueError("A origem da regra difere da configuração de áreas")
    regions = document["regions"]
    if not isinstance(regions, dict) or not regions:
        raise ValueError("Configure pelo menos uma região")
    result = {}
    for region, rule in regions.items():
        if region not in area.regions:
            raise ValueError(f"Região desconhecida: {region}")
        if not isinstance(rule, dict) or set(rule) != {"threshold", "duration_ms", "max_gap_ms"}:
            raise ValueError(f"Regra inválida para a região {region}")
        result[region] = CrowdingRule(**rule)
    return result


@dataclass(slots=True)
class _Episode:
    session_id: str
    time_basis: str
    last_ms: int
    start_ms: int | None = None
    emitted: bool = False


class CrowdingMonitor:
    def __init__(self, source_id: str, rules: dict[str, CrowdingRule]) -> None:
        self.source_id = source_id
        self.rules = dict(rules)
        self._episodes: dict[str, _Episode] = {}

    def update(self, measurement: IntegrationEvent) -> IntegrationEvent | None:
        if (
            measurement.event_type is not EventType.OCCUPANCY
            or measurement.source_id != self.source_id
        ):
            raise ValueError("O monitor exige medição de ocupação da fonte configurada")
        region = measurement.area_id
        if region not in self.rules:
            return None
        count = measurement.data["count"]
        if type(count) is not int or count < 0:
            raise ValueError("A contagem deve ser um inteiro não negativo")
        rule = self.rules[region]
        now = measurement.video_offset_ms
        if now is None:
            now = round(measurement.occurred_at.timestamp() * 1000)
        episode = self._episodes.get(region)
        if (
            episode is None
            or episode.session_id != measurement.session_id
            or episode.time_basis != measurement.time_basis
            or now < episode.last_ms
            or now - episode.last_ms > rule.max_gap_ms
        ):
            episode = _Episode(measurement.session_id, measurement.time_basis, now)
            self._episodes[region] = episode
        episode.last_ms = now
        if count < rule.threshold:
            episode.start_ms = None
            episode.emitted = False
            return None
        if episode.start_ms is None:
            episode.start_ms = now
        elapsed = now - episode.start_ms
        if elapsed < rule.duration_ms or episode.emitted:
            return None
        episode.emitted = True
        return IntegrationEvent(
            EventType.CROWDING,
            self.source_id,
            measurement.session_id,
            measurement.occurred_at,
            measurement.time_basis,
            {"count": count, "threshold": rule.threshold, "duration_ms": elapsed},
            area_id=region,
            video_offset_ms=measurement.video_offset_ms,
        )
