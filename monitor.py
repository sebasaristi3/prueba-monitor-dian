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
    time.sleep(4)

    log("🖱️ Abriendo el menú desplegable de 'Trámite'...")
    
    # 1. Hacemos clic físico/real sobre el componente visual de Trámite
    try:
        # Buscamos el elemento contenedor debajo del texto Trámite y le hacemos clic nativo
        tramite_box = page.locator("xpath=//*[contains(text(), 'Trámite')]/following::*[self::div or self::span or self::input][1]")
        tramite_box.click(force=True)
        log("   ↳ Clic enviado al contenedor de Trámite.")
    except Exception as e:
        log(f"   ⚠️ No se pudo hacer clic por XPath: {e}")
        # Intento de respaldo vía JS
        page.evaluate("""
            (() => {
                const elementos = Array.from(document.querySelectorAll('*'));
                const t = elementos.find(e => (e.innerText || '').trim() === 'Trámite');
                if (t && t.nextElementSibling) t.nextElementSibling.click();
            })()
        """)

    log("⏳ Esperando 3 segundos a que se renderice el menú flotante...")
    time.sleep(3)

    # 2. Extraemos todo el texto visible que haya aparecido en la capa flotante/desplegada
    opciones_visuales = page.evaluate("""
        (() => {
            // Buscamos contenedores típicos de menús desplegables (listas, popups, dropdowns)
            const selectores = 'li, [role="option"], .ui-dropdown-item, .dropdown-item, div.item, .mat-option';
            const items = Array.from(document.querySelectorAll(selectores));
            
            // Si encuentra ítems específicos de menú
            let textos = items.map(el => el.innerText.trim()).filter(t => t.length > 2);
            
            // Si no, escaneamos todos los divs visibles en la capa superior del DOM
            if (textos.length === 0) {
                const todos = Array.from(document.querySelectorAll('div, span'));
                textos = todos
                    .filter(el => {
                        const style = window.getComputedStyle(el);
                        const r = el.getBoundingClientRect();
                        return style.display !== 'none' && style.visibility !== 'hidden' && r.height > 0 && r.height < 60 && r.width > 100;
                    })
                    .map(el => el.innerText.trim())
                    .filter(t => t.includes('RUT') || t.includes('Inscripción') || t.includes('Orientación') || t.includes('Libros'));
            }
            
            return Array.from(new Set(textos));
        })()
    """)

    log(f"📋 [DIAGNÓSTICO FINAL] Opciones visuales capturadas: {opciones_visuales}")

def main():
    from playwright.sync_api import sync_playwright
    
    log("🤖 Iniciando captura de componentes visuales...")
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
