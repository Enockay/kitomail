from app.core.errors import describe_json_error


def check(raw: str) -> tuple[str, dict]:
    out = describe_json_error(raw.encode())
    assert out is not None
    return out


def test_valid_json_is_left_alone():
    assert describe_json_error(b'{"a": 1}') is None


def test_missing_opening_quote_on_a_value():
    msg, d = check('{\n    "from": <info@shop.co.ke>",\n    "to": ["a@b.com"]\n}')
    assert (d["line"], d["column"]) == (2, 13)
    assert "double quotes" in msg and d["near"].startswith('"from": <info')


def test_single_quotes():
    _, d = check("{'from': 'a@b.com'}")
    assert "single quotes" in d["hint"]


def test_trailing_comma():
    _, d = check('{"to": ["a@b.com"],\n}')
    assert "trailing comma" in d["hint"]


def test_curly_quotes():
    _, d = check('{“from”: “a@b.com”}')
    assert "curly quotes" in d["hint"]


def test_missing_comma():
    _, d = check('{"from": "a@b.com" "to": ["x@y.com"]}')
    assert "comma is missing" in d["hint"]


def test_unterminated_string():
    _, d = check('{"from": "a@b.com}')
    assert "closing double quote" in d["hint"]


def test_raw_line_break_in_text():
    _, d = check('{"html": "<p>hi\nthere</p>"}')
    assert "line break" in d["hint"]
