"""
Main.py — Buscador de Pisos en Barcelona
=========================================
Portales activos:
  - Idealista  (anti-Cloudflare: visita home primero)
  - Pisos.com  (verifica habitaciones y precio por anuncio)
  - Fotocasa   (funcionando)
  - Spotahome  (monitoreo a largo plazo)

Credenciales en archivo .env (nunca en el código).

Dependencias:
    pip install -r requirements.txt
"""

import re
import os
import time
import random
import requests
from urllib.parse import urlparse
from dotenv import load_dotenv

import undetected_chromedriver as uc
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

# ============================================================
# CREDENCIALES — se leen desde el archivo .env
# ============================================================
load_dotenv()
TOKEN_TELEGRAM   = os.getenv("TELEGRAM_TOKEN")
CHAT_ID_TELEGRAM = os.getenv("TELEGRAM_CHAT_ID")

if not TOKEN_TELEGRAM or not CHAT_ID_TELEGRAM:
    raise ValueError(
        "❌ Faltan credenciales. Crea un archivo .env con:\n"
        "TELEGRAM_TOKEN=tu_token\n"
        "TELEGRAM_CHAT_ID=tu_chat_id"
    )

# ============================================================
# CONFIGURACIÓN
# ============================================================
ARCHIVO_VISTOS   = "pisos_vistos.txt"
HTML_DEBUG_DIR   = "html_debug"
PRECIO_MAXIMO    = 1200
HABITACIONES_MIN = 4

URLS = {
    "Idealista": "https://www.idealista.com/alquiler-viviendas/barcelona-barcelona/con-precio-hasta_1400,de-cuatro-cinco-habitaciones-o-mas/",
    "PisosCom":  "https://www.pisos.com/alquiler/pisos-barcelona/4-habitaciones/hasta-1200-euros/",
    "Fotocasa":  "https://www.fotocasa.es/es/alquiler/viviendas/barcelona-capital/todas-las-zonas/larga-duracion/l?maxPrice=1200&minRooms=4&publicationDate=ONE_MONTH",
    "Spotahome": "https://www.spotahome.com/es/s/barcelona/for-rent:apartments/bedrooms:3more?budget=0-1200",
}

SELECTORES = {
    "Idealista": [
        "a.item-link",
        "a[href*='/inmueble/']",
        ".item-info-container a",
        "article.item a",
    ],
    "PisosCom": [
        "a.ad-preview__title",
        "[class*='ad-preview'] a",
        "h2 a[href*='/alquilar/']",
        "a[href*='/alquilar/piso-']",
        "a[href*='/alquilar/casa-']",
    ],
    "Fotocasa": [
        "a[href*='/vivienda/']",
        "a.re-CardPackMinimal-info-container",
        "[data-testid='card-link']",
        ".re-Card a",
    ],
    "Spotahome": [
        "a[data-testid='property-card-link']",
        "a[href*='/es/barcelona']",
        "a[href*='/apartment/']",
        "a[href*='/room/']",
        ".PropertyCard a",
        "[class*='propertyCard'] a",
        "[class*='listing'] a",
    ],
}

TITULOS_BLOQUEO = [
    "pardon our interruption",
    "access denied",
    "403 forbidden",
    "just a moment",
    "attention required",
    "robot o una persona",
    "are you a robot",
    "verifying you are human",
    "checking your browser",
]


# ============================================================
# TELEGRAM
# ============================================================
def enviar_telegram(portal, mensaje_texto, url_piso):
    url_api = f"https://api.telegram.org/bot{TOKEN_TELEGRAM}/sendMessage"
    texto_final = f"🏠 *{portal.upper()}*\n{mensaje_texto}\n🔗 [Ver anuncio]({url_piso})"
    payload = {
        "chat_id": CHAT_ID_TELEGRAM,
        "text": texto_final,
        "parse_mode": "Markdown",
        "disable_web_page_preview": False,
    }
    try:
        res = requests.post(url_api, data=payload)
        res_json = res.json()
        if not res_json.get("ok"):
            print(f"  ❌ Error Telegram: {res_json.get('description')}")
            if "can't parse entities" in res_json.get("description", ""):
                payload.pop("parse_mode")
                requests.post(url_api, data=payload)
            return False
        return True
    except Exception as e:
        print(f"  ⚠️ Error crítico Telegram: {e}")
        return False


