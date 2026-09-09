import os, time, json, urllib.request, urllib.parse, base64
from datetime import datetime, timedelta

# --- VARIABLES TELEGRAM ---
TELEGRAM_TOKEN   = os.environ["TELEGRAM_TOKEN"]
TELEGRAM_CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]
TELEGRAM_CHANNEL_ID = os.environ.get('TELEGRAM_CHANNEL_ID')

# --- VARIABLES TWILIO (WHATSAPP) ---
# TWILIO_SID = os.environ.get("TWILIO_ACCOUNT_SID")
# TWILIO_TOKEN = os.environ.get("TWILIO_AUTH_TOKEN")
# TWILIO_FROM = os.environ.get("TWILIO_FROM")
# WHATSAPP_TO = os.environ.get("WHATSAPP_TO")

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

# def enviar_whatsapp(texto):
#     if not TWILIO_SID or not TWILIO_TOKEN: return
#     
#     url = f"https://api.twilio.com/2010-04-01/Accounts/{TWILIO_SID}/Messages.json"
#     
#     data = urllib.parse.urlencode({
#         'To': WHATSAPP_TO,
#         'From': TWILIO_FROM,
#         'Body': texto
#     }).encode()
#     
#     auth_string = f"{TWILIO_SID}:{TWILIO_TOKEN}"
#     auth_base64 = base64.b64encode(auth_string.encode('ascii')).decode('ascii')
#     
#     req = urllib.request.Request(url, data=data)
#     req.add_header('Authorization', f'Basic {auth_base64}')
#     
#     try:
#         urllib.request.urlopen(req, timeout=10)
#         log("✅ Mensaje enviado por WhatsApp")
#     except Exception as e:
#         log(f"⚠️ Error enviando WhatsApp: {e}")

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
    time.sleep(5)

    log("Desplegando opciones del campo Trámite...")
    
    # 1. Forzar apertura de la lista en la página principal y en cualquier iframe
    page.evaluate("""
        (() => {
            // Función para hacer clic en el desplegable
            const abrirSelect = (doc) => {
                const elementos = Array.from(doc.querySelectorAll('select, .select2-selection, [role="combobox"], div[id*="Trámite"], div[id*="Tramite"]'));
                elementos.forEach(el => {
                    el.dispatchEvent(new MouseEvent('mousedown', {bubbles: true}));
                    el.dispatchEvent(new MouseEvent('click', {bubbles: true}));
                });
            };
            
            abrirSelect(document);
            
            // Buscar también dentro de los iframes
            const iframes = Array.from(document.querySelectorAll('iframe'));
            iframes.forEach(iframe => {
                try {
                    if (iframe.contentDocument) abrirSelect(iframe.contentDocument);
                } catch(e) {}
            });
        })()
    """)
    
    time.sleep(4) # Tiempo clave para que se rendericen los ítems en pantalla

    # 2. Extracción exhaustiva de opciones en todo el DOM e iframes
    opciones = page.evaluate("""
        (() => {
            let lista = [];
            const extraer = (doc) => {
                const els = Array.from(doc.querySelectorAll('option, li, .select2-results__option, [role="option"]'));
                els.forEach(e => {
                    const txt = (e.innerText || e.textContent || '').trim();
                    if (txt) lista.push(txt);
                });
            };

            extraer(document);

            const iframes = Array.from(document.querySelectorAll('iframe'));
            iframes.forEach(iframe => {
                try {
                    if (iframe.contentDocument) extraer(iframe.contentDocument);
                } catch(e) {}
            });

            return lista;
        })()
    """)

    # 3. Registrar opciones detectadas para diagnóstico en Railway
    log(f"📋 Total de opciones capturadas: {len(opciones)}")
    if opciones:
        # Mostrar algunas opciones filtradas para verificar en los logs
        muestra = [op for op in opciones if any(c in op.lower() for c in ['medellin', 'medellín', 'bogotá', 'cali'])][:5]
        log(f"🔎 Muestra de ciudades encontradas: {muestra}")

    # 4. Evaluación flexible: Busca 'medellin' o 'medellín' en las opciones o en todo el HTML
    contenido = page.content()
    page.remove_listener("response", on_response)

    hay_medellin = any("medellin" in op.lower() or "medellín" in op.lower() for op in opciones) or \
                   ("medellín" in contenido.lower() or "medellin" in contenido.lower())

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
                    
                    # --- 1. MENSAJE PARA TELEGRAM ---
                    mensaje_exito = (
                        f"🚨 *Si esta la opción Medellín*\n\n"
                        f"Entra YA:\n{URL_DIAN}\n\n"
                        f"📌 *Trámite:* Autogestión servicios en línea con NAF\n"
                        f"⚠️ *¡Diligenciar información de forma RÁPIDA!*\n\n"
                        f"_Detectado: {ahora}_"
                    )
                    enviar_telegram(mensaje_exito)
                    
                    # --- 2. MENSAJE PARA WHATSAPP ---
                    # mensaje_wa = f"Your appointment is coming up on Medellín at {URL_DIAN}"
                    # enviar_whatsapp(mensaje_wa)
                    
                else:
                    log("❌ No está disponible Medellín.")
                    
                    # =================================================================
                    # 🛠️ MODO PRUEBA: Notificaciones cuando NO está Medellín.
                    # Descomentar estas líneas si deseas probar el envío de mensajes.
                    # =================================================================
                    # mensaje_prueba = f"🧪 *PRUEBA DIAN*\nMonitor ejecutándose correctamente (No está la opción Medellín).\n\n_Verificado: {ahora}_"
                    # enviar_telegram(mensaje_prueba)
                    # enviar_whatsapp("Prueba Monitor DIAN: Ejecutando sin opción Medellín.")
                    # =================================================================

            except Exception as e:
                log(f"⚠️ Error: {e}")
                try: enviar_telegram(f"⚠️ *Error monitor DIAN*\n`{str(e)[:200]}`")
                except: pass
            finally:
                browser.close()
                
        if ciclo < 2:
            log("⏳ Esperando 2 minutos para el siguiente ciclo...")
            time.sleep(120)

    log("✅ Verificación de los 3 ciclos finalizada.")

if __name__ == "__main__":
    main()
