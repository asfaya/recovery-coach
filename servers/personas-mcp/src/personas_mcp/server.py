"""MCP server: synthetic persona data behind the same tools garmin-mcp exposes.

Run:  PERSONA=getting_sick personas-mcp          (stdio transport)
Env:  PERSONA        persona id (default "steady"); see scenarios.PERSONAS
      PERSONA_TODAY  YYYY-MM-DD the persona's "today" (default: the real today)

Implemented tools (the subset a recovery assessment needs): get_daily_summary, get_sleep,
get_resting_heart_rate, get_hrv, get_stress, get_body_battery, list_activities.
"""

from __future__ import annotations

import json
import os
import re
from collections.abc import Callable
from datetime import date, timedelta
from typing import Annotated, Any

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import Field

from personas_mcp import garmin_shapes as shapes
from personas_mcp.generator import WINDOW_DAYS, generate_day
from personas_mcp.models import DayRecord
from personas_mcp.scenarios import PERSONAS, Persona

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
READ_ONLY = ToolAnnotations(read_only_hint=True)

StartDate = Annotated[
    str | None, Field(description="Fecha inicial YYYY-MM-DD (hora local del usuario). Por defecto: hoy.")
]
EndDate = Annotated[
    str | None, Field(description="Fecha final YYYY-MM-DD, inclusive. Por defecto: igual a start_date.")
]
IncludeTimeseries = Annotated[
    bool,
    Field(
        description="Incluir las series intradía completas. Por defecto false: devuelve solo los resúmenes."
    ),
]


class PersonaData:
    """Generated records for one persona, anchored at `today`, cached per day."""

    def __init__(self, persona: Persona, today: date):
        self.persona = persona
        self.today = today
        self._cache: dict[date, DayRecord | None] = {}

    def day(self, d: date) -> DayRecord | None:
        if d not in self._cache:
            self._cache[d] = generate_day(self.persona, d, self.today)
        return self._cache[d]

    def days(self, start: date, end: date) -> list[DayRecord]:
        return [r for d in each_day(start, end) if (r := self.day(d)) is not None]

    def history(self, d: date, n: int) -> list[DayRecord]:
        return self.days(d - timedelta(days=n - 1), d)


def parse_date(value: str | None, name: str) -> date | None:
    if value is None:
        return None
    if not DATE_RE.match(value):
        raise ToolError(f"{name}: formato YYYY-MM-DD")
    try:
        return date.fromisoformat(value)
    except ValueError as err:
        raise ToolError(f"{name}: fecha inválida ({value})") from err


def date_range(start: str | None, end: str | None, max_days: int, today: date) -> tuple[date, date]:
    s = parse_date(start, "start_date") or parse_date(end, "end_date") or today
    e = parse_date(end, "end_date") or s
    span = (e - s).days + 1
    if span < 1:
        raise ToolError(f"end_date ({e}) es anterior a start_date ({s})")
    if span > max_days:
        raise ToolError(
            f"Rango de {span} días: el máximo para esta herramienta es {max_days}. Partilo en tramos."
        )
    return s, e


def each_day(start: date, end: date) -> list[date]:
    return [start + timedelta(days=i) for i in range((end - start).days + 1)]


def per_day(start: date, end: date, fn: Callable[[date], Any]) -> Any:
    """Same contract as garmin-mcp: one day -> the object; several -> [{date, data} | {date, error}]."""
    out = []
    for d in each_day(start, end):
        try:
            out.append({"date": d.isoformat(), "data": fn(d)})
        except ToolError as err:
            out.append({"date": d.isoformat(), "error": str(err)})
    if len(out) == 1:
        if "error" in out[0]:
            raise ToolError(out[0]["error"])
        return out[0]["data"]
    return out


INSTRUCTIONS = (
    "Datos de salud y actividad del usuario (solo lectura). Las fechas son YYYY-MM-DD en la hora local "
    "del usuario; el sueño de 'anoche' corresponde a la fecha de hoy. Por defecto se omiten las series "
    "intradía; pedilas con include_timeseries solo si hacen falta."
)


def to_text(value: Any) -> str:
    return json.dumps(value, indent=1, ensure_ascii=False)


