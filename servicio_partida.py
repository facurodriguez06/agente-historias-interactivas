"""Lógica de partidas y turnos del agente, sin Streamlit.

La comparten app.py (Streamlit) y web.py (API): una sola copia de las reglas.
`sesion` es cualquier objeto con id_chat, id_partida, imagenes_mostradas y
listado_pendiente; st.session_state y `Sesion` cumplen eso.
"""

import uuid
from dataclasses import dataclass, field

from langchain_core.messages import AIMessage

import comandos_chat
import estado_partida
from estado_partida import TOTAL_CAPITULOS, consultar_estado, crear_partida, url_de_imagen
from herramientas import ContextoPartida
from imagenes import URL_UNSPLASH, con_utm
from pasos_agente import capitulo_de_respaldo, cambio_de_sesion, pasos_de_mensaje

INSTRUCCION_CAPITULO_1 = (
    "The application already created the game session and set it as the "
    "active game. Begin chapter 1 now following the mandatory workflow."
)
INSTRUCCION_REINTENTO = (
    "Continuá la historia desde el estado guardado. "
    "La última decisión YA fue registrada en el JSON. "
    "NO vuelvas a llamar registrar_decision. "
    "Primero consultá el estado de la partida. "
    "Después consultá el contexto narrativo necesario "
    "y generá el próximo capítulo usando guardar_capitulo. "
    "No repitas capítulos anteriores. "
    "Si es el capítulo 5, generá también la imagen y el PDF."
)
PEDIDOS_DE_INICIO = {
    "empeza",
    "empezá",
    "arranca",
    "arrancá",
    "comenza",
    "comenzá",
    "juguemos",
    "jugemos",
    "quiero jugar",
    "quiero empezar",
    "empeza la historia",
    "empezá la historia",
}


@dataclass
class Sesion:
    """Un chat de la API web: el hilo del agente y la partida que tiene abierta."""

    id_chat: str = field(default_factory=lambda: uuid.uuid4().hex)
    id_partida: str = ""
    imagenes_mostradas: set = field(default_factory=set)
    listado_pendiente: list | None = None
    ocupada: bool = False


@dataclass
class Turno:
    respuesta: str
    pasos: list
    imagenes: list
    cambio: dict | None
    capitulo_nuevo: bool


# Lectura de partidas


def leer_partida(id_partida):
    """Lee un JSON sin interrumpir la app si no existe o es inválido."""
    if not id_partida:
        return None
    try:
        return consultar_estado(id_partida)
    except (ValueError, OSError):
        return None


def partidas_guardadas():
    carpeta = estado_partida.CARPETA_PARTIDAS
    if not carpeta.exists():
        return []
    archivos = sorted(carpeta.glob("*.json"), key=lambda r: r.stat().st_mtime, reverse=True)
    return [ruta.stem for ruta in archivos]


def estado_retomable(id_partida):
    estado = leer_partida(id_partida)
    return estado if estado and not estado["finalizada"] else None


def partida_sin_capitulos(id_partida):
    estado = leer_partida(id_partida)
    return estado is not None and not estado["capitulos"]


def cantidad_de_capitulos(id_partida):
    estado = leer_partida(id_partida)
    return len(estado["capitulos"]) if estado else 0


def entradas_de_partidas():
    entradas = []
    for id_partida in partidas_guardadas():
        estado = leer_partida(id_partida)
        if estado is None:
            continue
        capitulos = estado["capitulos"]
        titulo = estado.get("nombre_chat") or (
            capitulos[-1]["titulo"] if capitulos else "Partida nueva"
        )
        entradas.append(
            {
                "id_partida": id_partida,
                "capitulos": len(capitulos),
                "titulo": titulo,
                "finalizada": estado["finalizada"],
            }
        )
    return entradas


def hay_opciones_pendientes(estado):
    """Hay un capítulo escrito esperando que el jugador elija."""
    return (
        estado is not None
        and not estado["finalizada"]
        and bool(estado["capitulos"])
        and len(estado["capitulos"]) == estado["capitulo_actual"] + 1
    )


def falta_el_capitulo_siguiente(estado):
    """La decisión se guardó pero el capítulo siguiente no llegó a escribirse."""
    return (
        estado is not None
        and not estado["finalizada"]
        and estado["capitulo_actual"] > 0
        and len(estado["capitulos"]) == estado["capitulo_actual"]
    )


