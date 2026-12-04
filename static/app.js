// UI del libro: HTML/JS sin build. Todo el texto del servidor entra con textContent, nunca como HTML.
const $ = (s) => document.querySelector(s);
const sinMovimiento = matchMedia("(prefers-reduced-motion: reduce)").matches;
const ROMANOS = ["", "I", "II", "III", "IV", "V"];
const ESPERA = {
  consultar_estado_partida: "Revisando el estado de la partida…",
  buscar_contexto_narrativo: "Consultando el archivo de la biblioteca…",
  registrar_decision: "Anotando tu decisión…",
  guardar_capitulo: "Escribiendo el capítulo…",
  buscar_imagen_capitulo: "Buscando una ilustración…",
  generar_pdf_historia: "Encuadernando el libro…",
};
// Menos píxeles y más colores = más pixelado; con estos valores todavía se reconoce la escena.
const PIXELES_ANCHO = 192;
const PASO_COLOR = 24;
const COLORES = ["#1f5a5a", "#7a1f2b", "#4a2f7a", "#3f5f2f", "#1f2f6a", "#5a4a2a"];

let sid = null; // sesión del servidor: un hilo del agente + la partida abierta
let vista = "biblioteca";
let ocupado = false;
let libro = null; // última partida leída
let escritura = null; // animación de tipeo en curso
let indice = 0; // capítulo que se está leyendo (el último, salvo que se vuelva atrás)

const dormir = (ms) => new Promise((r) => setTimeout(r, sinMovimiento ? 0 : ms));

// --- API ---------------------------------------------------------------------

async function pedir(ruta, opciones) {
  const r = await fetch(ruta, opciones);
  if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || r.statusText);
  return r.status === 204 ? null : r.json();
}
const post = (ruta, cuerpo) =>
  pedir(ruta, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(cuerpo ?? {}) });

// POST que responde con Server-Sent Events; rinde [tipo, dato].
async function* enviar(ruta, cuerpo) {
  const r = await fetch(ruta, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(cuerpo ?? {}),
  });
  if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || r.statusText);
  const lector = r.body.pipeThrough(new TextDecoderStream()).getReader();
  let resto = "";
  for (;;) {
    const { value, done } = await lector.read();
    if (done) return;
    resto += value;
    let i;
    while ((i = resto.indexOf("\n\n")) >= 0) {
      const bloque = resto.slice(0, i);
      resto = resto.slice(i + 2);
      yield [/^event: (.*)$/m.exec(bloque)[1], JSON.parse(/^data: (.*)$/m.exec(bloque)[1])];
    }
  }
}

// --- Markdown mínimo (negrita, cursiva, código, listas) como nodos del DOM ---------

function inline(padre, texto) {
  for (const parte of texto.split(/(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)/)) {
    if (!parte) continue;
    const marca = parte.startsWith("**") ? ["strong", 2] : parte.startsWith("*") ? ["em", 1] : parte.startsWith("`") ? ["code", 1] : null;
    if (marca && parte.length > marca[1] * 2) {
      const el = document.createElement(marca[0]);
      el.textContent = parte.slice(marca[1], -marca[1]);
      padre.append(el);
    } else padre.append(parte);
  }
}

function markdown(contenedor, texto) {
  contenedor.replaceChildren();
  for (const bloque of texto.trim().split(/\n{2,}/)) {
    const lineas = bloque.split("\n");
    const lista = lineas.every((l) => /^(- |\d+\. )/.test(l));
    const raiz = document.createElement(lista ? (/^\d/.test(lineas[0]) ? "ol" : "ul") : "p");
    lineas.forEach((l, i) => {
      const destino = lista ? raiz.appendChild(document.createElement("li")) : raiz;
      if (!lista && i) destino.append(document.createElement("br"));
      inline(destino, lista ? l.replace(/^(- |\d+\. )/, "") : l);
    });
    contenedor.append(raiz);
  }
}

