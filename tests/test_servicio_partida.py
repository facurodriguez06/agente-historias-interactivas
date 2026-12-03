"""Servicio compartido por Streamlit y la API: agente falso, sin LLM ni red."""

from langchain_core.messages import AIMessage

import comandos_chat
import estado_partida as ep
import servicio_partida as sp
from conftest import escribir_capitulo


class AgenteFalso:
    """Emite un texto; si `escribe`, además guarda el capítulo siguiente como la tool real."""

    def __init__(self, texto="Hola", escribe=False):
        self.texto, self.escribe, self.mensajes = texto, escribe, []

    def stream(self, entrada, config, context=None, stream_mode=None):
        self.mensajes.append(entrada["messages"][0]["content"])
        if self.escribe:
            escribir_capitulo(context.id_partida)
        yield {"modelo": {"messages": [AIMessage(content=self.texto)]}}


def correr(agente, sesion, mensaje):
    return list(sp.procesar_mensaje(agente, sesion, mensaje))


def tipos(eventos):
    return [t for t, _ in eventos]


def test_ayuda_no_llama_al_agente():
    agente = AgenteFalso()
    eventos = correr(agente, sp.Sesion(), "/ayuda")
    assert eventos == [("respuesta", comandos_chat.texto_ayuda())]
    assert agente.mensajes == []


def test_nueva_crea_partida_y_arranca_el_capitulo_1():
    agente, sesion = AgenteFalso(escribe=True), sp.Sesion()
    eventos = correr(agente, sesion, "/nueva")
    assert tipos(eventos) == ["respuesta", "sesion", "fin"]
    assert sesion.id_partida and agente.mensajes == [sp.INSTRUCCION_CAPITULO_1]
    turno = eventos[-1][1]
    assert turno.capitulo_nuevo and turno.respuesta.startswith("**Capítulo 1: Título 1**")


def test_empeza_con_partida_vacia_reutiliza_la_partida():
    id_partida = ep.crear_partida()
    sesion = sp.Sesion(id_partida=id_partida)
    correr(AgenteFalso(escribe=True), sesion, "empezá")
    assert sesion.id_partida == id_partida
    assert len(ep.consultar_estado(id_partida)["capitulos"]) == 1


def test_mensaje_comun_va_al_agente_y_no_hay_capitulo_nuevo():
    eventos = correr(AgenteFalso("Respuesta"), sp.Sesion(), "qué pistas tengo")
    turno = eventos[-1][1]
    assert turno.respuesta == "Respuesta" and not turno.capitulo_nuevo


def test_error_del_agente_vuelve_como_respuesta():
    class Roto:
        def stream(self, *a, **k):
            raise RuntimeError("boom")
            yield

    turno = correr(Roto(), sp.Sesion(), "hola")[-1][1]
    assert "RuntimeError: boom" in turno.respuesta


def test_partidas_lista_otras_y_elegir_abre_la_partida():
    otra, actual = ep.crear_partida(), ep.crear_partida()
    sesion = sp.Sesion(id_partida=actual)
    eventos = correr(AgenteFalso(), sesion, "/partidas")
    assert [p["id_partida"] for p in eventos[-1][1]] == [otra]
    eventos = correr(AgenteFalso(), sesion, "1")
    assert eventos == [("sesion", otra)] and sesion.id_partida == otra
    assert sesion.listado_pendiente is None


def test_elegir_4_continua_y_un_numero_invalido_pide_elegir_de_nuevo():
    sesion = sp.Sesion(id_partida=ep.crear_partida())
    correr(AgenteFalso(), sesion, "/partidas")
    assert "No hay decisiones" not in correr(AgenteFalso(), sesion, "7")[0][1]
    assert "Volvemos" in correr(AgenteFalso(), sesion, "4")[0][1]


def test_cambio_valido_exige_partida_existente_y_retomable():
    viva = ep.crear_partida()
    assert sp.cambio_valido({"accion": "nueva", "id_partida": viva})
    assert sp.cambio_valido({"accion": "retomar", "id_partida": viva})
    assert not sp.cambio_valido({"accion": "nueva", "id_partida": "0" * 32})


def test_opciones_pendientes_y_capitulo_faltante():
    id_partida = ep.crear_partida()
    escribir_capitulo(id_partida)
    assert sp.hay_opciones_pendientes(ep.consultar_estado(id_partida))
    ep.registrar_decision(id_partida, 1)
    estado = ep.consultar_estado(id_partida)
    assert sp.falta_el_capitulo_siguiente(estado) and not sp.hay_opciones_pendientes(estado)


def test_reconstruir_historial_intercala_decisiones():
    id_partida = ep.crear_partida()
    escribir_capitulo(id_partida)
    ep.registrar_decision(id_partida, 2)
    historial, _ = sp.reconstruir_historial(ep.consultar_estado(id_partida))
    assert [rol for rol, *_ in historial] == ["assistant", "user"] and historial[1][1] == "2"
