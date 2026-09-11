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

    log("🖱️ Forzando apertura del desplegable con enfoque PrimeNG...")
    
    # Intentamos abrir el componente disparando eventos específicos de Angular/PrimeNG
    page.evaluate("""
        (() => {
            // Buscamos el contenedor del dropdown de trámite o cualquier contenedor interactivo cercano a la etiqueta
            const labels = Array.from(document.querySelectorAll('*'));
            const lbl = labels.find(e => (e.innerText || '').trim() === 'Trámite:');
            if (lbl) {
                const parentBox = lbl.closest('.field, .p-field, div') || lbl.parentElement;
                const dropdown = parentBox.querySelector('.p-dropdown, [role="combobox"], select, div');
                if (dropdown) {
                    dropdown.click();
                    dropdown.dispatchEvent(new MouseEvent('mousedown', { bubbles: true }));
                    dropdown.dispatchEvent(new MouseEvent('mouseup', { bubbles: true }));
                }
            }
            // Respaldo global por si acaso
            document.querySelectorAll('.p-dropdown, [role="combobox"]').forEach(el => el.click());
        })()
    """)

    log("⏳ Esperando 3 segundos a que se renderice el panel flotante...")
    time.sleep(3)

    # Extracción apuntando directamente a contenedores de librerías de componentes (PrimeNG / Angular)
    opciones_visuales = page.evaluate("""
        (() => {
            // Selectores específicos para paneles desplegables de UI modernas (PrimeNG usa .p-dropdown-item)
            const selectores = '.p-dropdown-item, .p-dropdown-items li, li, [role="option"], .dropdown-item, .mat-option';
            const items = Array.from(document.querySelectorAll(selectores));
            
            let textos = items
                .map(el => el.innerText.trim())
                .filter(t => t.length > 3 && !t.toLowerCase().includes('cali')); // Filtramos el remanente viejo si aparece
            
            // Si el panel flotante está en la raíz del body (muy común en PrimeNG)
            if (textos.length === 0) {
                const panelFlotante = document.querySelectorAll('.p-dropdown-panel li, .cdk-overlay-pane li, ul li');
                textos = Array.from(panelFlotante)
                    .map(el => el.innerText.trim())
                    .filter(t => t.length > 3);
            }
            
            return Array.from(new Set(textos));
        })()
    """)

    log(f"📋 [DIAGNÓSTICO FINAL] Opciones reales de Trámite capturadas: {opciones_visuales}")

def main():
    from playwright.sync_api import sync_playwright
    
    log("🤖 Iniciando prueba con enfoque en paneles PrimeNG...")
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
