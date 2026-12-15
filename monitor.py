import os, re, time, json, unicodedata, urllib.request, urllib.error
from datetime import datetime, timedelta

URL_DIAN = "https://agendamiento.dian.gov.co/"

HEADLESS = os.environ.get("HEADLESS", "false").lower() != "false"
SLOW_MO  = int(os.environ.get("SLOW_MO", "300"))

TELEGRAM_TOKEN_MEDELLIN     = os.environ["TELEGRAM_TOKEN_MEDELLIN"]
TELEGRAM_CHANNEL_MEDELLIN   = os.environ["TELEGRAM_CHANNEL_MEDELLIN"]
TELEGRAM_TOKEN_BOGOTA       = os.environ["TELEGRAM_TOKEN_BOGOTA"]
TELEGRAM_CHANNEL_BOGOTA     = os.environ["TELEGRAM_CHANNEL_BOGOTA"]
TELEGRAM_TOKEN_CALI         = os.environ["TELEGRAM_TOKEN_CALI"]
TELEGRAM_CHANNEL_CALI       = os.environ["TELEGRAM_CHANNEL_CALI"]
TELEGRAM_TOKEN_BUCARAMANGA  = os.environ["TELEGRAM_TOKEN_BUCARAMANGA"]
TELEGRAM_CHANNEL_BUCARAMANGA = os.environ["TELEGRAM_CHANNEL_BUCARAMANGA"]
TELEGRAM_TOKEN_MANIZALES    = os.environ.get("TELEGRAM_TOKEN_MANIZALES")
TELEGRAM_CHANNEL_MANIZALES  = os.environ.get("TELEGRAM_CHANNEL_MANIZALES")

# Reglas: (ciudad a buscar -- SIN tildes, ver quitar_tildes() -- token del bot,
# canal al que avisar). Cada ciudad tiene su propio bot de Telegram. Agregar
# una ciudad nueva es solo sumar otra tupla a esta lista + sus 2 env vars.
REGLAS_NOTIFICACION = [
    ("medellin",    TELEGRAM_TOKEN_MEDELLIN,    TELEGRAM_CHANNEL_MEDELLIN),
    ("bogota",      TELEGRAM_TOKEN_BOGOTA,      TELEGRAM_CHANNEL_BOGOTA),
    ("cali",        TELEGRAM_TOKEN_CALI,        TELEGRAM_CHANNEL_CALI),
    ("bucaramanga", TELEGRAM_TOKEN_BUCARAMANGA, TELEGRAM_CHANNEL_BUCARAMANGA),
]
if TELEGRAM_TOKEN_MANIZALES and TELEGRAM_CHANNEL_MANIZALES:
    REGLAS_NOTIFICACION.append(("manizales", TELEGRAM_TOKEN_MANIZALES, TELEGRAM_CHANNEL_MANIZALES))

def quitar_tildes(s):
    """Convierte 'Medellín'/'Bogotá' a 'medellin'/'bogota' para poder
    comparar sin importar si el sitio trae o no la tilde."""
    return ''.join(c for c in unicodedata.normalize('NFD', s) if unicodedata.category(c) != 'Mn')


# La opción debe traer la ciudad Y al menos una de estas palabras (sin tildes,
# en minúscula; se acepta singular o plural). Antes la opción era "Solicitud de
# devolución y/o compensación persona natural"; ahora incluye "Vehículos
# eléctricos o Híbridos", y solo esas deben disparar la alerta.
PALABRAS_CLAVE = ["vehiculo", "electrico", "hibrido"]


def tiene_palabra_clave(opcion):
    texto = quitar_tildes(opcion.lower())
    return any(re.search(rf"\b{k}s?\b", texto) for k in PALABRAS_CLAVE)


def coincide_ciudad(ciudad, opcion):
    """True si la opción trae la ciudad como PALABRA COMPLETA (sin importar tildes
    ni mayúsculas) Y además alguna palabra clave de PALABRAS_CLAVE."""
    texto = quitar_tildes(opcion.lower())
    if re.search(rf"\b{re.escape(ciudad)}\b", texto) is None:
        return False
    return tiene_palabra_clave(opcion)


def escapar_markdown(texto):
    """Telegram (Markdown clásico) responde HTTP 400 si el texto trae _ * ` [ sin
    cerrar. Los nombres de trámite ahora son largos y pueden traerlos."""
    return re.sub(r"([_*`\[])", r"\\\1", texto)


def log(msg):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


