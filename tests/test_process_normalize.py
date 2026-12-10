from app.engine.process.normalize import normalize_material, normalize_standard


def test_material_aliases():
    assert normalize_material("ASTM A216 WCB") == "WCB"
    assert normalize_material("A182 F91") == "F91"
    assert normalize_material("A276 410") == "410/13Cr"
    assert normalize_material("13Cr") == "410/13Cr"


def test_standard_aliases():
    assert normalize_standard("API 598") == "GB/T 13927"
    assert normalize_standard("GB/T 13927") == "GB/T 13927"
    assert normalize_standard("unknown") == "unknown"
