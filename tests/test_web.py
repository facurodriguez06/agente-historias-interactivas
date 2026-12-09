"""API web: agente falso inyectado, sin LLM ni red."""

import json

import pytest
from fastapi.testclient import TestClient

import estado_partida as ep
import web
from conftest import escribir_capitulo
from test_servicio_partida import AgenteFalso


@pytest.fixture
def cliente(monkeypatch):
    agente = AgenteFalso(escribe=True)
    monkeypatch.setattr(web, "_agente", agente)
    monkeypatch.setattr(web, "CARPETA_PDF", ep.CARPETA_PARTIDAS.parent / "pdf")
    web.sesiones.clear()
    return TestClient(web.app, base_url="http://localhost")


def eventos(respuesta):
    salida = []
    for bloque in respuesta.text.strip().split("\n\n"):
        tipo, dato = bloque.split("\n")
        salida.append((tipo[len("event: "):], json.loads(dato[len("data: "):])))
    return salida


def sesion_nueva(cliente, **datos):
    return cliente.post("/api/sesiones", json=datos).json()


def test_sesion_nueva_trae_el_saludo_del_proyecto(cliente):
    datos = sesion_nueva(cliente)
    assert datos["id_partida"] == "" and datos["saludo"].startswith("¡Hola! Soy tu asistente")
    assert cliente.get(f"/api/sesiones/{datos['sid']}/partida").json() is None


def test_nueva_partida_stream_y_estado_del_libro(cliente):
    sid = sesion_nueva(cliente)["sid"]
    r = cliente.post(f"/api/sesiones/{sid}/mensajes", json={"mensaje": "/nueva"})
    assert [t for t, _ in eventos(r)] == ["respuesta", "sesion", "fin"]
    assert eventos(r)[-1][1]["capitulo_nuevo"] is True
    libro = cliente.get(f"/api/sesiones/{sid}/partida").json()
    assert libro["opciones_pendientes"] and libro["capitulos"][0]["opciones"] == ["A", "B", "C"]
    assert not libro["pdf"]


def test_ayuda_responde_sin_agente(cliente, monkeypatch):
    monkeypatch.setattr(web, "_agente", None)
    sid = sesion_nueva(cliente)["sid"]
    r = cliente.post(f"/api/sesiones/{sid}/mensajes", json={"mensaje": "/ayuda"})
    assert eventos(r)[0][0] == "respuesta"


def test_abrir_partida_existente_y_partida_inexistente(cliente):
    id_partida = ep.crear_partida()
    assert sesion_nueva(cliente, id_partida=id_partida)["id_partida"] == id_partida
    assert cliente.post("/api/sesiones", json={"id_partida": "0" * 32}).status_code == 404
    assert cliente.post("/api/sesiones", json={"id_partida": "../../etc"}).status_code == 404


def test_listado_de_partidas(cliente):
    id_partida = ep.crear_partida()
    assert [p["id_partida"] for p in cliente.get("/api/partidas").json()] == [id_partida]


def test_validaciones_de_entrada(cliente):
    sid = sesion_nueva(cliente)["sid"]
    assert cliente.post(f"/api/sesiones/{sid}/mensajes", json={"mensaje": ""}).status_code == 422
    assert cliente.post(f"/api/sesiones/{sid}/mensajes", json={"mensaje": "x" * 2001}).status_code == 422
    assert cliente.post("/api/sesiones/nope/mensajes", json={"mensaje": "hola"}).status_code == 404


def test_una_sesion_ocupada_rechaza_otro_turno(cliente):
    sid = sesion_nueva(cliente)["sid"]
    web.sesiones[sid].ocupada = True
    assert cliente.post(f"/api/sesiones/{sid}/mensajes", json={"mensaje": "hola"}).status_code == 409


def test_reintento_solo_si_falta_el_capitulo(cliente):
    id_partida = ep.crear_partida()
    sid = sesion_nueva(cliente, id_partida=id_partida)["sid"]
    assert cliente.post(f"/api/sesiones/{sid}/reintento").status_code == 409
    escribir_capitulo(id_partida)
    ep.registrar_decision(id_partida, 1)
    r = cliente.post(f"/api/sesiones/{sid}/reintento")
    assert eventos(r)[-1][1]["capitulo_nuevo"] is True


def test_pdf_solo_de_partidas_terminadas_y_sin_rutas_raras(cliente, tmp_path):
    assert cliente.get("/api/partidas/no_valido%2f..%2fetc%2fpasswd/pdf").status_code == 404
    id_partida = ep.crear_partida()
    assert cliente.get(f"/api/partidas/{id_partida}/pdf").status_code == 404


def test_host_ajeno_rechazado(cliente):
    r = cliente.get("/api/partidas", headers={"host": "evil.example"})
    assert r.status_code == 400


def test_cada_capitulo_trae_lo_juntado_hasta_ahi(cliente):
    id_partida = ep.crear_partida()
    escribir_capitulo(id_partida)
    ep.registrar_decision(id_partida, 2, objetos_recogidos=["Llave oxidada"], pistas_descubiertas=["huella"])
    escribir_capitulo(id_partida)
    sid = sesion_nueva(cliente, id_partida=id_partida)["sid"]
    uno, dos = cliente.get(f"/api/sesiones/{sid}/partida").json()["capitulos"]
    assert (uno["inventario"], uno["pistas"], uno["elegiste"]) == ([], [], None)
    assert (dos["inventario"], dos["pistas"], dos["elegiste"]) == (["Llave oxidada"], ["huella"], "B")


def test_renombrar_partida(cliente):
    id_partida = ep.crear_partida()
    r = cliente.patch(f"/api/partidas/{id_partida}", json={"nombre": "  Mi misterio "})
    assert r.json() == {"nombre": "Mi misterio"}
    assert cliente.get("/api/partidas").json()[0]["titulo"] == "Mi misterio"
    for nombre in ["", "   ", "x" * 61]:
        assert cliente.patch(f"/api/partidas/{id_partida}", json={"nombre": nombre}).status_code == 422
    assert cliente.patch("/api/partidas/" + "0" * 32, json={"nombre": "a"}).status_code == 404
    assert cliente.patch("/api/partidas/no_valido", json={"nombre": "a"}).status_code == 404


def test_eliminar_partida(cliente):
    id_partida = ep.crear_partida()
    sid = sesion_nueva(cliente, id_partida=id_partida)["sid"]
    web.sesiones[sid].ocupada = True
    assert cliente.delete(f"/api/partidas/{id_partida}").status_code == 409
    web.sesiones[sid].ocupada = False
    assert cliente.delete(f"/api/partidas/{id_partida}").status_code == 204
    assert cliente.get("/api/partidas").json() == []
    assert cliente.delete(f"/api/partidas/{id_partida}").status_code == 404
    assert cliente.delete("/api/partidas/no_valido").status_code == 404


def test_los_estaticos_se_revalidan(cliente):
    assert cliente.get("/app.js").headers["cache-control"] == "no-cache"
