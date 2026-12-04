# Agente de Historias Interactivas

**Un libro de misterio que se escribe mientras jugás.** Un agente de IA narra una historia de cinco capítulos en la que vos sos el protagonista: elegís entre tres opciones, la hoja gira y el agente sigue la historia recordando cada decisión, cada objeto y cada pista.

![Demo de la interfaz web: biblioteca, apertura del libro, capítulo tipeándose y hoja girando](docs/demo.gif)

[Ver el video completo (43 s, con música)](docs/demo.mp4)

> Proyecto grupal de la materia Modelos de Lenguaje (UTN FRM). Agente con **LangChain/LangGraph**, **RAG** con ChromaDB, memoria persistente, imágenes de Unsplash, exportación a PDF y dos interfaces: un libro de pixel art en HTML/JS (FastAPI) y un chat en Streamlit.

---

## Índice

1. [Qué hace](#1-qué-hace)
2. [Instalación y primer uso](#2-instalación-y-primer-uso)
3. [Recorrido por la interfaz del libro](#3-recorrido-por-la-interfaz-del-libro)
4. [Interfaz alternativa: Streamlit](#4-interfaz-alternativa-streamlit)
5. [Cómo está hecho](#5-cómo-está-hecho)
6. [Pruebas](#6-pruebas)
7. [Limitaciones y próximos pasos](#7-limitaciones-y-próximos-pasos)
8. [Créditos y licencias](#8-créditos-y-licencias)

---

## 1. Qué hace

- **Narra misterios en español, en segunda persona.** Cada historia tiene cinco capítulos; en los primeros cuatro elegís entre tres opciones y el quinto es el desenlace.
- **Recuerda lo que hiciste.** Las decisiones, el inventario, las pistas y los hechos establecidos se guardan por partida, así la historia no se contradice y se puede retomar otro día.
- **Conoce el mundo.** Con RAG consulta un corpus propio (ambientación, lugares, pistas y objetos) antes de escribir.
- **Ilustra cada capítulo** con fotos de Unsplash elegidas según el lugar y la iluminación de la escena, siempre con crédito al fotógrafo.
- **Responde preguntas sin avanzar la historia:** sobre la partida actual o sobre otras anteriores.
- **Exporta la historia terminada a PDF**, con capítulos, decisiones e imágenes.
- **Funciona con varios proveedores de modelos** (NVIDIA, DeepSeek, OpenRouter), elegidos desde el `.env`.

### Tecnologías

| Área | Herramientas |
|---|---|
| Agente | LangChain, LangGraph (`create_agent`, checkpointer SQLite) |
| Modelos | NVIDIA, DeepSeek, OpenRouter |
| RAG | Embeddings multilingües de Hugging Face, ChromaDB |
| Interfaz del libro | FastAPI, HTML/CSS/JS sin build, SSE para los pasos del agente |
| Interfaz alternativa | Streamlit |
| Imágenes y PDF | Unsplash API, ReportLab |
| Persistencia | JSON por partida, SQLite |
| Calidad | Pytest (255 pruebas) |

---

## 2. Instalación y primer uso

### Requisitos

- Python 3.11 o 3.12 y Git.
- Conexión a internet.
- Una clave API de NVIDIA, DeepSeek u OpenRouter.
- (Opcional) una *Access Key* de Unsplash para las fotos.

### Paso 1. Clonar y crear el entorno

```bash
git clone https://github.com/facurodriguez06/agente-historias-interactivas.git
cd agente-historias-interactivas

python3 -m venv .venv
source .venv/bin/activate        # en Windows: .venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### Paso 2. Configurar el `.env`

Creá un archivo `.env` en la raíz (podés partir de `.env.example`). El proveedor se elige con `LLM_PROVIDER` (`nvidia`, `deepseek` u `openrouter`) y el modelo con `LLM_MODEL`; si no indicás proveedor se usa DeepSeek.

```env
# Ejemplo con OpenRouter
LLM_PROVIDER=openrouter
LLM_MODEL=deepseek/deepseek-v4.1-flash-1017
OPENROUTER_API_KEY=tu_clave
LLM_TIMEOUT=120

# Opcional: fotos de los capítulos
UNSPLASH_ACCESS_KEY=tu_access_key
```

<details>
<summary>Ejemplos para NVIDIA y DeepSeek</summary>

```env
LLM_PROVIDER=nvidia
LLM_MODEL=nvidia/nemotron-3-ultra-550b-a55b
NVIDIA_API_KEY=tu_clave
```

```env
LLM_PROVIDER=deepseek
LLM_MODEL=deepseek-flash
DEEPSEEK_API_KEY=tu_clave
```

`deepseek-flash` es el valor por defecto del código; verificá su disponibilidad con tu cuenta.
</details>

Notas:

- No pegues comentarios al valor (`LLM_MODEL=modelo# comentario`): pasan a formar parte del nombre del modelo y el proveedor responde «modelo no válido». Ponelos en su propia línea o separados con un espacio.
- Si usás modelos gratuitos (por ejemplo los `:free` de OpenRouter), pueden responder con errores de límite (429). El agente reintenta, pero si persiste conviene esperar o cambiar de modelo.
- La clave de Unsplash se crea en <https://unsplash.com/oauth/applications>. Sin ella las historias funcionan, pero sin fotos nuevas.
- **Nunca subas el `.env` ni claves reales al repositorio.**

### Paso 3. Preparar el RAG

```bash
python ingestar.py
```

Procesa el corpus y crea la base vectorial en `chroma_db/`. Se ejecuta una vez y de nuevo cuando cambies los documentos de `corpus/`.

### Paso 4. Abrir el libro

```bash
python -m uvicorn web:app --host 127.0.0.1 --port 8000
```

Abrí <http://127.0.0.1:8000>. Es una app de un solo jugador pensada para uso local: no tiene login y solo debe escucharse en `127.0.0.1`.

---

## 3. Recorrido por la interfaz del libro

### 1. La biblioteca

Tus partidas son los libros del estante; el **sapo bibliotecario** atiende en el mostrador. Podés hablarle con botones o escribiendo comandos (`/nueva`, `/partidas`, `/ayuda`) y resuelve lo básico sin llamar al agente.

| | |
|---|---|
| ![Biblioteca con el sapo bibliotecario](docs/capturas/biblioteca.png) | ![El sapo responde a /ayuda](docs/capturas/sapo-ayuda.png) |
| La biblioteca: estante de partidas y sapo bibliotecario. | El sapo responde `/ayuda` sin llamar al agente. |

### 2. Empezar una historia

Pedile al sapo **«Empezar una historia nueva»** (o escribí `/nueva`, «empezá» o «juguemos»). El libro se abre y mientras el agente trabaja podés desplegar sus **pasos** (consultas al corpus, guardado del capítulo, búsqueda de imagen).

| | |
|---|---|
| ![El libro abriéndose](docs/capturas/apertura-del-libro.png) | ![El agente trabajando](docs/capturas/agente-trabajando.png) |
| Animación de apertura del libro. | Espera mientras el agente escribe el capítulo. |

### 3. Leer y elegir

El capítulo se escribe solo, con su foto, y las tres opciones aparecen dentro de la página. Al elegir una, la hoja gira y llega el capítulo siguiente.

| | |
|---|---|
| ![Capítulo tipeándose](docs/capturas/capitulo-tipeandose.png) | ![Capítulo con opciones](docs/capturas/capitulo.png) |
| El texto se escribe en la página. | Capítulo completo con foto y tres opciones. |
| ![La hoja girando](docs/capturas/hoja-girando.png) | ![Pasos del agente](docs/capturas/pasos-del-agente.png) |
| Al elegir, la hoja gira. | Los pasos del agente, desplegables. |

### 4. Preguntar al narrador

**«Preguntar al narrador»** abre las notas al margen: podés consultar tus pistas, tu inventario, una decisión vieja o lo que pasó en otra partida. Estas preguntas no avanzan la historia ni registran decisiones.

![Notas al margen](docs/capturas/notas-al-margen.png)

### 5. Volver atrás

Con **◀ Capítulo anterior / Capítulo siguiente ▶** (o las teclas ← y →) releés cada capítulo con el inventario y las pistas que tenías en ese momento.

![Capítulos anteriores](docs/capturas/capitulos-anteriores.png)

### 6. Renombrar o borrar

Cada libro se puede renombrar y borrar (con confirmación) desde la barra superior.

| | |
|---|---|
| ![Renombrar un libro](docs/capturas/renombrar.png) | ![Borrar un libro](docs/capturas/borrar.png) |
| Renombrar. | Borrar, con confirmación. |

### 7. El final y el PDF

El capítulo 5 cierra la historia y ofrece descargar el **PDF** con todo el recorrido.

![Final de la historia con PDF](docs/capturas/final-pdf.png)

---

## 4. Interfaz alternativa: Streamlit

El mismo agente, las mismas partidas y la misma memoria funcionan con un chat en Streamlit:

```bash
python -m streamlit run app.py
```

Abrí <http://localhost:8501>. En Linux también podés reutilizar la caché local de Hugging Face y evitar problemas con `inotify`:

```bash
HF_HOME="$PWD/.venv/.cache/huggingface" python -m streamlit run app.py \
  --server.address 127.0.0.1 --server.port 8501 --server.fileWatcherType none
```

(Con `fileWatcherType none` hay que reiniciar Streamlit después de modificar el código.)

**Comandos del chat**

| Comando | Qué hace |
|---|---|
| `/nueva` | Inicia una historia: si la partida activa está vacía comienza el capítulo 1 ahí; si ya tiene capítulos, crea una partida nueva. También entiende «empezá», «arrancá» o «juguemos». |
| `/partidas` | Muestra hasta tres partidas recientes para retomarlas, más la opción **4. Continuar con partida actual**. Las partidas terminadas se pueden releer pero no seguir jugando. |
| `/ayuda` | Lista los comandos y las funciones del chat. |

La **barra lateral** muestra el identificador de la partida, la lista de chats (con renombrar y borrar), el proveedor y modelo configurados, y el estado, inventario y pistas de la partida activa.

---

## 5. Cómo está hecho

### Arquitectura

```mermaid
flowchart LR
    W["Libro (HTML/JS)"] --> API["web.py (FastAPI)"]
    S["Chat Streamlit"] --> APP["app.py"]
    API --> SP["servicio_partida.py"]
    APP --> SP
    SP --> AG["Agente LangChain"]
    AG --> LLM["LLM (NVIDIA / DeepSeek / OpenRouter)"]
    AG --> T["10 herramientas"]
    T --> RAG["RAG: ChromaDB + embeddings"]
    T --> J["Estado JSON por partida"]
    T --> U["Unsplash"]
    T --> PDF["ReportLab (PDF)"]
    AG --> SQL["Checkpoints SQLite"]
```

La lógica de partidas y turnos vive en `servicio_partida.py`, sin dependencia de Streamlit, y la comparten las dos interfaces. Así la web del libro y el chat de Streamlit usan exactamente el mismo agente, el mismo estado y la misma memoria.

### Separación de responsabilidades

- **LLM:** genera el texto y decide qué herramienta usar.
- **RAG:** aporta el conocimiento general del mundo.
- **Herramientas:** hacen las operaciones concretas y validan las reglas.
- **JSON:** guarda lo que *efectivamente* pasó en cada partida.
- **SQLite:** conserva los checkpoints de la conversación.
- **Interfaz:** solo presenta y recoge la interacción.

Esta separación facilita validar, probar y mantener cada parte.

### Estructura del proyecto

```text
agente-historias-interactivas/
├── corpus/                  # ambientacion.md, lugares.md, pistas_y_objetos.md
├── static/                  # libro: index.html, style.css, app.js, fuentes OFL, sprites
├── docs/                    # demo.mp4, demo.gif y capturas del README
├── fonts/                   # fuente del PDF
├── scripts/                 # probar_modelo.py, generar_sprites.py
├── tests/                   # pruebas automáticas
├── agente.py                # create_agent, instrucciones, herramientas, checkpointer
├── proveedores.py           # proveedor y modelo desde .env
├── servicio_partida.py      # partidas y turnos, compartido por ambas interfaces
├── web.py                   # API FastAPI del libro
├── app.py                   # interfaz Streamlit
├── herramientas.py          # las diez herramientas del agente
├── estado_partida.py        # JSON de partidas y reglas del juego
├── comandos_chat.py         # /nueva, /partidas, /ayuda
├── pasos_agente.py          # pasos, resultados y razonamiento para mostrar
├── middleware_reintentos.py # reintentos ante errores del proveedor
├── diagnostico.py           # registro de respuestas problemáticas
├── ingestar.py              # corpus -> base vectorial
├── imagenes.py              # selección de fotos en Unsplash
├── generar_pdf.py           # exportación a PDF
└── requirements*.txt, .env.example, pytest.ini
```

Se generan localmente y no se versionan: `chroma_db/` (base vectorial), `partidas/` (JSON y memoria SQLite), `historias_generadas/` (PDF), `logs/` y `.env`.

### Sistema RAG

El agente consulta con `buscar_contexto_narrativo` un corpus de tres documentos Markdown antes de escribir cada capítulo:

1. **`ambientacion.md`:** atmósfera y reglas generales del mundo.
2. **`lugares.md`:** ubicaciones, características y conexiones.
3. **`pistas_y_objetos.md`:** objetos, pistas y elementos de la investigación.

`ingestar.py` divide los textos en *chunks*, genera embeddings multilingües con Hugging Face y los guarda en ChromaDB. El RAG describe el **mundo**, no la **partida**: puede decir que existe una llave en cierto lugar, pero que el jugador ya la tenga se registra aparte, en el estado de la partida.

### Herramientas

El agente dispone de diez herramientas (decorador `@tool` de LangChain):

| Herramienta | Función |
|---|---|
| `buscar_contexto_narrativo` | Recupera información del corpus mediante RAG. |
| `consultar_estado_partida` | Consulta el estado de la partida activa. |
| `registrar_decision` | Registra y valida la decisión del jugador. |
| `guardar_capitulo` | Guarda un capítulo y su contexto narrativo. |
| `buscar_imagen_capitulo` | Busca y asocia una imagen al capítulo. |
| `generar_pdf_historia` | Genera el PDF de una historia finalizada. |
| `listar_partidas_abiertas` | Lista las partidas que se pueden retomar. |
| `consultar_otra_partida` | Consulta otra partida sin modificar la actual. |
| `iniciar_nueva_partida` | Propone crear una partida nueva. |
| `retomar_partida` | Propone retomar una partida abierta. |

La partida activa viaja por `ContextoPartida` y `ToolRuntime`, así que el modelo nunca tiene que inventar ni elegir un identificador. Las herramientas que cambian de partida solo *proponen* el cambio: la aplicación valida y lo aplica.

**Reglas que las herramientas hacen cumplir:** máximo cinco capítulos; tres opciones exactas en los capítulos 1 a 4; el capítulo 5 es un desenlace sin opciones; no se registran decisiones fuera de lugar; no se agregan objetos inválidos, no se recoge dos veces el mismo objeto ni se usa uno que el jugador no tiene; una partida finalizada no se modifica. Ante una operación inválida la herramienta devuelve un error controlado y el estado queda intacto.

### Estado y memoria

Dos mecanismos complementarios:

- **Estado en JSON** (un archivo por partida): capítulos, opciones, decisiones, inventario, pistas, imágenes con su atribución, nombre personalizado, estado de finalización y un **contexto narrativo persistente** (`ubicacion_actual`, `hechos_establecidos`, `misterios_pendientes`, `misterios_resueltos`, `resumen_ultimo_capitulo`) que evita contradicciones entre capítulos. Al retomar una partida, la historia se reconstruye desde el JSON, no depende de la memoria conversacional.
- **Memoria conversacional en SQLite**: un checkpointer de LangGraph en `partidas/memoria_agente.sqlite3`, con un `thread_id` por conversación. El identificador del chat y el de la partida son conceptos distintos.

En el libro, el inventario y las pistas de cada capítulo se derivan de la lista de decisiones, por eso al volver atrás se ve lo que el jugador sabía en ese momento.

### Imágenes

`buscar_imagen_capitulo` usa la API de Unsplash y elige según la ubicación guardada en el JSON, los ambientes de la historia, las descripciones y etiquetas de las fotos, la iluminación aproximada de la escena y las imágenes ya usadas. Para escenas oscuras prioriza fotos compatibles. La iluminación se estima con datos de Unsplash, no con un análisis visual. Si no hay una imagen adecuada o falla la API, la historia continúa sin imagen. Las fotos se muestran desde sus URLs originales con atribución; en el libro se pixelan con un paso de color suave para que combinen con el estilo y sigan siendo reconocibles.

### PDF

Con **ReportLab** se genera, una vez guardado el capítulo 5, un documento con el título, los cinco capítulos, las decisiones, las imágenes (si existen) y los créditos de los fotógrafos. Los datos salen del JSON; las imágenes se descargan en memoria y no se guardan copias. Los archivos quedan en `historias_generadas/`.

### La interfaz del libro

`web.py` expone una API REST con eventos SSE para mostrar los pasos del agente en vivo (`/api/partidas`, `/api/sesiones/...`, renombrado, borrado y descarga de PDF). El front (`static/`) son módulos ES nativos, sin build ni dependencias: el libro, la animación de la hoja, el tipeo del texto y las notas al margen se dibujan con HTML y CSS, y los sprites de pixel art se generan por código (`scripts/generar_sprites.py`). Los estáticos se sirven con `Cache-Control: no-cache` para no mostrar versiones viejas del JS tras actualizar.

### Control de errores y seguridad

- `middleware_reintentos.py` reintenta llamadas fallidas al proveedor y respuestas inválidas; los límites de uso (429) se informan con un mensaje claro y la opción de reintentar.
- Las claves se leen de variables de entorno.
- Los identificadores de partida se validan antes de tocar archivos; el estado se escribe de forma atómica para evitar archivos incompletos.
- Borrar una partida pide confirmación, y la API rechaza borrar una partida que tiene una sesión en curso.

---

## 6. Pruebas

```bash
pip install -r requirements-dev.txt
pytest
```

La suite tiene **255 pruebas** que cubren herramientas, reglas del estado, comandos, proveedores, middleware, imágenes, PDF, el servicio de partidas, la interfaz Streamlit y la API web (capítulos por partida, renombrado, borrado, cabeceras de caché). Usan datos y modelos simulados, por lo que no consumen cuota de ningún proveedor.

Además se hicieron pruebas manuales con modelos reales: historias completas de cinco capítulos, decisiones, RAG, consulta de partidas anteriores sin avanzar la actual, imágenes y PDF. Estas pruebas confirman el funcionamiento general, pero no garantizan que toda combinación de decisiones produzca siempre un resultado narrativamente correcto.

---

## 7. Limitaciones y próximos pasos

**Limitaciones conocidas**

- La calidad narrativa depende del modelo, del contexto recuperado y de las instrucciones del agente; puede haber inconsistencias o ideas repetidas.
- Las fotos pueden no coincidir del todo con la escena.
- El RAG podría adelantar información que el jugador todavía no debería conocer.
- Al borrar una partida no se eliminan los PDF ya generados ni los checkpoints históricos de SQLite.
- Es una aplicación local de un solo jugador, sin autenticación.

**Próximos pasos**

- Ampliar el corpus (nuevos lugares y situaciones) y las consecuencias de las decisiones.
- Evitar que el RAG exponga información aún no descubierta.
- Mejorar la relevancia visual de las imágenes.
- Limpiar checkpoints antiguos al borrar partidas.

---

## 8. Créditos y licencias

Proyecto grupal desarrollado en la UTN FRM. Integrantes: [@facurodriguez06](https://github.com/facurodriguez06) y [@EnzoCollo](https://github.com/EnzoCollo).

- Fuentes de la interfaz web: **Pixelify Sans** y **EB Garamond**, licencia OFL (`static/fonts/`). Fuente del PDF: DejaVu Sans (`fonts/LICENSE`).
- Fotos: [Unsplash](https://unsplash.com), con crédito visible al fotógrafo en cada capítulo y en el PDF.
- Sprites de pixel art dibujados con código (`scripts/generar_sprites.py`).
- El video de demostración se hizo con huashu-motion.
