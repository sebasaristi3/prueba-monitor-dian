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

    log("🖱️ Desplegando el menú personalizado de Trámite...")
    
    # Interactuamos directamente con los elementos customSelect mediante JavaScript
    page.evaluate("""
        (() => {
            const labels = Array.from(document.querySelectorAll('*'));
            const lbl = labels.find(e => (e.innerText || '').trim() === 'Trámite:');
            if (lbl) {
                const contenedor = lbl.closest('.field, .form-group, div') || lbl.parentElement;
                const customSelect = contenedor.querySelector('.customSelect') || document.querySelector('.customSelect');
                if (customSelect) {
                    customSelect.click();
                    customSelect.dispatchEvent(new MouseEvent('mousedown', { bubbles: true }));
                    customSelect.dispatchEvent(new MouseEvent('mouseup', { bubbles: true }));
                }
            }
        })()
    """)

    log("⏳ Esperando 3 segundos a que se rendericen las opciones...")
    time.sleep(3)

    # Extracción ultra-restringida al contenedor del componente customSelect
    opciones_visuales = page.evaluate("""
        (() => {
            const contenedores = document.querySelectorAll('.customSelect, [role="listbox"], .dropdown-list, ul');
            let textos = [];
            
            contenedores.forEach(cont => {
                const items = cont.querySelectorAll('li, span, div, a');
                items.forEach(el => {
                    const txt = (el.innerText || '').trim();
                    if (txt.length > 3 && 
                        !txt.includes('NIT') && 
                        !txt.includes('Dirección') && 
                        !txt.includes('Horario') && 
                        !txt.includes('Contacto') && 
                        !txt.includes('Política') && 
                        !txt.includes('Gestión de citas') &&
                        !txt.includes('Trámite:')) {
                        textos.push(txt);
                    }
                });
            });
            
            return Array.from(new Set(textos));
        })()
    """)

    log(f"📋 [DIAGNÓSTICO FINAL] Opciones reales de Trámite capturadas: {opciones_visuales}")

def main():
    from playwright.sync_api import sync_playwright
    
    log("🤖 Iniciando prueba con filtrado estricto para Trámite...")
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
