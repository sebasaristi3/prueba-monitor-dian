import os, time
from datetime import datetime

URL_DIAN = "https://agendamiento.dian.gov.co/"

def log(msg):
    print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {msg}", flush=True)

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
    log("Cargando página...")
    page.goto(URL_DIAN, wait_until="domcontentloaded", timeout=60000)
    time.sleep(4)

    log("Click Agendar cita...")
    click_por_texto(page, "Agendar cita")
    time.sleep(3)

    log("Click PERSONA NATURAL...")
    click_por_texto(page, "PERSONA NATURAL")
    time.sleep(3)

    log("Click PRESENCIAL...")
    click_por_texto(page, "Presencial")
    time.sleep(3)

    log("Click RUT y orientación TAC...")
    click_por_texto(page, "RUT y orientación TAC")
    
    log("⏳ Esperando 5 segundos a que se cargue la lista...")
    time.sleep(5)

    # Diagnóstico profundo de TODOS los select existentes en el DOM
    radiografia_selects = page.evaluate("""
        (() => {
            let selects = Array.from(document.querySelectorAll('select'));
            return selects.map((sel, index) => {
                let opciones = Array.from(sel.options).map(opt => (opt.text || '').trim());
                return {
                    indice: index,
v                     id: sel.id || 'sin-id',
                    clases: sel.className || 'sin-clase',
                    total_opciones: opciones.length,
                    opciones: opciones
                };
            });
        })()
    """)

    log(f" radiografía de todos los <select> encontrados en la página:")
    for item in radiografia_selects:
        log(f"   - Select [{item['indice']}] ID: '{item['id']}' | Clases: '{item['clases']}' | Opciones: {item['opciones']}")

    # También revisamos si las opciones están pintadas en elementos visuales de lista (li / div) por si es un componente personalizado
    elementos_visuales = page.evaluate("""
        (() => {
            let items = Array.from(document.querySelectorAll('ul li, .dropdown-item, .ui-dropdown-item'));
            return items.map(el => el.innerText.trim()).filter(t => t.length > 0);
        })()
    """)
    log(f"🔎 [DIAGNÓSTICO VISUAL] Elementos de lista encontrados en pantalla: {elementos_visuales[:10]}")

def main():
    from playwright.sync_api import sync_playwright
    
    log("🤖 Iniciando diagnóstico de selectores...")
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
            verificar_citas(page)
        except Exception as e:
            log(f"⚠️ Error en ejecución: {e}")
        finally:
            browser.close()

    log("✅ Diagnóstico de selectores finalizado.")

if __name__ == "__main__":
    main()
