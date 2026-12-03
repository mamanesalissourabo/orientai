"""Outils de données fraîches appelés par l'agent (taux de change, coût de la vie)."""

from orientai.ai.tools.base import ToolError, ToolResult
from orientai.ai.tools.cost_of_living import CostOfLiving, CostOfLivingDataset
from orientai.ai.tools.exchange_rate import ExchangeRate, ExchangeRateService, normalize_currency

__all__ = [
    "CostOfLiving",
    "CostOfLivingDataset",
    "ExchangeRate",
    "ExchangeRateService",
    "ToolError",
    "ToolResult",
    "normalize_currency",
]
