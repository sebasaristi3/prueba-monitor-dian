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

    log("🖱️ Calculando coordenadas de 'Trámite' (Búsqueda Exacta)...")
    
    coordenadas = page.evaluate("""
        (() => {
            const elementos = Array.from(document.querySelectorAll('*'));
            
            // Filtro estricto: la palabra debe ser EXACTAMENTE "trámite" (limpiando asteriscos)
            const candidatos = elementos.filter(e => {
                let txt = (e.innerText || '').toLowerCase().trim();
                txt = txt.replace('*', '').trim(); 
                const r = e.getBoundingClientRect();
                return r.width > 0 && r.height > 0 && (txt === 'trámite' || txt === 'tramite');
            });

            if (candidatos.length > 0) {
                // Ordenamos para tomar el elemento más anidado/preciso
                candidatos.sort((a, b) => (a.innerText || '').length - (b.innerText || '').length);
                const etiqueta = candidatos[0];
                const r = etiqueta.getBoundingClientRect();
                return { 
                    encontrado: true, 
                    x: r.left + (r.width / 2), 
                    // Ajustamos a 40px hacia abajo para dar justo en el centro de la caja
                    y: r.bottom + 40, 
                    texto: etiqueta.innerText.trim() 
                };
            }
            
            // Radar de diagnóstico por si falla
            const todos = Array.from(document.querySelectorAll('label, span, div'))
                            .map(e => (e.innerText || '').trim())
                            .filter(t => t.length > 3 && t.length < 15);
            return { encontrado: false, textos_visibles: Array.from(new Set(todos)) };
        })()
    """)

    if coordenadas.get("encontrado"):
        x = coordenadas["x"]
        y = coordenadas["y"]
        log(f"   ↳ Etiqueta EXACTA detectada: '{coordenadas['texto']}'. Moviendo ratón a X={x}, Y={y}")
        page.mouse.click(x, y)
        log("   ↳ ¡Clic humano ejecutado!")
    else:
        log("   ⚠️ No se encontró la etiqueta exacta 'Trámite'.")
        log(f"   👀 Textos cortos en pantalla: {coordenadas.get('textos_visibles', [])[:20]}")

    log("⏳ Esperando 3 segundos a que se dibuje el menú...")
    time.sleep(3)

    opciones_visuales = page.evaluate("""
        (() => {
            const selectores = 'li, [role="option"], .ui-dropdown-item, .dropdown-item, .mat-option';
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
                    .filter(t => t.includes('RUT') || t.includes('Inscripción') || t.includes('Libros') || t.includes('TAC'));
            }
            
            return Array.from(new Set(textos));
        })()
    """)

    log(f"📋 [DIAGNÓSTICO FINAL] Opciones capturadas en pantalla: {opciones_visuales}")

def main():
    from playwright.sync_api import sync_playwright
    
    log("🤖 Iniciando prueba con Clic Humano (Búsqueda Exacta)...")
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