// Muestra el texto letra por letra sin reflujo de marcado; devuelve {saltar}.
function escribir(contenedor, texto, alTerminar, velocidad = 3) {
  markdown(contenedor, texto);
  const nodos = [];
  for (const w = document.createTreeWalker(contenedor, NodeFilter.SHOW_TEXT); w.nextNode(); ) nodos.push(w.currentNode);
  const completos = nodos.map((n) => n.data);
  let n = 0;
  const total = completos.reduce((a, t) => a + t.length, 0);
  const pintar = () => {
    let resto = n;
    nodos.forEach((nodo, i) => {
      nodo.data = completos[i].slice(0, Math.max(0, resto));
      resto -= completos[i].length;
    });
  };
  const terminar = () => {
    clearInterval(reloj);
    n = total;
    pintar();
    contenedor.setAttribute("aria-busy", "false");
    alTerminar?.();
  };
  contenedor.setAttribute("aria-busy", "true");
  let reloj = null;
  if (sinMovimiento) {
    terminar();
    return { saltar() {} };
  }
  pintar();
  reloj = setInterval(() => {
    n += velocidad;
    n >= total ? terminar() : pintar();
  }, 24);
  return { saltar: terminar };
}

// --- Biblioteca -------------------------------------------------------------------

function hash(texto) {
  return [...texto].reduce((a, c) => (a * 31 + c.charCodeAt(0)) >>> 0, 7);
}

async function cargarEstante() {
  const lomos = $("#lomos");
  lomos.replaceChildren();
  for (const p of await pedir("/api/partidas")) {
    const h = hash(p.id_partida);
    const en_curso = !p.finalizada && p.capitulos > 0;
    const estado = p.finalizada ? "terminada" : p.capitulos ? `en curso, capítulo ${p.capitulos} de 5` : "sin empezar";
    const li = document.createElement("li");
    const b = document.createElement("button");
    b.type = "button";
    b.className = "lomo";
    b.textContent = p.titulo;
    b.setAttribute("aria-label", `${p.titulo}, ${estado}`);
    b.style.cssText = `background-color:${COLORES[h % COLORES.length]};height:${200 + (h % 60)}px;width:${50 + (h % 14)}px`;
    if (en_curso) b.append(Object.assign(document.createElement("span"), { className: "cintillo", ariaHidden: "true" }));
    b.onclick = () => retomar(p, b.style.backgroundColor);
    li.append(b);
    lomos.append(li);
  }
}

let dicho = null;
function decir(texto) {
  dicho?.saltar();
  $("#dicho-sr").textContent = "";
  dicho = escribir($("#dicho"), texto, () => ($("#dicho-sr").textContent = [...$("#dicho").children].map((p) => p.textContent).join(" ")), 2);
}

async function nuevaSesion(id_partida) {
  const datos = await post("/api/sesiones", id_partida ? { id_partida } : {});
  sid = datos.sid;
  return datos;
}

async function irABiblioteca() {
  vista = "biblioteca";
  $("#libro").hidden = true;
  $("#biblioteca").hidden = false;
  const [datos] = await Promise.all([nuevaSesion(), cargarEstante()]);
  decir(datos.saludo); // el saludo es el del proyecto: comandos_chat.saludo_inicial()
}

async function abrirLibro(titulo, color) {
  $("#tapa-apertura").textContent = titulo;
  $("#tapa-apertura").style.background = color;
  $("#apertura").hidden = false;
  await dormir(1400);
  $("#apertura").hidden = true;
  vista = "libro";
  $("#biblioteca").hidden = true;
  $("#libro").hidden = false;
  $("#conversacion").replaceChildren();
  await cargarLibro({ escribir: false });
}

async function retomar(p, color) {
  if (ocupado) return;
  try {
    await nuevaSesion(p.id_partida);
  } catch (e) {
    return decir(`No pude abrir esa partida: ${e.message}`);
  }
  decir(`Buena elección: «${p.titulo}». Te abro el libro donde lo dejaste…`);
  await abrirLibro(p.titulo, color);
}

