"""Red de seguridad de app.py: corre la app real con un agente falso (sin LLM ni red)."""

import pytest
from langchain_core.messages import AIMessage

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest

import agente
import comandos_chat
import estado_partida as ep


class AgenteFalso:
    """Imita agent.stream: emite una respuesta de texto sin tocar ninguna tool."""

    def stream(self, entrada, config, context=None, stream_mode=None):
        yield {"modelo": {"messages": [AIMessage(content="Respuesta falsa")]}}


@pytest.fixture
def app(monkeypatch):
    monkeypatch.setattr(agente, "crear_agente", lambda: AgenteFalso())
    return AppTest.from_file("../app.py", default_timeout=30).run()


def textos(app):
    return [m.value for m in app.markdown]


def test_arranca_con_el_saludo_inicial(app):
    assert not app.exception
    assert any(comandos_chat.saludo_inicial() in t for t in textos(app))


def test_ayuda_se_resuelve_sin_llamar_al_agente(app):
    app.chat_input[0].set_value("/ayuda").run()
    assert not app.exception
    assert any(comandos_chat.texto_ayuda() in t for t in textos(app))


def test_mensaje_comun_llega_al_agente(app):
    app.chat_input[0].set_value("hola").run()
    assert not app.exception
    assert any("Respuesta falsa" in t for t in textos(app))


def test_opciones_pendientes_se_dibujan_como_botones(app):
    id_partida = ep.crear_partida()
    ep.guardar_capitulo(id_partida, "Título 1", "Texto.", ["A", "B", "C"])
    app.session_state["id_partida"] = id_partida
    app.run()
    assert not app.exception
    assert [b.label for b in app.button if b.label[:2] in ("1.", "2.", "3.")] == [
        "1. A",
        "2. B",
        "3. C",
    ]
