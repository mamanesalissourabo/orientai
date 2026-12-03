"""Outils : taux de change (HTTP simulé) et coût de la vie (dataset)."""

import json
from pathlib import Path

import httpx
import pytest
import respx

from orientai.ai.tools import (
    CostOfLivingDataset,
    ExchangeRateService,
    ToolError,
    normalize_currency,
)

URL = "https://rates.test/{base}"
PAYLOAD = {
    "result": "success",
    "time_last_update_utc": "Wed, 02 Dec 2026 00:00:01 +0000",
    "rates": {"XOF": 61.5, "EUR": 0.093, "MAD": 1.0},
}


@pytest.mark.parametrize(
    ("raw", "expected"),
    [("fcfa", "XOF"), (" dirhams ", "MAD"), ("€", "EUR"), ("usd", "USD"), ("Livre  turque", "TRY")],
)
def test_normalize_currency(raw: str, expected: str) -> None:
    assert normalize_currency(raw) == expected


@respx.mock
async def test_exchange_rate_uses_cache() -> None:
    route = respx.get("https://rates.test/MAD").mock(return_value=httpx.Response(200, json=PAYLOAD))
    async with httpx.AsyncClient() as client:
        service = ExchangeRateService(client, url_template=URL)
        first = await service.get_rate("dirham", "fcfa")
        await service.get_rate("MAD", "EUR")
    assert route.call_count == 1
    assert first.rate == 61.5
    assert "1 000,00 MAD = 61 500,00 XOF" in first.render(1000)
    assert "open.er-api.com" in first.render()


@respx.mock
async def test_exchange_rate_network_error_is_a_tool_error() -> None:
    respx.get("https://rates.test/MAD").mock(side_effect=httpx.ConnectError("boom"))
    async with httpx.AsyncClient() as client:
        with pytest.raises(ToolError, match="Ne devine pas"):
            await ExchangeRateService(client, url_template=URL).get_rate("MAD", "XOF")


@respx.mock
async def test_exchange_rate_unknown_target() -> None:
    respx.get("https://rates.test/MAD").mock(return_value=httpx.Response(200, json=PAYLOAD))
    async with httpx.AsyncClient() as client:
        with pytest.raises(ToolError, match="non couverte"):
            await ExchangeRateService(client, url_template=URL).get_rate("MAD", "ZZZ")


@pytest.fixture
def dataset(tmp_path: Path) -> CostOfLivingDataset:
    entries = [
        {
            "city": "Rabat",
            "country": "Maroc",
            "currency": "MAD",
            "monthly_total": "4 000 – 5 500",
            "breakdown": {"Logement": "1 500 – 2 800"},
            "source": "Numbeo",
            "date": "2025-06",
        },
        {
            "city": "Casablanca",
            "country": "Maroc",
            "currency": "MAD",
            "monthly_total": "4 500 – 6 500",
            "breakdown": {},
            "source": "Numbeo",
            "date": "2025-06",
        },
    ]
    path = tmp_path / "col.json"
    path.write_text(json.dumps(entries), encoding="utf-8")
    return CostOfLivingDataset.from_file(path)


def test_cost_of_living_by_city_then_country(dataset: CostOfLivingDataset) -> None:
    assert [e.city for e in dataset.lookup("rabat")] == ["Rabat"]
    assert len(dataset.lookup("MAROC")) == 2
    assert "ESTIMATION" in dataset.lookup("Rabat")[0].render()


def test_cost_of_living_unknown_place(dataset: CostOfLivingDataset) -> None:
    with pytest.raises(ToolError, match="Disponibles"):
        dataset.lookup("Tokyo")


def test_real_dataset_loads() -> None:
    from orientai.core.config import Settings

    data = CostOfLivingDataset.from_file(Settings().cost_of_living_file)
    assert "Rabat" in data.places