// --- Turnos del agente --------------------------------------------------------------

function ocupar(si) {
  ocupado = si;
  document.querySelectorAll(".boton, .opcion, .lomo").forEach((b) => b.setAttribute("aria-disabled", String(si)));
}

function anotarPaso(paso) {
  const li = document.createElement("li");
  li.textContent = `${paso.tipo}${paso.nombre ? `: ${paso.nombre}` : ""}`;
  const pre = document.createElement("pre");
  pre.textContent = paso.args ? JSON.stringify(paso.args) : paso.texto ?? "";
  li.append(pre);
  $("#lista-pasos").append(li);
  if (paso.tipo === "tool") $("#espera-texto").textContent = ESPERA[paso.nombre] ?? "El agente está trabajando…";
}

// Corre un turno y devuelve { capNuevo, dichos }; reacciona a los eventos según la vista.
async function turno(ruta, cuerpo) {
  if (ocupado) return { capNuevo: false, dichos: [] };
  ocupar(true);
  $("#lista-pasos").replaceChildren();
  let capNuevo = false;
  const dichos = [];
  try {
    for await (const [tipo, dato] of enviar(ruta, cuerpo)) {
      if (tipo === "paso") anotarPaso(dato);
      else if (tipo === "respuesta") dichos.push(dato);
      else if (tipo === "sesion" && vista === "biblioteca") await abrirLibro("Historia nueva", "#7a1f2b");
      else if (tipo === "fin") {
        capNuevo = dato.capitulo_nuevo;
        if (!capNuevo && dato.respuesta) dichos.push(dato.respuesta);
      }
    }
  } catch (e) {
    dichos.push(`No se pudo completar el turno: ${e.message}`);
  } finally {
    ocupar(false);
  }
  return { capNuevo, dichos };
}

async function hablarConElSapo(mensaje) {
  decir("…");
  const { capNuevo, dichos } = await turno(`/api/sesiones/${sid}/mensajes`, { mensaje });
  if (vista === "biblioteca" && dichos.length) decir(dichos.join("\n\n"));
  else if (vista === "libro") await cargarLibro({ escribir: capNuevo, sinTexto: capNuevo ? [] : dichos });
}

// --- Libro --------------------------------------------------------------------------

function foto(capitulo) {
  const marco = $("#foto-img");
  marco.replaceChildren();
  const img = capitulo.imagen;
  $("#foto").hidden = false;
  const pie = $("#foto-pie");
  pie.replaceChildren();
  if (!img) return (pie.textContent = "[sin ilustración]");
  // Foto reducida y posterizada para que encaje con el pixel art; si el CORS falla, se ve tal cual.
  const original = new Image();
  original.crossOrigin = "anonymous";
  original.alt = "Ilustración del capítulo";
  original.onload = () => {
    try {
      const c = document.createElement("canvas");
      c.width = PIXELES_ANCHO;
      c.height = Math.round((PIXELES_ANCHO * original.naturalHeight) / original.naturalWidth);
      const g = c.getContext("2d");
      g.drawImage(original, 0, 0, c.width, c.height);
      const datos = g.getImageData(0, 0, c.width, c.height);
      for (let i = 0; i < datos.data.length; i += 4)
        for (let k = 0; k < 3; k++) datos.data[i + k] = Math.round(datos.data[i + k] / PASO_COLOR) * PASO_COLOR;
      g.putImageData(datos, 0, 0);
      c.setAttribute("role", "img");
      c.setAttribute("aria-label", "Ilustración del capítulo");
      marco.replaceChildren(c);
    } catch {
      marco.replaceChildren(original);
    }
  };
  original.onerror = () => {
    const plano = new Image();
    plano.src = img.url;
    plano.alt = "Ilustración del capítulo";
    marco.replaceChildren(plano);
  };
  original.src = img.url;
  const enlace = (href, texto) => Object.assign(document.createElement("a"), { href, textContent: texto, target: "_blank", rel: "noopener noreferrer" });
  pie.append("Foto: ", enlace(img.url_autor, img.autor), " / ", enlace(img.url_unsplash, "Unsplash"));
}

