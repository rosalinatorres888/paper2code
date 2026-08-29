import pytest

from app.arxiv import ArxivError, parse_arxiv_id


@pytest.mark.parametrize("value,expected", [
    ("1706.03762", "1706.03762"),
    ("https://arxiv.org/abs/1706.03762", "1706.03762"),
    ("https://arxiv.org/abs/1706.03762v5", "1706.03762"),
    ("https://arxiv.org/pdf/2005.14165v4", "2005.14165"),
    ("arXiv:1412.6980", "1412.6980"),
    ("  1412.6980v9  ", "1412.6980"),
    ("cs/0112017", "cs/0112017"),
])
def test_parses_every_id_form(value, expected):
    assert parse_arxiv_id(value) == expected


@pytest.mark.parametrize("value", ["", "   ", "not a paper", "https://example.com/x"])
def test_rejects_non_arxiv_input(value):
    with pytest.raises(ArxivError):
        parse_arxiv_id(value)


def test_error_names_the_offending_value():
    with pytest.raises(ArxivError, match="banana"):
        parse_arxiv_id("banana")
