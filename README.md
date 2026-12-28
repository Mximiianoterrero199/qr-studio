# QR Studio

Aplicación Django en español para crear y administrar códigos QR estáticos y dinámicos. Incluye registro inmediato, recuperación/cambio de contraseña, perfiles, panel de administración, estadísticas de escaneo y descargas PNG/SVG. El correo se verifica únicamente si el usuario cambia su dirección desde el perfil.

## Requisitos

- Python 3.12 o superior.
- MySQL 8+ o MariaDB 10.6+ (incluido en XAMPP/LAMPP).
- Un servidor SMTP para enviar correos en producción.

## Desarrollo local

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Por defecto `.env.example` usa SQLite para que la aplicación pueda arrancar sin un servicio de base de datos. Para usar MySQL de XAMPP, iniciá MySQL y creá la base:

```sql
CREATE DATABASE qr_studio CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

Luego configurá en `.env`:

```dotenv
DB_ENGINE=mysql
DB_NAME=qr_studio
DB_USER=root
DB_PASSWORD=
DB_HOST=127.0.0.1
DB_PORT=3306
```

Aplicá el esquema y creá el usuario administrador:

```bash
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Abrí `http://127.0.0.1:8000/`. En desarrollo, los correos de verificación y recuperación aparecen en la terminal que ejecuta Django.

## Producción

Usá una clave secreta nueva (la app no inicia en producción sin `DJANGO_SECRET_KEY`), `DJANGO_DEBUG=0`, hosts explícitos en `DJANGO_ALLOWED_HOSTS`, credenciales de base de datos dedicadas y un backend SMTP. Detrás de HTTPS, configurá `DJANGO_SECURE_SSL_REDIRECT=1`. Ejecutá `python manage.py migrate` y `python manage.py collectstatic --noinput`; serví `staticfiles/` y `media/` desde Nginx y ejecutá la aplicación WSGI con Gunicorn, por ejemplo `gunicorn config.wsgi:application`.

Los códigos dinámicos usan enlaces bajo `/r/<slug>/`; el dominio público debe ser estable antes de imprimirlos. Cambiarlo después de imprimir requiere conservar redirecciones desde el dominio anterior.

## Funcionalidad implementada

- Contenidos: web, WhatsApp, Instagram, Facebook, TikTok, catálogos, menús, archivos enlazados, ubicaciones, correo, teléfono, Wi-Fi, vCard y texto.
- QR estáticos inmutables y QR dinámicos editables con registro de escaneos.
- Colores, módulos cuadrados/redondeados/puntos, esquinas cuadradas/redondeadas/circulares, corrección de errores, logotipo PNG y fondo transparente.
- Búsqueda, filtro, perfil, eliminación de cuenta y administración Django para personal con rol `staff`.
- Acceso a los QR privados limitado a su propietario.

## Formatos

PNG conserva el logotipo y la transparencia. SVG es vectorial y conserva los colores y la transparencia; el logotipo cargado se incorpora únicamente al PNG.