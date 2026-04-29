# 🏠 Buscador de Pisos en Barcelona

Bot automático que monitorea portales inmobiliarios en Barcelona y envía notificaciones por Telegram cuando encuentra nuevos pisos de alquiler que cumplen los criterios definidos.

## ¿Qué hace?

- Revisa 4 portales inmobiliarios (Idealista, Pisos.com, Fotocasa, Spotahome)
- Filtra por precio máximo y número mínimo de habitaciones
- Evita duplicados guardando un historial de anuncios ya vistos
- Envía notificaciones instantáneas por Telegram con el link del anuncio
- Detecta CAPTCHAs y permite resolverlos manualmente antes de continuar

## Portales monitoreados

| Portal | Estado | Notas |
|---|---|---|
| Idealista | ✅ Activo | Requiere resolver CAPTCHA manual ocasionalmente |
| Pisos.com | ✅ Activo | Verifica habitaciones y precio visitando cada anuncio |
| Fotocasa | ✅ Activo | Funciona sin interrupciones |
| Spotahome | ⏳ Monitoreo | Sin oferta actual, se revisa en cada ejecución |

## Requisitos

- Python 3.9+
- Google Chrome instalado
- Cuenta de Telegram y un bot creado con [@BotFather](https://t.me/BotFather)

## Instalación

**1. Clona el repositorio:**
```bash
git clone https://github.com/tu-usuario/buscador-pisos-barcelona.git
cd buscador-pisos-barcelona
```

**2. Crea un entorno virtual e instala dependencias:**
```bash
python -m venv .venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # Mac/Linux

pip install -r requirements.txt
```

**3. Configura tus credenciales:**
```bash
cp .env.example .env
```
Edita el archivo `.env` con tu token de Telegram y tu chat ID.

## Configuración

Edita el archivo `.env`:

```
TELEGRAM_TOKEN=tu_token_aqui
TELEGRAM_CHAT_ID=tu_chat_id_aqui
```

También puedes ajustar los filtros de búsqueda al inicio de `Main.py`:

```python
PRECIO_MAXIMO    = 1200   # € máximo
HABITACIONES_MIN = 4      # habitaciones mínimas
```

## Uso

```bash
python Main.py
```

El script abrirá Chrome de forma visible para que puedas resolver CAPTCHAs manualmente si aparecen. Una vez verificado que todo funciona, puedes activar el modo headless descomentando la línea correspondiente en `configurar_driver()`.

## Automatización (opcional)

Para ejecutarlo cada 2-3 horas sin intervención manual, puedes usar el **Programador de tareas de Windows**:

- Programa: `.venv\Scripts\python.exe`
- Argumentos: `Main.py`
- Iniciar en: ruta completa al proyecto
- Repetir cada: 2 horas

## Estructura del proyecto

```
buscador-pisos-barcelona/
│
├── Main.py              # Script principal
├── requirements.txt     # Dependencias
├── .env.example         # Plantilla de configuración
├── .env                 # Tus credenciales (NO subir a GitHub)
├── .gitignore           # Excluye .env y archivos temporales
├── pisos_vistos.txt     # Historial de anuncios (se crea automáticamente)
└── html_debug/          # HTMLs de debug (se crea automáticamente)
```

## Tecnologías

- [undetected-chromedriver](https://github.com/ultrafunkamsterdam/undetected-chromedriver) — Selenium con evasión de detección antibot
- [Selenium](https://selenium.dev) — Automatización del navegador
- [python-dotenv](https://github.com/theskumar/python-dotenv) — Gestión de variables de entorno
- [Telegram Bot API](https://core.telegram.org/bots/api) — Notificaciones

## Notas

- Habitaclia fue descartada por usar Akamai Bot Manager, que no es superable sin proxies de pago.
- El proyecto es de uso personal para automatizar la búsqueda de vivienda.
