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

    log("🖱️ Desplegando el menú de Trámite...")
    
    # Buscamos el contenedor del dropdown de PrimeNG y hacemos clic en su botón/flecha desplegable
    try:
        # En PrimeNG, el componente suele ser un .p-dropdown
        dropdown = page.locator("p-dropdown, .p-dropdown").last
        dropdown.wait_for(state="visible", timeout=10000)
        dropdown.click()
        log("   ↳ Clic exitoso en el componente p-dropdown.")
    except Exception as e:
        log(f"   ⚠️ No se pudo hacer clic mediante selector de Playwright, usando respaldo JS: {e}")
        page.evaluate("""
            (() => {
                const dd = document.querySelector('p-dropdown, .p-dropdown, [role="combobox"]');
                if (dd) dd.click();
            })()
        """)

    log("⏳ Esperando a que aparezcan los elementos en el panel flotante...")
    
    try:
        # Esperamos explícitamente a que al menos un ítem de la lista desplegable sea visible en el DOM
        page.wait_for_selector(".p-dropdown-item, li[role='option'], .ui-dropdown-item", timeout=7000)
        log("✅ ¡Panel flotante detectado!")
    except Exception as e:
        log(f"⚠️ El panel flotante tardó en aparecer: {e}")

    # Extraemos las opciones directamente del panel activo
    opciones_visuales = page.evaluate("""
        (() => {
            // Buscamos en las clases estándar de los elementos de lista desplegable de PrimeNG
            const items = document.querySelectorAll('.p-dropdown-item, .p-dropdown-items li, [role="option"], li');
            const textos = Array.from(items)
                .map(el => (el.innerText || '').trim())
                .filter(t => t.length > 2 && !t.toLowerCase().includes('cali'));
            
            return Array.from(new Set(textos));
        })()
    """)

    log(f"📋 [DIAGNÓSTICO FINAL] Opciones reales de Trámite capturadas: {opciones_visuales}")

def main():
    from playwright.sync_api import sync_playwright
    
    log("🤖 Iniciando prueba con espera inteligente para PrimeNG...")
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
