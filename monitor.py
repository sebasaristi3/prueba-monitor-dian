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
    
    log("⏳ Esperando 4 segundos a que aparezca el campo Trámite...")
    time.sleep(4)

    # HACEMOS CLIC EN EL CONTENEDOR DE TRÁMITE PARA ABRIRLO
    log("Haciendo clic en la caja desplegable de 'Trámite'...")
    page.evaluate("""
        (() => {
            // Buscamos el elemento que contenga la etiqueta "Trámite" o su caja de selección asociada
            const labels = Array.from(document.querySelectorAll('*'));
            const tramitLabel = labels.find(e => (e.innerText || '').trim() === 'Trámite');
            if (tramitLabel) {
                // Buscamos el contenedor o select más cercano debajo de la etiqueta Trámite
                const contenedor = tramitLabel.nextElementSibling || tramitLabel.parentElement.querySelector('select, .customSelect, div');
                if (contenedor) contenedor.click();
            }
            // Plan de respaldo: hacer clic en cualquier select visible que tenga más de 1 opción
            const selects = Array.from(document.querySelectorAll('select'));
            selects.forEach(s => {
                if (s.options.length <= 2) {
                    s.click();
                }
            });
        })()
    """)
    
    log("⏳ Esperando 2 segundos tras abrir el menú...")
    time.sleep(2)

    # Diagnóstico profundo de todos los select y elementos visuales tras la apertura
    radiografia = page.evaluate("""
        (() => {
            let selects = Array.from(document.querySelectorAll('select'));
            return selects.map((sel, index) => {
                let opciones = Array.from(sel.options).map(opt => (opt.text || '').trim());
                return {
                    indice: index,
                    id: sel.id || 'sin-id',
                    clases: sel.className || 'sin-clase',
                    opciones: opciones
                };
            });
        })()
    """)

    log("Radiografía de selects tras abrir el menú:")
    for item in radiografia:
        log(f"   - Select [{item['indice']}] Clases: '{item['clases']}' | Opciones: {item['opciones']}")

    # Capturamos también cualquier elemento de lista flotante (li / div) que haya aparecido en pantalla
    elementos_visuales = page.evaluate("""
        (() => {
            let items = Array.from(document.querySelectorAll('li, .dropdown-item, .ui-dropdown-item, option'));
            return items.map(el => el.innerText.trim()).filter(t => t.length > 0);
        })()
    """)
    log(f"🔎 [DIAGNÓSTICO VISUAL] Textos encontrados en elementos de lista: {elementos_visuales}")

def main():
    from playwright.sync_api import sync_playwright
    
    log("🤖 Iniciando prueba con apertura de menú...")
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

    log("✅ Prueba finalizada.")

if __name__ == "__main__":
    main()
