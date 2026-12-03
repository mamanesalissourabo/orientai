"""Taux de change en direct (API publique sans clé), avec cache TTL.

Le taux est un FAIT daté (date de mise à jour de l'API), pas une estimation.
"""

import asyncio
import time

import httpx
from pydantic import BaseModel

from orientai.ai.tools.base import ToolError

# Saisie humaine -> code ISO 4217.
CURRENCY_ALIASES = {
    "FCFA": "XOF",
    "CFA": "XOF",
    "FRANC CFA": "XOF",
    "FRANCS CFA": "XOF",
    "DH": "MAD",
    "DHS": "MAD",
    "DIRHAM": "MAD",
    "DIRHAMS": "MAD",
    "EURO": "EUR",
    "EUROS": "EUR",
    "€": "EUR",
    "DOLLAR": "USD",
    "DOLLARS": "USD",
    "$": "USD",
    "LIVRE TURQUE": "TRY",
    "LIVRES TURQUES": "TRY",
    "YUAN": "CNY",
    "RMB": "CNY",
}
DEFAULT_BASKET = ("EUR", "USD", "MAD", "TRY", "CNY", "XOF")
SOURCE = "open.er-api.com"


def _fr(value: float, decimals: int = 2) -> str:
    """Format français : 61 500,00."""
    return f"{value:,.{decimals}f}".replace(",", " ").replace(".", ",")


def normalize_currency(code: str) -> str:
    cleaned = " ".join(code.strip().upper().split())
    return CURRENCY_ALIASES.get(cleaned, cleaned)


class ExchangeRate(BaseModel):
    base: str
    target: str
    rate: float
    updated_at: str
    source: str = SOURCE

    def convert(self, amount: float) -> float:
        return amount * self.rate

    def render(self, amount: float | None = None) -> str:
        line = f"1 {self.base} = {_fr(self.rate, 4)} {self.target}"
        if amount is not None:
            line = f"{_fr(amount)} {self.base} = {_fr(self.convert(amount))} {self.target} ({line})"
        return f"Taux de change (source : {self.source}, mise à jour {self.updated_at}) : {line}"


class ExchangeRateService:
    def __init__(
        self, client: httpx.AsyncClient, *, url_template: str, cache_seconds: int = 3600
    ) -> None:
        self._client = client
        self._url = url_template
        self._ttl = cache_seconds
        self._cache: dict[str, tuple[float, dict[str, object]]] = {}
        self._lock = asyncio.Lock()

    async def _rates(self, base: str) -> dict[str, object]:
        async with self._lock:
            cached = self._cache.get(base)
            if cached and time.monotonic() - cached[0] < self._ttl:
                return cached[1]
        try:
            response = await self._client.get(self._url.format(base=base), timeout=10.0)
            response.raise_for_status()
            payload: dict[str, object] = response.json()
        except httpx.HTTPError as exc:
            raise ToolError(
                f"Taux de change indisponible pour le moment ({type(exc).__name__}). "
                "Ne devine pas de taux."
            ) from exc
        if payload.get("result") != "success":
            raise ToolError(f"Monnaie « {base} » non reconnue (ex. XOF, MAD, EUR, USD).")
        async with self._lock:
            self._cache[base] = (time.monotonic(), payload)
        return payload

    async def get_rate(self, base: str, target: str) -> ExchangeRate:
        base_code, target_code = normalize_currency(base), normalize_currency(target)
        if not base_code or not target_code:
            raise ToolError("Précise les deux monnaies (ex. MAD vers XOF).")
        payload = await self._rates(base_code)
        rates = payload.get("rates")
        rate = rates.get(target_code) if isinstance(rates, dict) else None
        if rate is None:
            raise ToolError(f"Monnaie « {target} » non couverte (code ISO 4217 attendu).")
        return ExchangeRate(
            base=base_code,
            target=target_code,
            rate=float(rate),
            updated_at=str(payload.get("time_last_update_utc", "date inconnue")),
        )
