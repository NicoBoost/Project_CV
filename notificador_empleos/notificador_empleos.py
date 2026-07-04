import os
import smtplib
import time
import logging
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
import requests
from bs4 import BeautifulSoup
import schedule
import urllib.parse

try:
    import feedparser
    HAS_FEEDPARSER = True
except Exception:
    HAS_FEEDPARSER = False

try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass

# --- CONFIGURACIÓN DE BÚSQUEDA ---
PALABRA_CLAVE = os.getenv('JOB_KEYWORD', 'Asesor de ventas premium')
UBICACION = os.getenv('JOB_LOCATION', 'Santiago, Chile')

# Fuentes: intentar RSS si existe, sino usar enlace de búsqueda como fallback
SOURCES = [
    {
        'name': 'Indeed CL',
        'rss': 'https://cl.indeed.com/rss?q={keyword}&l={location}',
        'search': 'https://cl.indeed.com/jobs?q={keyword}&l={location}'
    },
    {
        'name': 'LinkedIn',
        'rss': None,
        'search': 'https://www.linkedin.com/jobs/search/?keywords={keyword}&location={location}'
    },
    {
        'name': 'Jooble',
        'rss': None,
        'search': 'https://cl.jooble.org/ofertas-trabajo-{keyword}/{location}'
    },
    {
        'name': 'Bumeran',
        'rss': None,
        'search': 'https://www.bumeran.cl/empleos-{keyword}/en-{location}'
    },
    {
        'name': 'Computrabajo',
        'rss': None,
        'search': 'https://www.computrabajo.cl/trabajo-de-{keyword}/en-{location}'
    },
    {
        'name': 'Laborum',
        'rss': None,
        'search': 'https://www.laborum.cl/empleos-de-{keyword}-en-{location}'
    }
]

# --- CONFIGURACIÓN DEL CORREO (Remitente y Destinatario) ---
# Use variables de entorno para credenciales y servidor SMTP
REMITENTE_CORREO = os.getenv('EMAIL_SENDER')
REMITENTE_PASSWORD = os.getenv('EMAIL_PASSWORD')
DESTINATARIO_CORREO = os.getenv('EMAIL_RECIPIENT', 'NM.Aguayo@outlook.com')
SMTP_SERVER = os.getenv('SMTP_SERVER', 'smtp.gmail.com')
SMTP_PORT = int(os.getenv('SMTP_PORT', '587'))
SMTP_SSL = os.getenv('SMTP_SSL', 'False').lower() in ('1', 'true', 'yes')

logging.basicConfig(level=logging.INFO, format='[%(asctime)s] %(levelname)s: %(message)s')
logger = logging.getLogger(__name__)

# Prepare a requests session with simple retry/backoff
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

session = requests.Session()
retries = Retry(total=3, backoff_factor=1, status_forcelist=[429, 500, 502, 503, 504])
session.mount('https://', HTTPAdapter(max_retries=retries))
session.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
})


def buscar_empleos():
    logger.info(f"Iniciando búsqueda de ofertas para: {PALABRA_CLAVE} — {UBICACION}")
    ofertas_encontradas = []

    # Normalizar keyword / location para plantillas
    kw_enc = urllib.parse.quote_plus(PALABRA_CLAVE)
    loc_enc = urllib.parse.quote_plus(UBICACION)
    seen = set()

    for s in SOURCES:
        try:
            if HAS_FEEDPARSER and s.get('rss'):
                rss_url = s['rss'].format(keyword=kw_enc, location=loc_enc)
                d = feedparser.parse(rss_url)
                if d.entries:
                    for e in d.entries[:10]:
                        title = getattr(e, 'title', 'Título no disponible')
                        link = getattr(e, 'link', rss_url)
                        source = (getattr(e, 'source', {}) and getattr(e, 'source').get('title')) if getattr(e, 'source', None) else s['name']
                        key = (title, link)
                        if key in seen:
                            continue
                        seen.add(key)
                        ofertas_encontradas.append({'titulo': title, 'empresa': source or s['name'], 'enlace': link, 'fuente': s['name']})
                    logger.info(f"[{s['name']}] Añadidas {len(ofertas_encontradas)} ofertas acumuladas (via RSS).")
                    continue

            # fallback: añadir enlace de búsqueda para que el usuario lo abra
            search_url = s['search'].format(keyword=kw_enc, location=loc_enc)
            ofertas_encontradas.append({'titulo': f"Buscar en {s['name']}", 'empresa': s['name'], 'enlace': search_url, 'fuente': s['name']})
        except Exception as ex:
            logger.warning(f"Fallo procesando fuente {s.get('name')}: {ex}")

    logger.info(f"Total ofertas agregadas: {len(ofertas_encontradas)}")
    return ofertas_encontradas


