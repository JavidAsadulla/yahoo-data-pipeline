from etl.sources import decimalize
assert str(decimalize(1.23456789)) == '1.234568'
