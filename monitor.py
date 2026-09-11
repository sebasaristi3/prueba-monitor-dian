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
    
    log("⏳ Esperando 5 segundos a que se cargue la sección...")
    time.sleep(5)

    log("🖱️ Forzando apertura del desplegable de Trámite mediante script...")
    
    # Inyectamos JS para buscar la etiqueta "Trámite:" y disparar eventos de clic sobre su contenedor asociado
    page.evaluate("""
        (() => {
            const labels = Array.from(document.querySelectorAll('*'));
            const lbl = labels.find(e => (e.innerText || '').trim() === 'Trámite:');
            if (lbl) {
                // Buscamos el elemento contenedor interactivo cercano
                let target = lbl.nextElementSibling || lbl.parentElement.querySelector('[role="combobox"], .ui-dropdown, div');
                if (target) {
                    target.click();
                    target.dispatchEvent(new MouseEvent('mousedown', {bubbles: true}));
                    target.dispatchEvent(new MouseEvent('mouseup', {bubbles: true}));
                }
            }
            // Método alternativo general si el anterior no halla el objeto exacto
            const dropdowns = document.querySelectorAll('.ui-dropdown, select, [role="combobox"]');
            dropdowns.forEach(d => {
                d.click();
            });
        })()
    """)

    log("⏳ Esperando 3 segundos a que se renderice el menú...")
    time.sleep(3)

    # Extraemos las opciones visibles de la lista desplegada
    opciones_visuales = page.evaluate("""
        (() => {
            const selectores = 'li, [role="option"], .ui-dropdown-item, .dropdown-item, .mat-option, option';
            const items = Array.from(document.querySelectorAll(selectores));
            let textos = items.map(el => el.innerText.trim()).filter(t => t.length > 2);
            
            if (textos.length === 0) {
                const todos = Array.from(document.querySelectorAll('div, span, li'));
                textos = todos
                    .filter(el => {
                        const style = window.getComputedStyle(el);
                        const r = el.getBoundingClientRect();
                        return style.display !== 'none' && style.visibility !== 'hidden' && r.height > 10 && r.height < 60 && r.width > 100;
                    })
                    .map(el => el.innerText.trim())
                    .filter(t => t.includes('RUT') || t.includes('Inscripción') || t.includes('Libros') || t.includes('TAC') || t.includes('Orientación') || t.includes('sucesión'));
            }
            
            return Array.from(new Set(textos));
        })()
    """)

    log(f"📋 [DIAGNÓSTICO FINAL] Opciones capturadas en pantalla: {opciones_visuales}")

def main():
    from playwright.sync_api import sync_playwright
    
    log("🤖 Iniciando prueba con forzado por JS...")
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
