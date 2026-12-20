from datetime import date, timedelta

import pytest

from nbp_pipeline import extract


def test_date_chunks_cover_range_without_gaps_or_overlaps():
    start, end = date(2002, 1, 2), date(2026, 12, 20)
    chunks = list(extract.date_chunks(start, end))

    assert chunks[0][0] == start
    assert chunks[-1][1] == end
    for (_, prev_end), (next_start, _) in zip(chunks, chunks[1:]):
        assert next_start == prev_end + timedelta(days=1)
    assert all((b - a).days + 1 <= 93 for a, b in chunks)


def test_date_chunks_single_day():
    assert list(extract.date_chunks(date(2024, 1, 2), date(2024, 1, 2))) == [(date(2024, 1, 2), date(2024, 1, 2))]


class FakeResponse:
    def __init__(self, status, payload=None):
        self.status_code, self._payload = status, payload

    def json(self):
        return self._payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


class FakeSession:
    def __init__(self, responses):
        self.responses, self.urls = list(responses), []

    def get(self, url, timeout):
        self.urls.append(url)
        return self.responses.pop(0)


def test_404_means_no_data_not_error():
    session = FakeSession([FakeResponse(404)])
    assert extract.fetch_fx_tables(date(2024, 1, 6), date(2024, 1, 7), session) == []


def test_other_http_errors_are_raised():
    session = FakeSession([FakeResponse(400)])
    with pytest.raises(RuntimeError):
        extract.fetch_gold_prices(date(2024, 1, 1), date(2024, 1, 5), session)


def test_long_range_is_split_into_several_requests():
    session = FakeSession([FakeResponse(200, [{"x": 1}]), FakeResponse(200, [{"x": 2}])])
    result = extract.fetch_gold_prices(date(2024, 1, 1), date(2024, 4, 30), session)

    assert result == [{"x": 1}, {"x": 2}]
    assert session.urls[0].endswith("/cenyzlota/2024-01-01/2024-04-02/?format=json")
    assert session.urls[1].endswith("/cenyzlota/2024-04-03/2024-04-30/?format=json")
