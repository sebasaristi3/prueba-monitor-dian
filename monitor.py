import os, time, json, urllib.request
from datetime import datetime, timedelta

# --- VARIABLES TELEGRAM ---
TELEGRAM_TOKEN      = os.environ["TELEGRAM_TOKEN"]
TELEGRAM_CHAT_ID    = os.environ["TELEGRAM_CHAT_ID"]
TELEGRAM_CHANNEL_ID = os.environ.get("TELEGRAM_CHANNEL_ID")

URL_DIAN          = "https://agendamiento.dian.gov.co/"
MENSAJE_SIN_CITAS = "No se encontraron Especialidades relacionadas"


def log(msg):
    print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {msg}", flush=True)


def enviar_telegram(texto):
    chats_destino = [TELEGRAM_CHAT_ID]
    if TELEGRAM_CHANNEL_ID:
        chats_destino.append(TELEGRAM_CHANNEL_ID)
    for chat in chats_destino:
        payload = json.dumps({
            "chat_id": chat,
            "text": texto,
            "parse_mode": "Markdown"
        }).encode()

        req = urllib.request.Request(
            f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage",
            data=payload,
            headers={"Content-Type": "application/json"}
        )

        try:
            urllib.request.urlopen(req, timeout=10)
        except Exception as e:
            print(f"Error enviando mensaje a {chat}: {e}")


def click_por_texto(page, texto, timeout=15000):
    """
    Click robusto con los localizadores nativos de Playwright.

    La versión anterior buscaba el elemento UNA sola vez con
    querySelectorAll('*') y disparaba un evento 'click' sintético con
    dispatchEvent: si el elemento todavía no existía en el DOM en ese
    instante (muy probable en una SPA que tarda en renderizar), la función
    simplemente no hacía nada y NO avisaba del fallo. Por eso el log
    mostraba "Click X..." en cada paso aunque el clic real nunca hubiera
    ocurrido, y todos los pasos siguientes corrían sobre la pantalla
    equivocada.

    Esta versión:
      - Espera hasta `timeout` ms a que el texto exista y sea visible.
      - Si no aparece, lanza una excepción real que sí queda en los logs.
      - Hace scroll y un clic "de verdad" (hover + mousedown + mouseup),
        que es lo que necesitan frameworks tipo Angular/PrimeNG (que es lo
        que parece usar este sitio) para disparar sus manejadores internos.
    """
    locator = page.get_by_text(texto, exact=False).first
    locator.wait_for(state="visible", timeout=timeout)
    locator.scroll_into_view_if_needed()
    try:
        locator.click(timeout=timeout)
    except Exception as e:
        log(f"⚠️ Click normal falló en '{texto}' ({e}); reintentando con force=True")
        locator.click(timeout=timeout, force=True)
    log(f"   ↳ click en '{texto}' confirmado")


