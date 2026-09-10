import os, time, json, urllib.request
from datetime import datetime, timedelta

# --- VARIABLES TELEGRAM ---
TELEGRAM_TOKEN      = os.environ["TELEGRAM_TOKEN"]
TELEGRAM_CHAT_ID    = os.environ["TELEGRAM_CHAT_ID"]
TELEGRAM_CHANNEL_ID = os.environ.get("TELEGRAM_CHANNEL_ID")

URL_DIAN          = "https://agendamiento.dian.gov.co/"
MENSAJE_SIN_CITAS = "No se encontraron Especialidades relacionadas"

# Palabra clave que deseas buscar en las opciones (puede ser ciudad, trámite, etc.)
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

def click_por_texto(page, texto):
    # Función que ya comprobamos que logra avanzar los pasos correctamente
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
    log("Cargando página de la DIAN...")
    page.goto(URL_DIAN, wait_until="domcontentloaded", timeout=60000)
    time.sleep(3)

    log("Click Agendar cita...")
    click_por_texto(page, "Agendar cita")
    time.sleep(3)

    log("Click PERSONA NATURAL...")
    click_por_texto(page, "PERSONA NATURAL")
    time.sleep(3)

    log("Click VIDEO...")
    click_por_texto(page, "VIDEO")
    time.sleep(3)

    log("Click Autogestión servicios en línea con NAF...")
    click_por_texto(page, "Autogestión servicios en línea con NAF")

    log("⏳ Esperando a que el servidor pueble las opciones en la lista (esperando más de 5)...")
    
    # NUEVA LÓGICA: Esperamos hasta que exista un <select> con más de 5 opciones.
    # Esto garantiza que el servidor ya inyectó la información dinámica completa.
    try:
        page.wait_for_function("""
            () => {
                const selects = Array.from(document.querySelectorAll('select'));
                // Retorna true solo cuando encuentra una lista con más de 5 opciones
                return selects.some(s => s.options.length > 5);
            }
        """, timeout=15000)
        log("✅ Las opciones dinámicas se han poblado en el DOM.")
    except Exception:
        log("⚠️ Tiempo de espera agotado. La lista no se pobló con más de 5 opciones.")

    # Extraemos el texto de la lista poblada
    opciones_extraidas = page.evaluate("""
        (() => {
            const selects = Array.from(document.querySelectorAll('select'));
            let todas = [];
            for (let s of selects) {
                // Buscamos el select que tiene la data inyectada (más de 5 opciones)
                if (s.options.length > 5) {
                    todas = Array.from(s.options).map(o => (o.text || '').trim()).filter(t => t !== '');
                    break; 
                }
            }
            return todas;
        })()
    """)

    log(f"📋 Total de opciones extraídas: {len(opciones_extraidas)}")
    if opciones_extraidas:
        log(f"🔎 Muestra de opciones: {opciones_extraidas[:5]}...")

    # Buscamos el concepto general (ignorando mayúsculas/tildes)
    opciones_encontradas = [op for op in opciones_extraidas if CONCEPTO_A_BUSCAR.lower() in op.lower().replace('í', 'i')]

    if opciones_encontradas:
        log(f"✅ ¡Se encontró el concepto buscado!: {opciones_encontradas}")
    else:
        log(f"❌ El concepto '{CONCEPTO_A_BUSCAR}' no está disponible en las opciones actuales.")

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
                log(f"⚠️ Error en ciclo: {e}")
            finally:
                browser.close()
                
        if ciclo < 2:
            log("⏳ Esperando 2 minutos para el siguiente ciclo...")
            time.sleep(120)

    log("✅ Verificación finalizada.")

if __name__ == "__main__":
    main()