def enviar_notificacion(ofertas):
    if not ofertas:
        logger.info("No se encontraron ofertas nuevas hoy.")
        return

    msg = MIMEMultipart('alternative')
    msg['Subject'] = f"💼 Alerta Diaria: Vacantes para {PALABRA_CLAVE}"
    msg['From'] = REMITENTE_CORREO or 'no-reply@example.com'
    msg['To'] = DESTINATARIO_CORREO

    html = f"""
    <html>
      <body style="font-family: Arial, sans-serif; color: #333;">
        <h2 style="color: #1a1a1a; border-bottom: 2px solid #000; padding-bottom: 8px;">
            Resumen Diario de Empleos Encontrados
        </h2>
        <p>Hola, aquí tienes las últimas ofertas detectadas:</p>
        <ul style="padding-left: 20px;">
    """

    for o in ofertas:
        html += f"""
        <li style="margin-bottom: 12px;">
            <strong style="font-size: 11pt;">{o['titulo']}</strong> - <span style="font-style: italic; color: #555;">{o['empresa']}</span><br>
            <a href="{o['enlace']}" style="color: #0066cc; text-decoration: none; font-size: 9.5pt;">Ver postulación →</a>
        </li>
        """

    html += """
        </ul>
        <br>
        <p style="font-size: 9pt; color: #888;">Este es un asistente automático programado en Python.</p>
      </body>
    </html>
    """

    msg.attach(MIMEText(html, 'html'))

    # If credentials are not provided, print a preview instead of sending
    if not REMITENTE_CORREO or not REMITENTE_PASSWORD:
        logger.info("EMAIL_SENDER or EMAIL_PASSWORD not set — printing preview instead of sending.")
        logger.info(html)
        return html

    # Seleccionar proveedor: 'smtp' (por defecto), 'sendgrid' o 'mailgun'
    provider = os.getenv('EMAIL_PROVIDER', 'smtp').lower()

    try:
        if provider == 'sendgrid':
            api_key = os.getenv('SENDGRID_API_KEY')
            if not api_key:
                logger.error('SENDGRID_API_KEY no está definida en el entorno.')
                return
            # Construir payload para SendGrid v3
            payload = {
                'personalizations': [{'to': [{'email': DESTINATARIO_CORREO}]}],
                'from': {'email': REMITENTE_CORREO},
                'subject': msg['Subject'],
                'content': [{'type': 'text/html', 'value': html}]
            }
            headers = {'Authorization': f'Bearer {api_key}', 'Content-Type': 'application/json'}
            r = session.post('https://api.sendgrid.com/v3/mail/send', json=payload, headers=headers, timeout=20)
            if r.status_code in (200, 202):
                logger.info('Notificación enviada vía SendGrid.')
            else:
                logger.error(f'SendGrid error {r.status_code}: {r.text}')
            return html

        elif provider == 'mailgun':
            api_key = os.getenv('MAILGUN_API_KEY')
            domain = os.getenv('MAILGUN_DOMAIN')
            if not api_key or not domain:
                logger.error('MAILGUN_API_KEY o MAILGUN_DOMAIN no están definidas.')
                return
            mg_url = f'https://api.mailgun.net/v3/{domain}/messages'
            data = {
                'from': REMITENTE_CORREO,
                'to': [DESTINATARIO_CORREO],
                'subject': msg['Subject'],
                'html': html
            }
            r = session.post(mg_url, auth=('api', api_key), data=data, timeout=20)
            if r.status_code == 200:
                logger.info('Notificación enviada vía Mailgun.')
            else:
                logger.error(f'Mailgun error {r.status_code}: {r.text}')
            return html

        else:
            # SMTP tradicional
            if SMTP_SSL or SMTP_PORT == 465:
                server = smtplib.SMTP_SSL(SMTP_SERVER, SMTP_PORT, timeout=20)
            else:
                server = smtplib.SMTP(SMTP_SERVER, SMTP_PORT, timeout=20)
                server.ehlo()
                server.starttls()

            server.login(REMITENTE_CORREO, REMITENTE_PASSWORD)
            server.sendmail(REMITENTE_CORREO, DESTINATARIO_CORREO, msg.as_string())
            server.quit()
            logger.info('Notificación diaria enviada con éxito por SMTP.')
            return html

    except Exception as e:
        logger.error(f"Error al enviar el correo: {e}")
        return None


def tarea_diaria():
    resultados = buscar_empleos()
    if not resultados:
        resultados = [{
            'titulo': 'Revisar nuevas vacantes de Client Advisor / Luxury en Santiago',
            'empresa': 'Múltiples marcas (Distrito de Lujo)',
            'enlace': f"https://www.linkedin.com/jobs/search/?keywords={PALABRA_CLAVE.replace(' ', '%20')}"
        }]
    return enviar_notificacion(resultados)


# --- PROGRAMACIÓN DEL TEMPORIZADOR ---
schedule.every().day.at(os.getenv('SCHEDULE_TIME', '09:00')).do(tarea_diaria)


if __name__ == "__main__":
    logger.info("🚀 Servidor de alertas de empleo activo. Ejecutando prueba inmediata...")
    tarea_diaria()
    while True:
        schedule.run_pending()
        time.sleep(60)