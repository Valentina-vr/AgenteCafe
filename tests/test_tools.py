"""Pruebas de cotizar_pedido (sin red)."""
from backend.tools import cotizar_pedido


def test_ancla_p012_medellin():
    r = cotizar_pedido([{"id": "P012", "qty": 2}], "Medellín")
    assert r["city"] == "Medellín"
    assert r["subtotal_cop"] == 76000
    assert r["shipping_cop"] == 8000
    assert r["total_cop"] == 84000
    assert r["items"] == [{"id": "P012", "name": "Café Molido Montaña 500 g", "qty": 2, "price_cop": 38000}]


def test_ciudad_sin_tilde_y_minusculas():
    r = cotizar_pedido([{"id": "P012", "qty": 1}], "medellin")
    assert r["city"] == "Medellín"
    assert r["shipping_cop"] == 8000


def test_envio_gratis_desde_umbral():
    r = cotizar_pedido([{"id": "P012", "qty": 4}], "Bogotá")  # 152.000
    assert r["subtotal_cop"] == 152000
    assert r["shipping_cop"] == 0
    assert r["total_cop"] == 152000


def test_varios_productos():
    r = cotizar_pedido([{"id": "P012", "qty": 1}, {"id": "P020", "qty": 2}], "Cali")
    assert r["subtotal_cop"] == 38000 + 2 * 18000
    assert r["total_cop"] == r["subtotal_cop"] + 14000


def test_producto_inexistente():
    assert cotizar_pedido([{"id": "P999", "qty": 1}], "Medellín") == {"error": "producto_no_existe", "id": "P999"}


def test_producto_no_disponible():
    assert cotizar_pedido([{"id": "P008", "qty": 1}], "Medellín") == {"error": "producto_no_disponible", "id": "P008"}


def test_cantidad_invalida():
    for qty in (0, -3, 51, 1.5, "2"):
        assert cotizar_pedido([{"id": "P012", "qty": qty}], "Medellín") == {"error": "cantidad_invalida"}


def test_ciudad_no_cubierta():
    r = cotizar_pedido([{"id": "P012", "qty": 1}], "Leticia")
    assert r["error"] == "ciudad_no_cubierta"
    assert "Medellín" in r["ciudades_disponibles"]
    assert len(r["ciudades_disponibles"]) == 10


def test_items_vacios():
    assert "error" in cotizar_pedido([], "Medellín")
