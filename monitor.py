import os, time, json, urllib.request, urllib.parse, base64
from datetime import datetime, timedelta

# --- VARIABLES TELEGRAM ---
TELEGRAM_TOKEN   = os.environ["TELEGRAM_TOKEN"]
TELEGRAM_CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]
TELEGRAM_CHANNEL_ID = os.environ.get('TELEGRAM_CHANNEL_ID')

URL_DIAN          = "https://agendamiento.dian.gov.co/"
MENSAJE_SIN_CITAS = "No se encontraron Especialidades relacionadas"

def log(msg): print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {msg}", flush=True)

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

def click_por_texto(page, texto):
    page.evaluate(f"""
        (() => {{
            const all = Array.from(document.querySelectorAll('*'));
            const el = all.find(e => {{
                const r = e.getBoundingClientRect();
                return r.width > 0 && r.height > 0 && (e.innerText||'').trim().includes('{texto}');
            }});
            if (el) el.dispatchEvent(new MouseEvent('click', {{bubbles:true, cancelable:true}}));
        }})()
    """)

def verificar_citas(page):
    modal_sin_citas = {"detectado": False}

    def on_response(response):
        if "_ModalSinCitas" in response.url:
            modal_sin_citas["detectado"] = True

    page.on("response", on_response)

    log("Cargando página...")
    page.goto(URL_DIAN, wait_until="domcontentloaded", timeout=60000)
    time.sleep(4)

    log("Click Agendar cita...")
    click_por_texto(page, "Agendar cita")
    time.sleep(4)

    log("Click PERSONA NATURAL...")
    click_por_texto(page, "PERSONA NATURAL")
    time.sleep(4)

    log("Click VIDEO...")
    click_por_texto(page, "VIDEO")
    time.sleep(4)

    log("Click Autogestión servicios en línea con NAF...")
    click_por_texto(page, "Autogestión servicios en línea con NAF")
    
    log("⏳ Esperando a que aparezca el campo de Trámite...")
    time.sleep(5)

    # 1. HACER CLIC EN EL CONTENEDOR VISIBLE (#control_204) EN LUGAR DEL SELECT OCULTO
    try:
        log("Haciendo clic en el contenedor visible #control_204...")
        page.locator("#control_204").click(force=True)
    except Exception as e:
        log(f"No se pudo hacer clic en el contenedor: {e}")
        try:
            # Plan B: Clic por JavaScript en el contenedor
            page.evaluate("document.querySelector('#control_204').click()")
        except:
            pass

    # 2. Esperar a que el menú desplegado inyecte las opciones en el HTML tras el clic
    log("⏳ Esperando 4 segundos tras el clic visual...")
    time.sleep(4)

    # 3. Extraer las opciones del <select> ahora que el contenedor fue activado
    textos_opciones = page.evaluate("""
        (() => {
            let selects = Array.from(document.querySelectorAll('select'));
            let todasLasOpciones = [];
            selects.forEach(select => {
                let opciones = Array.from(select.options).map(opt => (opt.text || '').trim());
                if (opciones.length > 0) {
                    todasLasOpciones.push(...opciones);
                }
            });
            return todasLasOpciones;
        })()
    """)

    log(f"📋 Total de opciones extraídas tras el clic: {len(textos_opciones)}")

    opciones_medellin = [op for op in textos_opciones if 'medellin' in op.lower() or 'medellín' in op.lower()]

    if opciones_medellin:
        log(f"✅ ¡Se encontró Medellín!: {opciones_medellin}")
    else:
        log(f"❌ No está Medellín. Muestra de lo leído: {textos_opciones[:10]}")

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
                args=["--no-sandbox","--disable-setuid-sandbox","--disable-dev-shm-usage",
                      "--disable-gpu","--single-process","--no-zygote"]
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
