from etl.sources import _decimalize

def test_decimalize_rounding():
    assert str(_decimalize(123.456789)) == "123.456789"
    assert str(_decimalize(1.0)) == "1"
    assert _decimalize(None) is None