# ============================================================
# PERSISTENCIA
# ============================================================
def extraer_id(url):
    path = urlparse(url).path
    parts = [p for p in path.split("/") if p]
    return parts[-1] if parts else str(hash(url))

def cargar_vistos():
    try:
        with open(ARCHIVO_VISTOS, "r") as f:
            return set(line.strip() for line in f)
    except FileNotFoundError:
        return set()

def guardar_visto(id_piso):
    with open(ARCHIVO_VISTOS, "a") as f:
        f.write(f"{id_piso}\n")


# ============================================================
# DRIVER
# ============================================================
def configurar_driver():
    options = uc.ChromeOptions()
    options.add_argument("--start-maximized")
    # Descomenta solo después de verificar que todo funciona en modo visible:
    # options.add_argument("--headless=new")

    # Cambia 147 si actualizas Chrome
    driver = uc.Chrome(options=options, version_main=147)
    return driver


# ============================================================
# DETECCIÓN DE BLOQUEO
# ============================================================
def esta_bloqueado(driver):
    titulo = driver.title.lower().strip()
    for señal in TITULOS_BLOQUEO:
        if señal in titulo:
            return True, señal
    return False, None

def manejar_bloqueo_interactivo(driver, nombre):
    bloqueado, _ = esta_bloqueado(driver)
    if not bloqueado:
        return True
    print(f"\n  🚧 CAPTCHA detectado en {nombre} (título: '{driver.title}')")
    print(f"  👉 Resuelve el CAPTCHA en el navegador.")
    print(f"  👉 Cuando veas los resultados, vuelve aquí y pulsa ENTER.")
    input("  ⏎  ENTER para continuar...")
    time.sleep(3)
    bloqueado, _ = esta_bloqueado(driver)
    if bloqueado:
        print(f"  ❌ Sigue bloqueado. Saltando {nombre}.")
        return False
    print(f"  ✅ Bloqueo resuelto. Continuando...")
    return True


# ============================================================
# UTILIDADES
# ============================================================
def guardar_html_debug(nombre, html):
    os.makedirs(HTML_DEBUG_DIR, exist_ok=True)
    ruta = os.path.join(HTML_DEBUG_DIR, f"{nombre}.html")
    with open(ruta, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"  💾 HTML guardado en: {ruta}")

def buscar_con_selectores(driver, nombre):
    for selector in SELECTORES.get(nombre, []):
        encontrados = driver.find_elements(By.CSS_SELECTOR, selector)
        print(f"   [{selector}] → {len(encontrados)} elementos")
        if encontrados:
            return encontrados, selector
    return [], None


# ============================================================
# VERIFICACIÓN INDIVIDUAL — Pisos.com
# ============================================================
def verificar_anuncio_pisoscom(driver, url):
    print(f"    🔍 Verificando: {url}")
    try:
        driver.get(url)
        time.sleep(random.uniform(3, 5))
        texto = driver.find_element(By.TAG_NAME, "body").text.lower()

        # Extraer precio
        precios = re.findall(r'(\d[\d\.]{2,})\s*€', texto.replace('\n', ' '))
        precios_int = []
        for p in precios:
            try:
                precios_int.append(int(p.replace('.', '')))
            except ValueError:
                pass
        precios_validos = [p for p in precios_int if 400 <= p <= 9999]
        precio = min(precios_validos) if precios_validos else None

        if precio and precio > PRECIO_MAXIMO:
            print(f"    ⏭ Descartado: precio {precio}€ > {PRECIO_MAXIMO}€")
            return False

        # Extraer habitaciones
        matches = re.findall(r'(\d+)\s*(?:habitacion(?:es)?|hab\.?|dormitorio(?:s)?)', texto)
        habitaciones = max((int(m) for m in matches), default=None)

        if habitaciones is not None and habitaciones < HABITACIONES_MIN:
            print(f"    ⏭ Descartado: {habitaciones} hab < {HABITACIONES_MIN} requeridas")
            return False

        print(f"    ✅ OK: {habitaciones or '?'} hab, {precio or '?'}€")
        return True

    except Exception as e:
        print(f"    ⚠️ Error verificando anuncio: {e}")
        return True  # Si hay error, lo incluimos para no perder anuncios


