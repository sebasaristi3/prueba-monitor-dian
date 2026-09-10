import os, time
from datetime import datetime

URL_DIAN = "https://agendamiento.dian.gov.co/"

def log(msg):
    print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {msg}", flush=True)

def click_nativo(page, texto, timeout=15000):
    log(f"Haciendo clic nativo en '{texto}'...")
    try:
        locator = page.get_by_text(texto, exact=False).first
        locator.wait_for(state="visible", timeout=timeout)
        locator.scroll_into_view_if_needed()
        locator.click(timeout=timeout)
        log(f"   ↳ Clic exitoso en '{texto}'")
    except Exception as e:
        log(f"   ⚠️ Error al hacer clic en '{texto}': {e}")
        raise e

def verificar_citas(page):
    log("Cargando página de la DIAN...")
    page.goto(URL_DIAN, wait_until="domcontentloaded", timeout=60000)
    page.wait_for_timeout(3000)

    log("1. Click Agendar cita...")
    click_nativo(page, "Agendar cita")
    page.wait_for_timeout(2000)

    log("2. Click Persona Natural...")
    click_nativo(page, "Persona Natural")
    page.wait_for_timeout(2000)

    log("3. Click Presencial...")
    click_nativo(page, "Presencial")
    page.wait_for_timeout(2000)

    log("4. Click RUT y orientación TAC...")
    click_nativo(page, "RUT y orientación TAC")
    page.wait_for_timeout(3000)

    log("⏳ Esperando a que Angular pueble la lista de Trámites...")
    
    # Esperamos a que la lista tenga opciones cargadas
    try:
        page.wait_for_function("""
            () => {
                const selects = Array.from(document.querySelectorAll('select'));
                return selects.some(s => s.options.length > 1);
            }
        """, timeout=15000)
        log("✅ ¡Opciones detectadas en el DOM!")
    except Exception as e:
        log(f"⚠️ Tiempo de espera agotado para la lista: {e}")

    page.wait_for_timeout(2000)

    # Extraemos las opciones de todos los <select> que tengan información
    reporte_selects = page.evaluate("""
        (() => {
            const selects = Array.from(document.querySelectorAll('select'));
            let resultado = [];
            selects.forEach((sel, idx) => {
                const opciones = Array.from(sel.options)
                    .map(o => (o.text || o.innerText || '').trim())
                    .filter(t => t !== '');
                if (opciones.length > 0) {
                    resultado.push({
                        indice: idx,
                        id: sel.id || 'sin-id',
                        total: opciones.length,
                        opciones: opciones
                    });
                }
            });
            return resultado;
        })()
    """)

    log("📋 ==================== DIAGNÓSTICO DE TRÁMITES ====================")
    if reporte_selects:
        for item in reporte_selects:
            log(f"   Select [{item['indice']}] (ID: '{item['id']}'):")
            for op in item['opciones']:
                log(f"      • {op}")
    else:
        log("❌ No se encontraron opciones en ningún <select>.")
    log("==================================================================")

def main():
    from playwright.sync_api import sync_playwright
    
    log("🤖 Iniciando verificación con clics nativos...")
    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-setuid-sandbox", "--disable-dev-shm-usage",
                  "--disable-gpu", "--single-process", "--no-zygote"]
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

    log("✅ Verificación finalizada.")

if __name__ == "__main__":
    main()