def obtener_opciones_tramite(page, timeout=15000):
    """
    Busca específicamente el <select> del campo "Trámite" y devuelve la
    lista de textos de sus <option>.

    Estrategia (de más a menos específica):
      1. Buscar un <select> cuyo contenedor visible tenga la palabra
         "trámite"/"tramite" en su texto. Esto no depende de IDs generados
         dinámicamente como '#control_204', que pueden cambiar si el
         formulario se vuelve a publicar en la plataforma de la DIAN.
      2. Si no se encuentra por texto del contenedor, usar como respaldo el
         selector conocido de tus intentos anteriores ('#control_204 select'
         o 'select.customSelect').
      3. Si tampoco, tomar el primer <select> visible de la página.
    """
    try:
        page.wait_for_selector("select", state="attached", timeout=timeout)
    except Exception:
        log("⚠️ Ningún <select> apareció en el DOM dentro del tiempo esperado.")
        return []

    # Pequeña espera adicional: algunos formularios pintan el <select> vacío
    # primero y lo pueblan con las <option> un instante después.
    page.wait_for_timeout(1500)

    resultado = page.evaluate(
        """() => {
            const norm = s => (s || '').toLowerCase();
            const candidatos = Array.from(document.querySelectorAll('select'));

            // 1) Buscar por texto "trámite" en el contenedor cercano
            let elegido = candidatos.find(sel => {
                const contenedor = sel.closest('div, fieldset, li') || sel.parentElement;
                const texto = norm(contenedor ? contenedor.innerText : '');
                return texto.includes('tramite') || texto.includes('trámite');
            });

            // 2) Respaldo: selectores usados en intentos anteriores
            if (!elegido) {
                elegido = document.querySelector('#control_204 select')
                       || document.querySelector('select.customSelect');
            }

            // 3) Último respaldo: primer select visible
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


def verificar_citas(page):
    modal_sin_citas = {"detectado": False}

    def on_response(response):
        if "_ModalSinCitas" in response.url:
            modal_sin_citas["detectado"] = True

    page.on("response", on_response)

    log("Cargando página...")
    page.goto(URL_DIAN, wait_until="domcontentloaded", timeout=60000)
    page.wait_for_timeout(3000)

    log("Click Agendar cita...")
    click_por_texto(page, "Agendar cita")

    log("Click PERSONA NATURAL...")
    click_por_texto(page, "PERSONA NATURAL")

    log("Click VIDEO...")
    click_por_texto(page, "VIDEO")

    log("Click Autogestión servicios en línea con NAF...")
    click_por_texto(page, "Autogestión servicios en línea con NAF")

    log("Buscando el select de Trámite y leyendo sus opciones...")
    opciones = obtener_opciones_tramite(page)
    log(f"📋 Total de opciones encontradas en 'Trámite': {len(opciones)}")
    if opciones:
        log(f"🔎 Opciones: {opciones}")

    opciones_medellin = [
        op for op in opciones
        if "medellin" in op.lower() or "medellín" in op.lower()
    ]

    if opciones_medellin:
        log(f"✅ ¡Opciones de Medellín encontradas!: {opciones_medellin}")
    else:
        log("❌ No se encontró ninguna opción de Medellín en el campo Trámite.")

    contenido = page.content()
    page.remove_listener("response", on_response)

    hay_medellin = len(opciones_medellin) > 0
    sin_citas = MENSAJE_SIN_CITAS.lower() in contenido.lower() or modal_sin_citas["detectado"]

    return hay_medellin and not sin_citas


def main():
    from playwright.sync_api import sync_playwright

    for ciclo in range(3):
        ahora = (datetime.utcnow() - timedelta(hours=5)).strftime('%d/%m/%Y %H:%M:%S')
        log(f"🤖 Verificación iniciada (Ciclo {ciclo + 1}/3) — {ahora}")

        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=True,
                args=["--no-sandbox", "--disable-setuid-sandbox", "--disable-dev-shm-usage",
                      "--disable-gpu", "--single-process", "--no-zygote"]
            )
            page = browser.new_context(
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0.0.0 Safari/537.36",
                viewport={"width": 1280, "height": 800}
            ).new_page()

            try:
                hay_citas = verificar_citas(page)
                if hay_citas:
                    log("🚨 ¡Sí está la opción Medellín!")

                    mensaje_exito = (
                        f"🚨 *Si esta la opción Medellín*\n\n"
                        f"Entra YA:\n{URL_DIAN}\n\n"
                        f"📌 *Trámite:* Autogestión servicios en línea con NAF\n"
                        f"⚠️ *¡Diligenciar información de forma RÁPIDA!*\n\n"
                        f"_Detectado: {ahora}_"
                    )
                    enviar_telegram(mensaje_exito)
                else:
                    log("❌ No está disponible Medellín.")

            except Exception as e:
                log(f"⚠️ Error: {e}")
            finally:
                browser.close()

        if ciclo < 2:
            log("⏳ Esperando 2 minutos para el siguiente ciclo...")
            time.sleep(120)

    log("✅ Verificación de los 3 ciclos finalizada.")


if __name__ == "__main__":
    main()