# ============================================================
# SCRAPER IDEALISTA
# ============================================================
def revisar_idealista(driver, vistos):
    nombre = "Idealista"
    print(f"\n{'='*55}")
    print(f"🔎 {nombre}")
    nuevos = 0
    try:
        print(f"   Paso 1: cargando home...")
        driver.get("https://www.idealista.com")
        time.sleep(random.uniform(5, 8))
        driver.execute_script("window.scrollTo(0, 300);")
        time.sleep(random.uniform(1, 2))
        driver.execute_script("window.scrollTo(0, 600);")
        time.sleep(random.uniform(1, 2))
        driver.execute_script("window.scrollTo(0, 0);")
        time.sleep(random.uniform(2, 3))

        print(f"   Paso 2: cargando búsqueda...")
        driver.get(URLS[nombre])
        time.sleep(random.uniform(6, 10))
        print(f"   Título: {driver.title}")

        if not manejar_bloqueo_interactivo(driver, nombre):
            return 0

        elementos, selector = buscar_con_selectores(driver, nombre)
        if not elementos:
            print(f"  ❌ Sin resultados. Guardando HTML...")
            guardar_html_debug(nombre, driver.page_source)
            return 0

        print(f"  ✅ Selector: '{selector}' → {len(elementos)} anuncios")
        for el in elementos:
            link = el.get_attribute("href")
            if not link:
                continue
            link_limpio = link.split("?")[0]
            if link_limpio.startswith("/"):
                link_limpio = "https://www.idealista.com" + link_limpio
            id_p = f"Id_{extraer_id(link_limpio)}"
            if id_p not in vistos:
                print(f"  🆕 {link_limpio}")
                if enviar_telegram(nombre, "Nuevo piso encontrado", link_limpio):
                    guardar_visto(id_p)
                    vistos.add(id_p)
                    nuevos += 1

    except Exception as e:
        print(f"  ⚠️ Error en {nombre}: {e}")
        guardar_html_debug(nombre, driver.page_source)

    print(f"  Nuevos en {nombre}: {nuevos}")
    return nuevos


# ============================================================
# SCRAPER PISOS.COM
# ============================================================
def revisar_pisoscom(driver, vistos):
    nombre = "PisosCom"
    print(f"\n{'='*55}")
    print(f"🔎 Pisos.com (verificación individual por anuncio)")
    nuevos = 0
    try:
        print(f"   Paso 1: cargando home...")
        driver.get("https://www.pisos.com")
        time.sleep(random.uniform(3, 5))
        driver.execute_script("window.scrollTo(0, 400);")
        time.sleep(random.uniform(1, 2))

        print(f"   Paso 2: cargando búsqueda...")
        driver.get(URLS[nombre])
        time.sleep(random.uniform(4, 7))
        print(f"   Título: {driver.title}")

        if not manejar_bloqueo_interactivo(driver, nombre):
            return 0

        elementos, selector = buscar_con_selectores(driver, nombre)
        if not elementos:
            print(f"  ❌ Sin resultados. Guardando HTML para inspección...")
            guardar_html_debug(nombre, driver.page_source)
            return 0

        print(f"  ✅ Selector: '{selector}' → {len(elementos)} anuncios candidatos")

        links = []
        for el in elementos:
            href = el.get_attribute("href")
            if href and "/alquilar/" in href and "#" not in href:
                link_limpio = href.split("?")[0]
                id_p = f"Pi_{extraer_id(link_limpio)}"
                if id_p not in vistos:
                    links.append(link_limpio)

        print(f"  🔎 {len(links)} anuncios nuevos a verificar...")
        for link in links:
            id_p = f"Pi_{extraer_id(link)}"
            if verificar_anuncio_pisoscom(driver, link):
                print(f"  🆕 {link}")
                if enviar_telegram("Pisos.com", "Nuevo piso encontrado", link):
                    guardar_visto(id_p)
                    vistos.add(id_p)
                    nuevos += 1
            time.sleep(random.uniform(2, 4))

    except Exception as e:
        print(f"  ⚠️ Error en Pisos.com: {e}")
        guardar_html_debug(nombre, driver.page_source)

    print(f"  Nuevos en Pisos.com: {nuevos}")
    return nuevos