def build_server(persona: Persona, today: date) -> MCPServer:
    data = PersonaData(persona, today)
    mcp = MCPServer("personas-mcp", instructions=INSTRUCTIONS)

    def require(d: date) -> DayRecord:
        rec = data.day(d)
        if rec is None:
            raise ToolError(f"Sin datos para {d.isoformat()}")
        return rec

    @mcp.tool(annotations=READ_ONLY)
    def get_daily_summary(start_date: StartDate = None, end_date: EndDate = None) -> str:
        """Resumen diario: pasos, calorías, minutos de intensidad, FC en reposo/mín/máx, estrés promedio,
        Body Battery, SpO2, respiración. Máximo 31 días por llamada."""
        s, e = date_range(start_date, end_date, 31, today)

        def one(d: date) -> dict:
            rec = require(d)
            last7 = [r.resting_hr for r in data.history(d, 7)]
            return shapes.daily_summary(rec, last7)

        return to_text(per_day(s, e, one))

    @mcp.tool(annotations=READ_ONLY)
    def get_sleep(
        start_date: StartDate = None, end_date: EndDate = None, include_timeseries: IncludeTimeseries = False
    ) -> str:
        """Datos de sueño por noche: duración total, fases (profundo/ligero/REM/despierto), SpO2 y respiración
        nocturnas. La fecha es el día en que te despertaste: el sueño de 'anoche' es la fecha de hoy. Máximo 31 días."""
        s, e = date_range(start_date, end_date, 31, today)
        return to_text(per_day(s, e, lambda d: shapes.sleep(require(d), include_timeseries)))

    @mcp.tool(annotations=READ_ONLY)
    def get_resting_heart_rate(start_date: StartDate = None, end_date: EndDate = None) -> str:
        """Solo la FC en reposo por día, en una única llamada. Sirve para tendencias de hasta 366 días."""
        s, e = date_range(start_date, end_date, 366, today)
        return to_text(shapes.resting_heart_rate(data.days(s, e), s, e))

    @mcp.tool(annotations=READ_ONLY)
    def get_hrv(
        start_date: StartDate = None, end_date: EndDate = None, include_timeseries: IncludeTimeseries = False
    ) -> str:
        """HRV nocturna: promedio de la noche, promedio semanal, rango basal y estado. Devuelve {} si el
        dispositivo no mide HRV. Máximo 366 días."""
        s, e = date_range(start_date, end_date, 366, today)
        if not persona.has_hrv:
            return to_text({})
        if s == e:
            require(s)  # out-of-window day: same "Sin datos" error as the other tools
        summaries = [
            summary
            for rec in data.days(s, e)
            if (summary := shapes.hrv_summary(rec, data.history(rec.day, 21))) is not None
        ]
        if s == e:
            if not summaries:
                return to_text({})
            return to_text(
                {
                    "userProfilePk": shapes.USER_PK,
                    "hrvSummary": summaries[0],
                    "hrvReadings": shapes.series(90, include_timeseries),
                }
            )
        return to_text({"userProfilePk": shapes.USER_PK, "hrvSummaries": summaries})

    @mcp.tool(annotations=READ_ONLY)
    def get_stress(
        start_date: StartDate = None, end_date: EndDate = None, include_timeseries: IncludeTimeseries = False
    ) -> str:
        """Estrés diario: promedio y máximo; con include_timeseries, los valores intradía. Máximo 31 días."""
        s, e = date_range(start_date, end_date, 31, today)
        return to_text(per_day(s, e, lambda d: shapes.stress(require(d), include_timeseries)))

    @mcp.tool(annotations=READ_ONLY)
    def get_body_battery(
        start_date: StartDate = None, end_date: EndDate = None, include_timeseries: IncludeTimeseries = False
    ) -> str:
        """Body Battery por día: carga, descarga y puntos clave del día. Máximo 31 días."""
        s, e = date_range(start_date, end_date, 31, today)
        return to_text(
            [shapes.body_battery(rec, data.day(rec.day - timedelta(days=1))) for rec in data.days(s, e)]
        )

    @mcp.tool(annotations=READ_ONLY)
    def list_activities(
        start_date: Annotated[
            str | None, Field(description="Fecha inicial YYYY-MM-DD. Si se omite, las más recientes.")
        ] = None,
        end_date: Annotated[str | None, Field(description="Fecha final YYYY-MM-DD, inclusive.")] = None,
        activity_type: Annotated[
            str | None, Field(description="Filtro por tipo: running, cycling, strength_training, etc.")
        ] = None,
        limit: Annotated[
            int, Field(ge=1, le=100, description="Máximo de actividades (por defecto 20).")
        ] = 20,
    ) -> str:
        """Actividades registradas en un rango de fechas, con un resumen de cada una. Más recientes primero."""
        s = parse_date(start_date, "start_date") or today - timedelta(days=WINDOW_DAYS - 1)
        e = parse_date(end_date, "end_date") or today
        acts = [a for rec in data.days(s, e) for a in rec.activities]
        if activity_type:
            acts = [a for a in acts if activity_type in a.type_key]
        acts.sort(key=lambda a: a.start_local, reverse=True)
        return to_text([shapes.activity(a) for a in acts[:limit]])

    return mcp


def main() -> None:
    persona_id = os.environ.get("PERSONA", "steady")
    if persona_id not in PERSONAS:
        raise SystemExit(f"Unknown PERSONA {persona_id!r}. Options: {', '.join(PERSONAS)}")
    today_env = os.environ.get("PERSONA_TODAY")
    today = date.fromisoformat(today_env) if today_env else date.today()
    build_server(PERSONAS[persona_id], today).run()


if __name__ == "__main__":
    main()