def credito_de_imagen(capitulo):
    """Foto del capítulo con su crédito de Unsplash, o None si no tiene."""
    imagen = capitulo.get("imagen")
    url = url_de_imagen(capitulo) if imagen else None
    if not url:
        return None
    return {
        "url": url,
        "autor": imagen["autor"],
        "url_autor": con_utm(imagen["url_autor"]),
        "url_unsplash": con_utm(URL_UNSPLASH),
    }


def imagen_de_capitulo(capitulo):
    credito = credito_de_imagen(capitulo)
    if not credito:
        return []
    pie = (
        f"Foto: [{credito['autor']}]({credito['url_autor']}) / "
        f"[Unsplash]({credito['url_unsplash']})"
    )
    return [(credito["url"], pie)]


def reconstruir_historial(estado):
    historial, mostradas = [], set()
    decisiones = {d["capitulo"]: d for d in estado["decisiones"]}

    for capitulo in estado["capitulos"]:
        texto = f"**Capítulo {capitulo['numero']}: {capitulo['titulo']}**\n\n{capitulo['texto']}"
        if capitulo["numero"] == TOTAL_CAPITULOS:
            texto += "\n\n**Historia terminada.**"

        fotos = imagen_de_capitulo(capitulo)
        if fotos:
            mostradas.add(capitulo["numero"])
        historial.append(("assistant", texto, fotos, []))

        decision = decisiones.get(capitulo["numero"])
        if decision:
            historial.append(("user", str(decision["opcion"]), [], []))
    return historial, mostradas


# Cambios de sesión


def iniciar_chat(sesion, id_partida):
    """Activa la partida y abre un nuevo hilo del agente."""
    sesion.id_chat = uuid.uuid4().hex
    sesion.id_partida = id_partida
    sesion.listado_pendiente = None
    sesion.imagenes_mostradas = set()


def cambio_valido(cambio):
    """La tool propone; solo se aplica si la partida existe (y es retomable al retomar)."""
    leer = estado_retomable if cambio["accion"] == "retomar" else leer_partida
    return leer(cambio["id_partida"]) is not None


def mensaje_de_bienvenida(id_partida):
    return (
        f"¡Hola! Te abrí un chat nuevo con una partida lista (`{id_partida[:8]}`). "
        "Todavía no escribí nada: la historia arranca cuando vos me lo pidas.\n\n"
        "Decime **«empezá»** cuando quieras arrancar, "
        "o **/ayuda** para ver todo lo que puedo hacer."
    )


def es_pedido_de_inicio(mensaje, sesion):
    normalizado = mensaje.strip().lower().rstrip("!. ")
    return normalizado in PEDIDOS_DE_INICIO and (
        not sesion.id_partida or partida_sin_capitulos(sesion.id_partida)
    )


def nueva_partida(sesion):
    """Si la partida activa ya está vacía, la usa (devuelve None); si no, crea otra.

    Quien llama corre después el turno con INSTRUCCION_CAPITULO_1.
    """
    if partida_sin_capitulos(sesion.id_partida):
        return None
    id_partida = crear_partida()
    iniciar_chat(sesion, id_partida)
    return (
        f"Listo, te abrí un chat nuevo con una partida nueva (`{id_partida[:8]}`) "
        "y ya te arranco con el capítulo 1."
    )


def listado_para_elegir(sesion):
    """Las últimas tres partidas distintas de la activa, y el mensaje que las presenta."""
    partidas = [p for p in entradas_de_partidas() if p["id_partida"] != sesion.id_partida][:3]
    mensaje = (
        "Estas son tus últimas partidas guardadas. Elegí una para abrirla "
        "o seleccioná **4. Continuar con partida actual**."
        if partidas
        else "No hay otras partidas guardadas. Podés elegir "
        "**4. Continuar con partida actual**."
    )
    return partidas, mensaje


def mensaje_de_continuar(sesion):
    return (
        "Volvemos a la partida actual. Estas son las tres opciones que tenés pendientes:"
        if hay_opciones_pendientes(estado_retomable(sesion.id_partida))
        else "Volvemos a la partida actual. Por ahora no hay decisiones pendientes."
    )


# El turno del agente


def _preparar_respuesta(respuesta, id_partida, capitulos_antes):
    estado = leer_partida(id_partida)
    if estado and len(estado["capitulos"]) > capitulos_antes:
        capitulo = estado["capitulos"][-1]
        if capitulo["opciones"]:
            return f"**Capítulo {capitulo['numero']}: {capitulo['titulo']}**\n\n{capitulo['texto']}"
    return respuesta


