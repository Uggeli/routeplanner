from geo import haversine

def test_zero_distance():
    assert haversine(60.45, 22.26, 60.45, 22.26) == 0.0

def test_one_degree_lon_at_equator():
    # ~111.3 km per degree of longitude at the equator
    d = haversine(0.0, 0.0, 0.0, 1.0)
    assert 110_000 < d < 112_000

def test_symmetry():
    a = haversine(60.45, 22.26, 60.47, 22.30)
    b = haversine(60.47, 22.30, 60.45, 22.26)
    assert abs(a - b) < 1e-6
