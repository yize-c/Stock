from __future__ import annotations

import json
from datetime import date, timedelta

import pandas as pd
import pytest

from stock_research.data.errors import AnomalyError, MissingDataError
from stock_research.data.fetchers.tpex import (
    BASE_URL,
    TpexFetcher,
    parse_gregorian_date,
    parse_number,
    parse_par_value,
    parse_roc_date,
)
from stock_research.data.http import JsonClient, RateLimiter
from tests.fakes import FakeResponse, FakeSession, fixture_text


def fetcher(*fixtures: str) -> tuple[TpexFetcher, FakeSession]:
    session = FakeSession([FakeResponse(200, fixture_text(f)) for f in fixtures])
    client = JsonClient("tpex", session, RateLimiter())
    return TpexFetcher(client, max_age=timedelta(hours=12)), session


def test_parse_dates() -> None:
    assert parse_roc_date("1151015") == date(2026, 10, 15)
    assert parse_roc_date("990101") == date(2010, 1, 1)
    assert parse_gregorian_date("20261001") == date(2026, 10, 1)
    for bad in ("115/10/15", "x"):
        with pytest.raises(AnomalyError):
            parse_roc_date(bad)
    with pytest.raises(AnomalyError):
        parse_gregorian_date("2026-10-01")


def test_parse_numbers() -> None:
    assert parse_number(" 1,830.00 ", "close") == 1830.0
    assert parse_number(" ---", "close") is None
    with pytest.raises(AnomalyError):
        parse_number("N/A", "close")


@pytest.mark.parametrize(
    ("text", "value"),
    [
        ("新台幣                 10.0000元", 10.0),
        ("新台幣 2.5000元", 2.5),
        ("新台幣 0.0010元", 0.001),
    ],
)
def test_parse_par_value(text: str, value: float) -> None:
    assert parse_par_value(text) == value


def test_parse_par_value_rejects_unknown_format() -> None:
    with pytest.raises(AnomalyError):
        parse_par_value("10 dollars")


def test_listed_companies() -> None:
    f, session = fetcher("tpex_listed_companies.json")
    df = f.listed_companies()
    assert session.calls[0]["url"] == f"{BASE_URL}/mopsfin_t187ap03_O"
    row = df.set_index("code").loc["6488"]
    assert row["name"] == "環球晶"
    assert row["industry_code"] == "24"
    assert row["market"] == "TPEX"
    assert isinstance(row["listing_date"], date)
    assert row["par_value"] == 10.0


def test_daily_quotes_and_no_trade_rows() -> None:
    f, _ = fetcher("tpex_daily_close_quotes.json")
    df = f.daily_quotes().set_index("code")
    assert df.loc["8299", "close"] == 1830.0
    assert df.loc["8299", "volume"] == 5726874
    assert df.loc["8299", "date"] == date(2026, 10, 15)
    assert not df.loc["8299", "no_trade"]
    # Real no-trade row: every price is "---" and volume is 0.
    assert pd.isna(df.loc["020001", "close"]) and df.loc["020001", "no_trade"]


def test_ex_rights_today() -> None:
    f, _ = fetcher("tpex_exright_daily.json")
    df = f.ex_rights_today().set_index("code")
    assert df.loc["6548", "reference_price"] == 82.40
    assert df.loc["6548", "close_before"] == 82.90
    assert df.loc["6548", "kind"] == "除息"


def test_index_and_total_return_index() -> None:
    f, _ = fetcher("tpex_index.json", "tpex_reward_index.json")
    idx = f.index_month()
    assert idx["date"].iloc[0] == date(2026, 10, 1) and idx["close"].iloc[-1] == 396.90
    tr = f.total_return_index_month()
    assert tr["total_return_index"].iloc[-1] == 738.21
    assert list(tr["date"]) == list(idx["date"])


def test_empty_response_raises() -> None:
    session = FakeSession([FakeResponse(200, "[]")])
    f = TpexFetcher(JsonClient("tpex", session, RateLimiter()), max_age=timedelta(hours=1))
    with pytest.raises(MissingDataError):
        f.index_month()


# TPEx's answer on a day without ex-rights events (2026-12-08): a single row whose only value is
# a Gregorian date.
NO_DATA_ROW = {
    "Date": "20261208",
    **{
        name: ""
        for name in (
            "SecuritiesCompanyCode",
            "CompanyName",
            "ClosePriceBeforeExRightsDiviend",
            "ExRightsDiviendQuote",
            "StockDividend",
            "CashDividend",
            "ExRightsDiviend",
            "OpeningReferencePrice",
            "StockDivdendThousandShares",
        )
    },
}


def _fetcher_for(body: object) -> TpexFetcher:
    session = FakeSession([FakeResponse(200, json.dumps(body, ensure_ascii=False))])
    return TpexFetcher(JsonClient("tpex", session, RateLimiter()), max_age=timedelta(hours=12))


def test_no_data_row_means_no_ex_rights_events_today() -> None:
    events = _fetcher_for([NO_DATA_ROW]).ex_rights_today()
    assert events.empty and {"date", "code", "kind"} <= set(events.columns)


def test_no_data_row_is_still_missing_data_where_rows_are_required() -> None:
    with pytest.raises(MissingDataError):
        _fetcher_for([NO_DATA_ROW]).daily_quotes()


def test_no_data_row_next_to_real_rows_is_an_anomaly() -> None:
    rows = json.loads(fixture_text("tpex_exright_daily.json"))
    with pytest.raises(AnomalyError, match="no data"):
        _fetcher_for([*rows, NO_DATA_ROW]).ex_rights_today()


def test_an_empty_row_with_a_roc_date_is_not_taken_for_no_data() -> None:
    row = NO_DATA_ROW | {"Date": "1151208"}
    with pytest.raises(AnomalyError):  # an empty value where a number belongs
        _fetcher_for([row]).ex_rights_today()