function notasIzquierda(p) {
  const caja = $("#notas-izq");
  caja.replaceChildren();
  const bloque = (titulo, items = []) => {
    if (!items.length) return;
    const d = document.createElement("div");
    d.append(Object.assign(document.createElement("b"), { textContent: titulo }));
    const ul = document.createElement("ul");
    items.forEach((t) => ul.append(Object.assign(document.createElement("li"), { textContent: t })));
    d.append(ul);
    caja.append(d);
  };
  bloque("Inventario", p.inventario);
  bloque("Pistas", p.pistas);
}

function progreso(p) {
  const n = p.capitulos.length;
  $("#progreso").replaceChildren(
    ...Array.from({ length: p.total }, (_, i) => Object.assign(document.createElement("i"), { style: `background:${i < n ? "#c9b88f" : "transparent"}` })),
  );
  $("#progreso-texto").textContent = `Capítulo ${indice + 1} de ${p.total}`;
}

function esperar(texto) {
  $("#espera").hidden = false;
  $("#espera-texto").textContent = texto ?? "El agente está escribiendo el capítulo…";
}

async function cargarLibro({ escribir: tipear, sinTexto } = {}) {
  libro = await pedir(`/api/sesiones/${sid}/partida`);
  if (!libro) return;
  indice = Math.max(libro.capitulos.length - 1, 0); // un capítulo nuevo siempre se lee de entrada
  pintar({ tipear, sinTexto });
}

function pintar({ tipear = false, sinTexto } = {}) {
  escritura?.saltar();
  escritura = null;
  const caps = libro.capitulos;
  const cap = caps[indice];
  const esUltimo = indice === caps.length - 1;
  progreso(libro);
  $("#cap-ant").disabled = indice <= 0;
  $("#cap-sig").disabled = esUltimo || !cap;
  $("#opciones").hidden = true;
  $("#fin").hidden = true;
  $("#saltar").hidden = true;
  $("#espera").hidden = true;
  $("#texto").replaceChildren();
  if (!cap) {
    $("#cap-n").textContent = "Capítulo I";
    $("#cap-titulo").textContent = "…";
    $("#foto").hidden = true;
    notasIzquierda({});
    $("#num-izq").textContent = $("#num-der").textContent = "";
    $("#elegiste").textContent = "";
    return esperar(sinTexto?.[0]); // si el turno falló, el motivo reemplaza a «escribiendo»
  }
  $("#cap-n").textContent = `Capítulo ${ROMANOS[cap.numero]}`;
  $("#cap-titulo").textContent = cap.titulo;
  foto(cap);
  notasIzquierda(cap);
  $("#num-izq").textContent = `— ${cap.numero * 2 - 1} —`;
  $("#num-der").textContent = `— ${cap.numero * 2} —`;
  $("#elegiste").textContent = cap.elegiste ? `Elegiste: ${cap.elegiste}` : "";
  if (sinTexto?.length) abrirNotas(sinTexto);
  const mostrarFinal = () => {
    $("#saltar").hidden = true;
    if (!esUltimo) return; // un capítulo anterior es solo lectura: sin opciones ni cierre
    if (libro.opciones_pendientes) opciones(cap);
    else if (libro.finalizada) final();
    else if (libro.falta_capitulo) reintento();
  };
  if (tipear) {
    $("#saltar").hidden = false;
    escritura = escribir($("#texto"), cap.texto, mostrarFinal, Number(localStorage.velocidad) || 3);
  } else {
    markdown($("#texto"), cap.texto);
    mostrarFinal();
  }
  if ($("#notas").hidden) $("#cap-titulo").focus({ preventScroll: true });
}

