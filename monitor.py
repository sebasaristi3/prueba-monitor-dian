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
    
    # Damos un respiro prudente para que Angular pinte el último bloque del formulario
    log("⏳ Esperando 5 segundos a que aparezca el campo de Trámite...")
    time.sleep(5)

    log("🖱️ Intentando abrir el desplegable de Trámite...")
    try:
        # Buscamos el texto "Trámite:" y hacemos clic en el elemento interactivo más cercano (la caja de selección)
        caja_tramite = page.locator("text=Trámite:").locator("xpath=following::*").first
        caja_tramite.click(force=True, timeout=5000)
        log("   ↳ ¡Clic ejecutado en el campo de Trámite!")
    except Exception as e:
        log(f"   ⚠️ Falló el clic directo, intentando por coordenadas de respaldo: {e}")
        # Respaldo por coordenadas exactas buscando la palabra Trámite
        page.evaluate("""
            (() => {
                const els = Array.from(document.querySelectorAll('*'));
                const el = els.find(e => (e.innerText || '').trim() === 'Trámite:');
                if (el) {
                    const r = el.getBoundingClientRect();
                    // Simulamos clic justo debajo de la etiqueta
                    const clickEvent = new MouseEvent('click', {
                        view: window,
                        bubbles: true,
                        cancelable: true,
                        clientX: r.left + 50,
                        clientY: r.bottom + 20
                    });
                    el.dispatchEvent(clickEvent);
                }
            })()
        """)

    log("⏳ Esperando 3 segundos a que se despliegue la lista...")
    time.sleep(3)

    opciones_visuales = page.evaluate("""
        (() => {
            const selectores = 'li, [role="option"], .ui-dropdown-item, .dropdown-item, .mat-option, option';
            const items = Array.from(document.querySelectorAll(selectores));
            let textos = items.map(el => el.innerText.trim()).filter(t => t.length > 2);
            
            if (textos.length === 0) {
                const todos = Array.from(document.querySelectorAll('div, span'));
                textos = todos
                    .filter(el => {
                        const style = window.getComputedStyle(el);
                        const r = el.getBoundingClientRect();
                        return style.display !== 'none' && style.visibility !== 'hidden' && r.height > 10 && r.height < 60 && r.width > 100;
                    })
                    .map(el => el.innerText.trim())
                    .filter(t => t.includes('RUT') || t.includes('Inscripción') || t.includes('Libros') || t.includes('TAC') || t.includes('Orientación'));
            }
            
            return Array.from(new Set(textos));
        })()
    """)

    log(f"📋 [DIAGNÓSTICO FINAL] Opciones capturadas en pantalla: {opciones_visuales}")

def main():
    from playwright.sync_api import sync_playwright
    
    log("🤖 Iniciando prueba con selector directo 'Trámite:'...")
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

    log("✅ Captura finalizada.")

if __name__ == "__main__":
    main()
