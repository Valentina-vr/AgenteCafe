"""Consistencia de los datos de la tienda (sección 4.6 de la spec)."""
import json
import re

from backend import config

CATEGORIAS = {"cafe_grano", "cafe_molido", "accesorios", "kits"}
SECCIONES_FICHA = ["## Origen", "## Notas de sabor", "## Molienda recomendada", "## Cómo prepararlo"]


def _catalogo():
    return json.loads(config.CATALOGO_PATH.read_text(encoding="utf-8"))


def _tarifas():
    return json.loads(config.TARIFAS_PATH.read_text(encoding="utf-8"))


def test_catalogo_ids_unicos_y_formato():
    cat = _catalogo()
    ids = [p["id"] for p in cat]
    assert 25 <= len(cat) <= 30
    assert len(ids) == len(set(ids))
    assert all(re.fullmatch(r"P\d{3}", i) for i in ids)


def test_catalogo_precios_y_categorias():
    for p in _catalogo():
        assert isinstance(p["precio_cop"], int) and not isinstance(p["precio_cop"], bool)
        assert p["precio_cop"] > 0
        assert p["categoria"] in CATEGORIAS
        assert isinstance(p["disponible"], bool)
    assert sum(not p["disponible"] for p in _catalogo()) >= 2


def test_anclas():
    p012 = next(p for p in _catalogo() if p["id"] == "P012")
    assert p012["nombre"] == "Café Molido Montaña 500 g"
    assert p012["precio_cop"] == 38000 and p012["disponible"]
    t = _tarifas()
    assert t["envio_gratis_desde_cop"] == 150000
    med = next(c for c in t["ciudades"] if c["ciudad"] == "Medellín")
    assert med["costo_cop"] == 8000 and med["dias_habiles"] == "1-2"
    assert 8 <= len(t["ciudades"]) <= 10


def test_fichas_apuntan_a_ids_existentes():
    nombres = {p["id"]: p["nombre"] for p in _catalogo()}
    fichas = sorted(config.PRODUCTOS_DIR.glob("*.md"))
    assert len(fichas) == 15
    for f in fichas:
        texto = f.read_text(encoding="utf-8")
        pid = re.match(r"id: (P\d{3})", texto).group(1)
        assert pid in nombres, f"{f.name} apunta a {pid}, que no está en el catálogo"
        assert f.stem == pid.lower()
        assert f"# {nombres[pid]}\n" in texto, f"{f.name}: el título no coincide con el catálogo"
        for s in SECCIONES_FICHA:
            assert s in texto, f"{f.name}: falta la sección {s}"
        assert 150 <= len(texto.split()) <= 250


def test_ciudades_iguales_en_politicas_y_tarifas():
    politicas = (config.DATA_DIR / "politicas.md").read_text(encoding="utf-8")
    faq = (config.DATA_DIR / "faq.md").read_text(encoding="utf-8")
    for c in _tarifas()["ciudades"]:
        assert c["ciudad"] in politicas
        assert c["ciudad"] in faq
        assert f"{c['ciudad']}: ${c['costo_cop']:,}".replace(",", ".") in politicas


def test_faq_tiene_15_preguntas():
    faq = (config.DATA_DIR / "faq.md").read_text(encoding="utf-8")
    assert len(re.findall(r"^### ¿.+\?$", faq, flags=re.M)) == 15