async function irACapitulo(i) {
  if (ocupado || !libro || i < 0 || i >= libro.capitulos.length || i === indice) return;
  escritura?.saltar();
  await girarHoja();
  indice = i;
  pintar();
}

// --- Gestión del libro: renombrar y borrar ---------------------------------------------

const avisar = (t) => ($("#aviso-libro").textContent = t);

function cerrarGestion() {
  $("#form-renombrar").hidden = $("#confirmar-borrado").hidden = true;
  $(".gestion").hidden = false;
}

async function guardarNombre(nombre) {
  try {
    const r = await pedir(`/api/partidas/${libro.id_partida}`, { method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ nombre }) });
    libro.nombre = r.nombre;
    avisar(`Libro renombrado: «${r.nombre}».`);
  } catch (e) {
    avisar(`No pude renombrarlo: ${e.message}`);
  }
  cerrarGestion();
}

async function borrarLibro() {
  try {
    await pedir(`/api/partidas/${libro.id_partida}`, { method: "DELETE" });
  } catch (e) {
    avisar(`No pude borrarlo: ${e.message}`);
    return cerrarGestion();
  }
  cerrarGestion();
  await irABiblioteca();
  decir("Listo, saqué ese libro del estante.");
}

function opciones(cap) {
  const lista = $("#lista-opciones");
  lista.replaceChildren();
  cap.opciones.forEach((texto, i) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "opcion";
    b.style.animationDelay = `${i * 0.12}s`;
    b.append(Object.assign(document.createElement("b"), { textContent: i + 1 }), Object.assign(document.createElement("span"), { textContent: texto }));
    b.onclick = () => elegir(i + 1);
    lista.append(b);
  });
  $("#opciones").hidden = false;
}

function final() {
  const caja = $("#fin");
  caja.replaceChildren(Object.assign(document.createElement("p"), { textContent: "Historia terminada." }));
  if (libro.pdf) caja.append(Object.assign(document.createElement("a"), { href: `/api/partidas/${libro.id_partida}/pdf`, textContent: "Descargar historia en PDF" }));
  caja.hidden = false;
}

function reintento() {
  const caja = $("#fin");
  caja.replaceChildren(Object.assign(document.createElement("p"), { textContent: "Tu última decisión está guardada, pero falta escribir el capítulo siguiente." }));
  const b = Object.assign(document.createElement("button"), { type: "button", className: "boton", textContent: "Reintentar capítulo pendiente" });
  b.onclick = () => jugarEnLibro(`/api/sesiones/${sid}/reintento`, {}, false);
  caja.append(b);
  caja.hidden = false;
}

async function girarHoja() {
  if (sinMovimiento) return;
  const hoja = $("#hoja");
  hoja.hidden = false;
  hoja.style.animation = "none";
  void hoja.offsetWidth;
  hoja.style.animation = "";
  await dormir(850);
  hoja.hidden = true;
}

// Un turno dentro del libro: gira la hoja, espera al agente y escribe el capítulo nuevo.
async function jugarEnLibro(ruta, cuerpo, girar = true) {
  if (ocupado) return;
  escritura?.saltar();
  $("#opciones").hidden = $("#fin").hidden = true;
  const girando = girar ? girarHoja() : Promise.resolve();
  setTimeout(() => {
    $("#texto").replaceChildren();
    esperar();
  }, sinMovimiento ? 0 : 425);
  const { capNuevo, dichos } = await turno(ruta, cuerpo);
  await girando;
  await cargarLibro({ escribir: capNuevo, sinTexto: capNuevo ? [] : dichos });
}

const elegir = (n) => jugarEnLibro(`/api/sesiones/${sid}/mensajes`, { mensaje: String(n) });

// --- Notas al margen ------------------------------------------------------------------

function agregarNota(clase, texto) {
  const div = document.createElement("div");
  div.className = clase;
  markdown(div, texto);
  $("#conversacion").append(div);
  div.scrollIntoView({ block: "end" });
}

