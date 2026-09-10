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
    page.goto(URL_DIAN, wait_until="domcontentloaded", timeout=60000
