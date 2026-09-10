import os, time, json, urllib.request
from datetime import datetime, timedelta

# --- VARIABLES TELEGRAM ---
TELEGRAM_TOKEN      = os.environ["TELEGRAM_TOKEN"]
TELEGRAM_CHAT_ID    = os.environ["TELEGRAM_CHAT_ID"]
TELEGRAM_CHANNEL_ID = os.environ.get("TELEGRAM_CHANNEL_ID")

URL_DIAN          = "https://agendamiento.dian.gov.co/"
MENSAJE_SIN_CITAS = "No se encontraron Especialidades relacionadas"

CONCEPTO_A_BUSCAR = "medellín" 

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

def click_seguro(page, texto):
    log(f"Buscando y haciendo clic en '{texto}'...")
    try:
        # Usamos el localizador nativo de Playwright con espera de visibilidad real
        loc = page.get_by_text(texto, exact=False).first
        loc.wait_for(state="visible", timeout=15000)
        loc.scroll_into_view_if_needed()
        loc.click(force=True)
        log(f"   ↳ Clic exitoso en '{texto}'")
    except Exception as e:
        log(f"   ⚠️ Error haciendo clic en '{texto}': {e}")
        raise e

def verificar_citas(page):
    log("Cargando página de la DIAN...")
    page.goto(URL_DIAN, wait_until="domcontentloaded", timeout=60000)
    time.sleep(3)

    click_seguro(page, "Agendar cita")
    time.sleep(3)

    click_seguro(page, "Persona Natural")
    time.sleep(3)

    click_seguro(page, "Videoatención")
    time.sleep(3)

    # El paso crítico que activaba el formulario final
    click_seguro(page, "Autogestión servicios en línea con NAF")
    
    log("⏳ Esperando a que aparezca el campo de selección en el DOM...")
    
    # Esperamos a que aparezca cualquier elemento interactivo de selección o select
    try:
        page.wait_for_selector("select, .customSelect, [id*='control']", state="attached", timeout=15000)
        log("✅ Contenedor de selección detectado.")
    except Exception as e:
        log(f"⚠️ El contenedor de selección no apareció: {e}")

    # Breve pausa para asegurar que el DOM termine de renderizar las opciones internas
    time.sleep(4)

    # Extracción amplia: busca en <select> nativos o en elementos de lista personalizados
    opciones_extraidas = page.evaluate("""
        (() => {
            let todas = [];
            
            // 1. Intentar buscar en <select> tradicionales
            const selects = Array.from(document.querySelectorAll('select'));
            selects.forEach(s => {
                const opts = Array.from(s.options).map(o => (o.text || '').trim()).filter(t => t !== '');
                todas.push(...opts);
            });

            // 2. Si no hay selects o están vacíos, buscar en elementos visuales de listas desplegables
            if (todas.length <= 1) {
                const elementosLista = Array.from(document.querySelectorAll('li, .dropdown-item, .ui-dropdown-item, option'));
                elementosLista.forEach(el => {
                    const txt = (el.innerText || '').trim();
                    if (txt && txt.length > 1) todas.push(txt);
                });
            }

            return Array.from(new Set(todas));
        })()
    """)

    log(f"📋 Total de opciones/textos extraídos: {len(opciones_extraidas)}")
    if opciones_extraidas:
        log(f"🔎 Muestra: {opciones_extraidas[:8]}...")

    opciones_encontradas = [op for op in opciones_extraidas if CONCEPTO_A_BUSCAR.lower() in op.lower().replace('í', 'i')]

    if opciones_encontradas:
        log(f"✅ ¡Se encontró la opción buscada!: {opciones_encontradas}")
    else:
        log(f"❌ La opción '{CONCEPTO_A_BUSCAR}' no está disponible actualmente.")

    hay_concepto = len(opciones_encontradas) > 0
    
    contenido = page.content()
    sin_citas = MENSAJE_SIN_CITAS.lower() in contenido.lower()

    return hay_concepto and not sin_citas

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
                    log(f"🚨 ¡Sí está la opción: {CONCEPTO_A_BUSCAR}!")
                    
                    mensaje_exito = (
                        f"🚨 *¡Opción detectada!*\n\n"
                        f"Entra YA:\n{URL_DIAN}\n\n"
                        f"📌 *Concepto:* {CONCEPTO_A_BUSCAR.capitalize()}\n"
                        f"⚠️ *¡Diligenciar información de forma RÁPIDA!*\n\n"
                        f"_Detectado: {ahora}_"
                    )
                    enviar_telegram(mensaje_exito)
                else:
                    log(f"Monitor ejecutado: No está {CONCEPTO_A_BUSCAR}.")

            except Exception as e:
                log(f"⚠️ Error crítico en ciclo: {e}")
            finally:
                browser.close()
                
        if ciclo < 2:
            log("⏳ Esperando 2 minutos para el siguiente ciclo...")
            time.sleep(120)

    log("✅ Verificación finalizada.")

if __name__ == "__main__":
    main()