def _imagenes_nuevas(sesion):
    estado = leer_partida(sesion.id_partida)
    nuevas = []
    for capitulo in estado["capitulos"] if estado else []:
        if capitulo["numero"] not in sesion.imagenes_mostradas:
            fotos = imagen_de_capitulo(capitulo)
            if fotos:
                sesion.imagenes_mostradas.add(capitulo["numero"])
                nuevas.extend(fotos)
    return nuevas


def ejecutar_turno(agente, sesion, mensaje_para_el_modelo):
    """Corre el agente y entrega cada paso apenas llega; el último evento es el Turno.

    Rinde ("paso", paso) por cada paso y por último ("turno", Turno).
    """
    respuesta, pasos, mensajes_del_turno = "", [], []
    capitulos_antes = cantidad_de_capitulos(sesion.id_partida)
    try:
        for evento in agente.stream(
            {"messages": [{"role": "user", "content": mensaje_para_el_modelo}]},
            {"configurable": {"thread_id": sesion.id_chat}},
            context=ContextoPartida(id_partida=sesion.id_partida),
            stream_mode="updates",
        ):
            for salida_nodo in evento.values():
                for mensaje in salida_nodo.get("messages", []):
                    mensajes_del_turno.append(mensaje)
                    for paso in pasos_de_mensaje(mensaje):
                        pasos.append(paso)
                        yield "paso", paso
                    if isinstance(mensaje, AIMessage) and mensaje.text and not mensaje.tool_calls:
                        respuesta = mensaje.text
    except Exception as exc:
        respuesta = f"Ocurrió un error: `{type(exc).__name__}: {exc}`"

    if not respuesta:
        estado = leer_partida(sesion.id_partida)
        respuesta = (estado and capitulo_de_respaldo(capitulos_antes, estado)) or ""
    respuesta = _preparar_respuesta(respuesta, sesion.id_partida, capitulos_antes)
    yield "turno", Turno(
        respuesta=respuesta,
        pasos=pasos,
        imagenes=_imagenes_nuevas(sesion),
        cambio=cambio_de_sesion(mensajes_del_turno),
        capitulo_nuevo=cantidad_de_capitulos(sesion.id_partida) > capitulos_antes,
    )


def procesar_mensaje(agente, sesion, mensaje):
    """Una línea del jugador: comando, elección de partida o turno del agente.

    Rinde (tipo, dato): "paso", "respuesta" (texto), "listado" (partidas),
    "sesion" (id de la partida que quedó abierta) y "fin" (Turno o None).
    """
    comando = comandos_chat.parsear_comando(mensaje)
    if es_pedido_de_inicio(mensaje, sesion):
        comando = "nueva"

    if comando == "ayuda":
        yield "respuesta", comandos_chat.texto_ayuda()
        return
    if comando == "partidas":
        partidas, texto = listado_para_elegir(sesion)
        sesion.listado_pendiente = partidas
        yield "respuesta", texto
        yield "listado", partidas
        return
    if comando == "nueva":
        nota = nueva_partida(sesion)
        if nota:
            yield "respuesta", nota
        yield "sesion", sesion.id_partida
        mensaje = INSTRUCCION_CAPITULO_1
    elif sesion.listado_pendiente is not None:
        eleccion = comandos_chat.eleccion_numerica(mensaje, 4)
        listado = sesion.listado_pendiente
        if eleccion == 4:
            sesion.listado_pendiente = None
            yield "respuesta", mensaje_de_continuar(sesion)
        elif eleccion is not None and eleccion <= len(listado):
            id_elegida = listado[eleccion - 1]["id_partida"]
            if leer_partida(id_elegida) is None:
                yield "respuesta", f"No se pudo abrir la partida `{id_elegida[:8]}`."
            else:
                iniciar_chat(sesion, id_elegida)
                yield "sesion", id_elegida
        else:
            yield (
                "respuesta",
                "Elegí una de las partidas disponibles o la opción **4. Continuar con partida actual**.",
            )
        return

    for tipo, dato in ejecutar_turno(agente, sesion, mensaje):
        if tipo == "turno":
            if dato.cambio and cambio_valido(dato.cambio):
                iniciar_chat(sesion, dato.cambio["id_partida"])
                yield "sesion", sesion.id_partida
            yield "fin", dato
        else:
            yield tipo, dato