def enviar_telegram(token, chat_id, texto):
    payload = json.dumps({
        "chat_id": chat_id,
        "text": texto,
        "parse_mode": "Markdown"
    }).encode()
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{token}/sendMessage",
        data=payload,
        headers={"Content-Type": "application/json"}
    )
    try:
        urllib.request.urlopen(req, timeout=10)
        log(f"   📨 Enviado a canal {chat_id}")
    except urllib.error.HTTPError as e:
        # El cuerpo de la respuesta trae el motivo REAL que da Telegram
        # (p. ej. "chat not found", "bot was blocked", falta de permisos...).
        # str(e) por sí solo no lo incluye, por eso lo leemos aparte.
        cuerpo = e.read().decode(errors="replace")
        log(f"   ⚠️ Error enviando a {chat_id}: HTTP {e.code} -> {cuerpo}")
    except Exception as e:
        log(f"   ⚠️ Error enviando a {chat_id}: {e}")


def click_por_texto(page, texto, timeout=20000):
    """
    Busca, entre TODOS los elementos que contienen el texto, el que esté
    REALMENTE visible (tamaño > 0, sin display:none/visibility:hidden, con
    offsetParent), y le hace clic. Reintenta en un bucle cada 300ms hasta
    encontrar uno visible o agotar el tiempo.

    Por qué la versión anterior (get_by_text().first) no servía en este
    sitio en particular: existe un <span>Agendar cita</span> OCULTO (texto
    solo para accesibilidad/lectores de pantalla) que aparece en el DOM
    antes que la tarjeta visible con el mismo texto. Playwright siempre
    agarraba ese span oculto como "el primero" y se quedaba esperando a que
    se volviera visible -- cosa que nunca iba a pasar, porque está oculto a
    propósito, no por lentitud de carga. Por eso el error salía justo a los
    20000ms con "37 x locator resolved to hidden <span>".
    """
    log(f"Buscando '{texto}' (visible)...")
    inicio = time.time()
    elemento = None

    while (time.time() - inicio) * 1000 < timeout:
        handle = page.evaluate_handle(
            """(texto) => {
                const normalizar = s => (s || '').replace(/\\s+/g, ' ').trim().toLowerCase();
                const buscado = normalizar(texto);
                const candidatos = Array.from(document.querySelectorAll('*')).filter(e => {
                    // innerText inserta saltos de línea entre elementos de bloque
                    // (p. ej. "Persona" y "Natural" en líneas separadas se leen
                    // como "Persona\\nNatural"). Normalizamos todo a espacios
                    // simples antes de comparar, y sin distinguir mayúsculas.
                    const t = normalizar(e.innerText || e.textContent);
                    if (!t.includes(buscado)) return false;
                    const r = e.getBoundingClientRect();
                    const style = window.getComputedStyle(e);
                    return r.width > 0 && r.height > 0
                        && style.visibility !== 'hidden'
                        && style.display !== 'none'
                        && e.offsetParent !== null;
                });
                // Preferimos el más pequeño de los visibles (el más específico),
                // para no terminar haciendo click en un contenedor gigante que
                // también matchea por tener el texto en su interior.
                candidatos.sort((a, b) => {
                    const ra = a.getBoundingClientRect(), rb = b.getBoundingClientRect();
                    return (ra.width * ra.height) - (rb.width * rb.height);
                });
                return candidatos[0] || null;
            }""",
            texto,
        )
        elemento = handle.as_element()
        if elemento is not None:
            break
        page.wait_for_timeout(300)

    if elemento is None:
        raise TimeoutError(f"No se encontró ningún elemento VISIBLE con el texto '{texto}' en {timeout}ms")

    elemento.scroll_into_view_if_needed()
    try:
        elemento.click(timeout=5000)
    except Exception as e:
        log(f"   ⚠️ Click normal falló en '{texto}' ({e}); reintentando con force=True")
        elemento.click(timeout=5000, force=True)
    log(f"   ✅ click en '{texto}' confirmado")


