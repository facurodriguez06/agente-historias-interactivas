"""API web del libro interactivo: `uvicorn web:app` y abrir http://127.0.0.1:8000.

Pensada para uso local de un solo jugador: sin login ni CORS, solo escucha en localhost.
"""

import json
import uuid
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.concurrency import iterate_in_threadpool
from starlette.middleware.trustedhost import TrustedHostMiddleware

import comandos_chat
import servicio_partida as sp
from agente import crear_agente

MAX_SESIONES = 50
CARPETA_PDF = Path("historias_generadas")
ESTATICOS = Path(__file__).parent / "static"

app = FastAPI(title="Historias interactivas", docs_url=None, redoc_url=None)
# Evita que una página ajena (DNS rebinding) le hable al agente local.
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"])

sesiones: OrderedDict[str, sp.Sesion] = OrderedDict()
_agente = None


class NuevaSesion(BaseModel):
    id_partida: str | None = Field(default=None, max_length=32)


class Mensaje(BaseModel):
    mensaje: str = Field(min_length=1, max_length=2000)


class AgentePerezoso:
    """Crea el agente al primer turno real; un fallo (falta de API key) llega como texto al jugador."""

    def stream(self, *args, **kwargs):
        global _agente
        if _agente is None:
            _agente = crear_agente()
        return _agente.stream(*args, **kwargs)


def obtener_sesion(sid):
    sesion = sesiones.get(sid)
    if sesion is None:
        raise HTTPException(404, "La sesión no existe")
    return sesion


def vista_de_partida(estado):
    id_partida = estado["id_partida"]
    elegidas = {d["capitulo"]: d["opcion"] for d in estado["decisiones"]}
    capitulos = estado["capitulos"]
    return {
        "id_partida": id_partida,
        "total": sp.TOTAL_CAPITULOS,
        # Lo que el jugador eligió para llegar al último capítulo (para la línea «Elegiste:»).
        "elegiste": (
            capitulos[-2]["opciones"][elegidas[capitulos[-2]["numero"]] - 1]
            if len(capitulos) > 1 and capitulos[-2]["numero"] in elegidas
            else None
        ),
        "finalizada": estado["finalizada"],
        "capitulos": [
            {
                "numero": c["numero"],
                "titulo": c["titulo"],
                "texto": c["texto"],
                "opciones": c["opciones"],
                "imagen": sp.credito_de_imagen(c),
            }
            for c in capitulos
        ],
        "inventario": estado["inventario"],
        "pistas": estado["pistas_descubiertas"],
        "opciones_pendientes": sp.hay_opciones_pendientes(estado),
        "falta_capitulo": sp.falta_el_capitulo_siguiente(estado),
        "pdf": estado["finalizada"] and (CARPETA_PDF / f"{id_partida}.pdf").exists(),
    }


@app.get("/api/partidas")
def listar_partidas():
    return sp.entradas_de_partidas()


@app.post("/api/sesiones")
def crear_sesion(datos: NuevaSesion):
    sesion = sp.Sesion()
    if datos.id_partida:
        if sp.leer_partida(datos.id_partida) is None:
            raise HTTPException(404, "La partida no existe")
        sp.iniciar_chat(sesion, datos.id_partida)
    sid = uuid.uuid4().hex
    sesiones[sid] = sesion
    while len(sesiones) > MAX_SESIONES:
        sesiones.popitem(last=False)
    return {"sid": sid, "id_partida": sesion.id_partida, "saludo": comandos_chat.saludo_inicial()}


@app.get("/api/sesiones/{sid}/partida")
def partida_de_la_sesion(sid: str):
    estado = sp.leer_partida(obtener_sesion(sid).id_partida)
    return vista_de_partida(estado) if estado else None


def _sse(sesion, eventos):
    """Reenvía los eventos del servicio como Server-Sent Events; un turno a la vez por sesión."""

    async def emitir():
        sesion.ocupada = True
        try:
            async for tipo, dato in iterate_in_threadpool(eventos):
                if tipo == "fin":
                    dato = {"respuesta": dato.respuesta, "capitulo_nuevo": dato.capitulo_nuevo}
                yield f"event: {tipo}\ndata: {json.dumps(dato, ensure_ascii=False, default=str)}\n\n"
        finally:
            sesion.ocupada = False

    if sesion.ocupada:
        raise HTTPException(409, "El agente todavía está trabajando")
    return StreamingResponse(emitir(), media_type="text/event-stream")


@app.post("/api/sesiones/{sid}/mensajes")
def enviar_mensaje(sid: str, datos: Mensaje):
    sesion = obtener_sesion(sid)
    return _sse(sesion, sp.procesar_mensaje(AgentePerezoso(), sesion, datos.mensaje))


@app.post("/api/sesiones/{sid}/reintento")
def reintentar_capitulo(sid: str):
    sesion = obtener_sesion(sid)
    if not sp.falta_el_capitulo_siguiente(sp.leer_partida(sesion.id_partida)):
        raise HTTPException(409, "No hay un capítulo pendiente")
    eventos = (
        ("fin" if t == "turno" else t, d)
        for t, d in sp.ejecutar_turno(AgentePerezoso(), sesion, sp.INSTRUCCION_REINTENTO)
    )
    return _sse(sesion, eventos)


@app.get("/api/partidas/{id_partida}/pdf")
def descargar_pdf(id_partida: str):
    estado = sp.leer_partida(id_partida)  # valida el id: nada de rutas arbitrarias
    ruta = CARPETA_PDF / f"{id_partida}.pdf"
    if not estado or not estado["finalizada"] or not ruta.exists():
        raise HTTPException(404, "El PDF no existe")
    return FileResponse(ruta, media_type="application/pdf", filename=ruta.name)


app.mount("/", StaticFiles(directory=ESTATICOS, html=True, check_dir=False), name="static")