# ============================================================
# SCRAPER FOTOCASA
# ============================================================
def revisar_fotocasa(driver, vistos):
    nombre = "Fotocasa"
    print(f"\n{'='*55}")
    print(f"🔎 {nombre}")
    nuevos = 0
    try:
        driver.get(URLS[nombre])
        WebDriverWait(driver, 20).until(
            EC.presence_of_element_located((By.TAG_NAME, "body"))
        )
        time.sleep(random.uniform(4, 7))
        print(f"   Título: {driver.title}")

        if not manejar_bloqueo_interactivo(driver, nombre):
            return 0

        elementos, selector = buscar_con_selectores(driver, nombre)
        if not elementos:
            print(f"  ❌ Sin resultados. Guardando HTML...")
            guardar_html_debug(nombre, driver.page_source)
            return 0

        print(f"  ✅ Selector: '{selector}' → {len(elementos)} anuncios")
        for el in elementos:
            link = el.get_attribute("href")
            if not link:
                continue
            link_limpio = link.split("?")[0]
            if link_limpio.startswith("/"):
                link_limpio = "https://www.fotocasa.es" + link_limpio
            id_p = f"Fo_{extraer_id(link_limpio)}"
            if id_p not in vistos:
                print(f"  🆕 {link_limpio}")
                if enviar_telegram(nombre, "Nuevo piso encontrado", link_limpio):
                    guardar_visto(id_p)
                    vistos.add(id_p)
                    nuevos += 1

    except Exception as e:
        print(f"  ⚠️ Error en {nombre}: {e}")
        guardar_html_debug(nombre, driver.page_source)

    print(f"  Nuevos en {nombre}: {nuevos}")
    return nuevos


# ============================================================
# SCRAPER SPOTAHOME
# ============================================================
def revisar_spotahome(driver, vistos):
    nombre = "Spotahome"
    print(f"\n{'='*55}")
    print(f"🔎 {nombre}")
    nuevos = 0
    try:
        driver.get(URLS[nombre])
        WebDriverWait(driver, 20).until(
            EC.presence_of_element_located((By.TAG_NAME, "body"))
        )
        time.sleep(random.uniform(4, 7))
        print(f"   Título: {driver.title}")

        if not manejar_bloqueo_interactivo(driver, nombre):
            return 0

        guardar_html_debug(nombre, driver.page_source)

        elementos, selector = buscar_con_selectores(driver, nombre)
        if not elementos:
            print(f"  ℹ️  Sin anuncios hoy en Spotahome (se seguirá revisando).")
            return 0

        print(f"  ✅ Selector: '{selector}' → {len(elementos)} anuncios")
        for el in elementos:
            link = el.get_attribute("href")
            if not link:
                continue
            link_limpio = link.split("?")[0]
            if link_limpio.startswith("/"):
                link_limpio = "https://www.spotahome.com" + link_limpio
            id_p = f"Sp_{extraer_id(link_limpio)}"
            if id_p not in vistos:
                print(f"  🆕 {link_limpio}")
                if enviar_telegram(nombre, "Nuevo piso encontrado", link_limpio):
                    guardar_visto(id_p)
                    vistos.add(id_p)
                    nuevos += 1

    except Exception as e:
        print(f"  ⚠️ Error en {nombre}: {e}")

    print(f"  Nuevos en {nombre}: {nuevos}")
    return nuevos


# ============================================================
# EJECUCIÓN PRINCIPAL
# ============================================================
def ejecutar_rastreo():
    vistos = cargar_vistos()
    print(f"📂 Pisos ya vistos: {len(vistos)}")

    driver = configurar_driver()
    total = 0

    try:
        total += revisar_idealista(driver, vistos)
        time.sleep(random.uniform(5, 9))

        total += revisar_pisoscom(driver, vistos)
        time.sleep(random.uniform(5, 9))

        total += revisar_fotocasa(driver, vistos)
        time.sleep(random.uniform(5, 9))

        total += revisar_spotahome(driver, vistos)

    finally:
        try:
            driver.quit()
        except OSError:
            pass

    print(f"\n✅ Rastreo finalizado. Total nuevos: {total}")


if __name__ == "__main__":
    print("📡 Verificando conexión con Telegram...")
    if enviar_telegram("SISTEMA", "Bot iniciado ✅", "https://google.com"):
        print("✅ Telegram OK. Iniciando rastreo...\n")
        ejecutar_rastreo()
    else:
        print("🛑 Fallo en Telegram. Revisa el token y el chat_id.")