def obtener_opciones_tramite(page, timeout=15000):
    """
    Busca el <select> del campo "Trámite" (identificándolo por el texto
    "trámite" en su contenedor, para no depender de IDs que puedan cambiar)
    y devuelve la lista de textos de sus <option>.
    """
    try:
        page.wait_for_selector("select", state="attached", timeout=timeout)
    except Exception:
        log("⚠️ Ningún <select> apareció en el DOM dentro del tiempo esperado.")
        return []

    # Pequeña espera adicional: el <select> puede pintarse vacío primero y
    # poblarse con las <option> un instante después.
    page.wait_for_timeout(1500)

    resultado = page.evaluate(
        """() => {
            const norm = s => (s || '').toLowerCase();
            const candidatos = Array.from(document.querySelectorAll('select'));

            let elegido = candidatos.find(sel => {
                const contenedor = sel.closest('div, fieldset, li') || sel.parentElement;
                const texto = norm(contenedor ? contenedor.innerText : '');
                return texto.includes('tramite') || texto.includes('trámite');
            });

            if (!elegido) {
                elegido = candidatos.find(s => s.offsetParent !== null) || candidatos[0];
            }
            if (!elegido) return { encontrado: false, opciones: [] };

            return {
                encontrado: true,
                opciones: Array.from(elegido.options)
                    .map(o => (o.text || o.innerText || '').trim())
                    .filter(t => t !== '')
            };
        }"""
    )

    if not resultado.get("encontrado"):
        log("❌ No se pudo identificar el <select> de Trámite en la página.")
        return []

    return resultado["opciones"]


def main():
    from playwright.sync_api import sync_playwright

    CICLOS = 3
    ESPERA_ENTRE_CICLOS = 120  # segundos, igual que en la versión que ya corre en Railway

    for ciclo in range(CICLOS):
        log(f"🤖 Verificación iniciada (Ciclo {ciclo + 1}/{CICLOS})")

        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=HEADLESS,
                slow_mo=SLOW_MO,
                args=["--no-sandbox", "--disable-setuid-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]
            )
            page = browser.new_context(
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0.0.0 Safari/537.36",
                viewport={"width": 1280, "height": 800}
            ).new_page()

            try:
                log("Cargando página...")
                page.goto(URL_DIAN, wait_until="domcontentloaded", timeout=60000)

                click_por_texto(page, "Agendar cita")
                click_por_texto(page, "PERSONA NATURAL")
                click_por_texto(page, "VIDEO")
                click_por_texto(page, "DEVOLUCIONES")

                log("Leyendo opciones del campo Trámite...")
                opciones = obtener_opciones_tramite(page)
                log(f"📋 Total de opciones encontradas: {len(opciones)}")
                for op in opciones:
                    log(f"   - {op}")

                ahora = (datetime.utcnow() - timedelta(hours=5)).strftime('%d/%m/%Y %H:%M:%S')

                log("Buscando coincidencias para notificar...")
                for ciudad, token, canal in REGLAS_NOTIFICACION:
                    coincidencias = [op for op in opciones if coincide_ciudad(ciudad, op)]
                    if coincidencias:
                        log(f"✅ Coincidencia para '{ciudad}': {coincidencias}")
                        mensaje = (
                            f"🚨 *¡HAY CITAS EN LA DIAN!*\n\n"
                            f"Entra YA:\n{URL_DIAN}\n\n"
                            f"📌 *Paso a paso:*\n"
                            f"Agendar Cita -> Persona Natural -> Video Atención -> Devoluciones -> "
                            f"Seleccionar ciudad en lista desplegable del campo Trámite -> Siguiente -> "
                            f"Seleccionar fecha y hora -> Resolver Captcha + agregar cedula + aceptar "
                            f"condiciones -> Siguiente.\n\n"
                            f"🏙️ *Opción(es) encontrada(s):*\n" + "\n".join(escapar_markdown(c) for c in coincidencias) + "\n\n"
                            f"⚠️ *¡Diligenciar información de forma RÁPIDA!*\n\n"
                            f"_Detectado: {ahora}_"
                        )
                        enviar_telegram(token, canal, mensaje)
                    else:
                        ignoradas = [op for op in opciones
                                     if re.search(rf"\b{re.escape(ciudad)}\b", quitar_tildes(op.lower()))]
                        if ignoradas:
                            log(f"❌ '{ciudad}' aparece pero SIN palabras clave (se ignora): {ignoradas}")
                        else:
                            log(f"❌ Sin coincidencia para '{ciudad}'")

                # input() se salta en Railway: ahí no hay teclado/terminal esperando,
                # y dejar un input() bloqueado significaría que el proceso nunca
                # termina. Solo es útil cuando corres esto tú mismo en local.
                if not HEADLESS:
                    input("Presiona Enter para cerrar el navegador...")

            except Exception as e:
                log(f"❌ Error: {e}")
                if not HEADLESS:
                    input("Presiona Enter para cerrar el navegador...")
            finally:
                browser.close()

        if ciclo < CICLOS - 1:
            log(f"⏳ Esperando {ESPERA_ENTRE_CICLOS} segundos para el siguiente ciclo...")
            time.sleep(ESPERA_ENTRE_CICLOS)

    log("✅ Verificación finalizada.")


if __name__ == "__main__":
    main()
