def verificar_citas(page):
    modal_sin_citas = {"detectado": False}

    def on_response(response):
        if "_ModalSinCitas" in response.url:
            modal_sin_citas["detectado"] = True

    page.on("response", on_response)

    log("Cargando página...")
    page.goto(URL_DIAN, wait_until="domcontentloaded", timeout=60000)
    time.sleep(4)

    log("Click Agendar cita...")
    click_por_texto(page, "Agendar cita")
    time.sleep(4)

    log("Click PERSONA NATURAL...")
    click_por_texto(page, "PERSONA NATURAL")
    time.sleep(4)

    log("Click VIDEO...")
    click_por_texto(page, "VIDEO")
    time.sleep(4)

    log("Click Autogestión servicios en línea con NAF...")
    click_por_texto(page, "Autogestión servicios en línea con NAF")
    
    log("⏳ Esperando a que carguen los elementos del formulario...")
    time.sleep(5)

    # --- CAMBIO QUIRÚRGICO A PARTIR DEL ÚLTIMO CLIC ---
    try:
        log("Forzando actualización y apertura del menú desplegable...")
        # Forzamos un evento change en el select por si el framework necesita enterarse del clic previo
        page.evaluate("""
            () => {
                const sel = document.querySelector('select');
                if (sel) {
                    sel.dispatchEvent(new Event('change', { bubbles: true }));
                }
            }
        """)
        
        # Buscamos el contenedor visual que despliega las opciones (usualmente la caja o el customSelect)
        contenedor_visual = page.locator(".customSelect, #control_204, .dropdown").first
        if contenedor_visual.is_visible():
            contenedor_visual.click(force=True)
        else:
            # Plan de respaldo: Clic directo por coordenadas o JS si el locator falla
            page.evaluate("document.querySelector('select').click()")
            
    except Exception as e:
        log(f"Aviso al interactuar con el menú: {e}")

    # Espera inteligente: no avanzamos hasta que el servidor inyecte más de 5 opciones en el select
    log("⏳ Esperando a que el DOM reciba todas las opciones de la lista...")
    try:
        page.wait_for_function("""
            () => {
                const selects = Array.from(document.querySelectorAll('select'));
                return selects.some(s => s.options.length > 5);
            }
        """, timeout=10000)
        log("✅ ¡La lista se ha poblado con éxito!")
    except Exception:
        log("⚠️ Tiempo de espera agotado para el poblado de opciones, procediendo a leer lo que haya...")

    # Extracción segura de las opciones de todos los selects disponibles
    textos_opciones = page.evaluate("""
        (() => {
            let selects = Array.from(document.querySelectorAll('select'));
            let todasLasOpciones = [];
            selects.forEach(select => {
                let opciones = Array.from(select.options).map(opt => (opt.text || '').trim());
                if (opciones.length > 0) {
                    todasLasOpciones.push(...opciones);
                }
            });
            // Filtramos duplicados o textos vacíos si los hubiera
            return Array.from(new Set(todasLasOpciones)).filter(t => t !== '');
        })()
    """)

    log(f"📋 Total de opciones extraídas: {len(textos_opciones)}")
    if textos_opciones:
        log(f"🔎 Muestra de lo leído: {textos_opciones[:6]}...")

    # Buscamos de manera generalizada (sirve para ciudades, trámites o cualquier concepto)
    opciones_encontradas = [op for op in textos_opciones if 'medellin' in op.lower() or 'medellín' in op.lower()]

    if opciones_encontradas:
        log(f"✅ ¡Se encontró el concepto buscado!: {opciones_encontradas}")
    else:
        log(f"❌ No se encontró el concepto en las opciones: {textos_opciones[:10]}")

    contenido = page.content()
    page.remove_listener("response", on_response)

    hay_concepto = len(opciones_encontradas) > 0
    sin_citas = MENSAJE_SIN_CITAS.lower() in contenido.lower() or modal_sin_citas["detectado"]

    return hay_concepto and not sin_citas
