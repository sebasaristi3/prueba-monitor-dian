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
    estado = {
        "modal_detectado": False,
        "ciudades_interceptadas": ""
    }

    def on_response(response):
        # 1. Detectar modal de error genérico
        if "_ModalSinCitas" in response.url:
            estado["modal_detectado"] = True
            
        # 2. LA MAGIA: Interceptar CUALQUIER respuesta JSON/HTML que envíe el servidor de la DIAN tras los clics
        if response.request.resource_type in ["fetch", "xhr"]:
            try:
                body = response.text()
                if body:
                    # Guardamos todo el texto crudo que llega del servidor
                    estado["ciudades_interceptadas"] += body.lower()
            except: pass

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
    
    # Pausa crítica: Damos tiempo a que la red capture la respuesta con las ciudades
    log("⏳ Escuchando peticiones de red por 8 segundos...")
    time.sleep(8)
    
    page.remove_listener("response", on_response)
    contenido = page.content()

    # Evaluación: Buscamos Medellín tanto en la red interceptada como en el HTML de respaldo
    texto_evaluar = estado["ciudades_interceptadas"] + contenido.lower()
    
    hay_medellin = "medellín" in texto_evaluar or "medellin" in texto_evaluar
    
    if hay_medellin:
        log("✅ ¡Medellín detectado exitosamente (Vía Intercepción/HTML)!")
    else:
        log("❌ Medellín no está en las opciones cargadas por el servidor.")

    sin_citas = MENSAJE_SIN_CITAS.lower() in contenido.lower() or estado["modal_detectado"]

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
                    # mensaje_prueba = f"🧪 *PRUEBA DIAN*\nMonitor ejecutándose correctamente (No está la opción Medellín).\n\n_Verificado: {ahora}_"
                    # enviar_telegram(mensaje_prueba)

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