function abrirNotas(respuestas = []) {
  $("#notas").hidden = false;
  $("#abrir-notas").setAttribute("aria-expanded", "true");
  respuestas.forEach((t) => agregarNota("el", t));
  $("#entrada-notas").focus();
}

function cerrarNotas() {
  $("#notas").hidden = true;
  $("#abrir-notas").setAttribute("aria-expanded", "false");
  $("#abrir-notas").focus();
}

async function preguntar(texto) {
  if (!texto.trim() || ocupado) return;
  agregarNota("yo", `Vos: ${texto}`);
  const { capNuevo, dichos } = await turno(`/api/sesiones/${sid}/mensajes`, { mensaje: texto });
  dichos.forEach((t) => agregarNota("el", t));
  // Si lo escrito hizo avanzar la historia, el libro pasa de hoja igual que con una opción.
  if (capNuevo) {
    cerrarNotas();
    await girarHoja();
  }
  await cargarLibro({ escribir: capNuevo });
}

// --- Eventos ----------------------------------------------------------------------------

document.querySelectorAll("[data-envia]").forEach((b) => (b.onclick = () => !ocupado && hablarConElSapo(b.dataset.envia)));
$("#nueva").onclick = () => !ocupado && hablarConElSapo("/nueva");
$("#ver-partidas").onclick = () => {
  decir("Tus historias están en el estante: tocá el lomo de la que quieras retomar.");
  $("#lomos button")?.focus();
};
$("#form-sapo").onsubmit = (e) => {
  e.preventDefault();
  const texto = $("#entrada-sapo").value.trim();
  if (!texto || ocupado) return;
  $("#entrada-sapo").value = "";
  hablarConElSapo(texto);
};
$("#form-notas").onsubmit = (e) => {
  e.preventDefault();
  const texto = $("#entrada-notas").value;
  $("#entrada-notas").value = "";
  preguntar(texto);
};
document.querySelectorAll("[data-pregunta]").forEach((b) => (b.onclick = () => preguntar(b.dataset.pregunta)));
$("#abrir-notas").onclick = () => ($("#notas").hidden ? abrirNotas() : cerrarNotas());
$("#cerrar-notas").onclick = cerrarNotas;
$("#saltar").onclick = () => escritura?.saltar();
$("#volver").onclick = () => !ocupado && irABiblioteca();
$("#cap-ant").onclick = () => irACapitulo(indice - 1);
$("#cap-sig").onclick = () => irACapitulo(indice + 1);
$("#renombrar").onclick = () => {
  if (ocupado || !libro) return;
  $(".gestion").hidden = true;
  $("#form-renombrar").hidden = false;
  $("#entrada-nombre").value = libro.nombre;
  $("#entrada-nombre").select();
};
$("#form-renombrar").onsubmit = (e) => {
  e.preventDefault();
  const nombre = $("#entrada-nombre").value.trim();
  if (nombre) guardarNombre(nombre);
};
$("#cancelar-nombre").onclick = () => {
  cerrarGestion();
  $("#renombrar").focus();
};
$("#borrar").onclick = () => {
  if (ocupado || !libro) return;
  $(".gestion").hidden = true;
  $("#confirmar-borrado").hidden = false;
  $("#no-borrar").focus();
};
$("#no-borrar").onclick = () => {
  cerrarGestion();
  $("#borrar").focus();
};
$("#si-borrar").onclick = borrarLibro;
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && !$("#notas").hidden) return cerrarNotas();
  // ← → cambian de capítulo salvo que se esté escribiendo en un campo
  if (vista !== "libro" || e.target.closest("input, textarea") || e.altKey || e.ctrlKey || e.metaKey) return;
  if (e.key === "ArrowLeft") irACapitulo(indice - 1);
  if (e.key === "ArrowRight") irACapitulo(indice + 1);
});

irABiblioteca().catch((e) => decir(`No pude conectar con el servidor: ${e.message}`));
