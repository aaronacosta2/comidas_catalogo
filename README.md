# Catálogo estático · El Colibrí

Este proyecto usa Django **solo como panel de administración**. El catálogo público se genera como sitio estático (HTML + CSS + JS) en la carpeta `dist/`, sin carrito ni servidor en producción.

## ¿Cómo cargar productos y combos?

1. Levantar el admin:

   ```bash
   python manage.py runserver
   ```

2. Entrar a <http://127.0.0.1:8000/admin/>.
   - **Productos** → alta/edición de productos, categorías, subcategorías, variantes y precios por cantidad.
     En el campo **Video MP4** podés adjuntar un `.mp4`; se guarda en `media/video/` y aparece en la página de detalle.
   - **Combos** → nombre, descripción, imagen, precio y los productos que incluye (con cantidad).

## ¿Cómo generar el sitio estático?

```bash
python manage.py build_static
```

El comando:

- borra y vuelve a crear la carpeta `dist/`;
- copia `static/` (logo, banners, CSS y JS);
- genera `dist/index.html` con todos los productos y combos;
- genera una página de detalle por producto en `dist/` (`producto-<nombre>-<id>.html`);
- copia las imágenes locales de `media/` o las descarga de Cloudinary;
- copia los videos de `media/video/` a `dist/video/` y los muestra con reproductor en el detalle del producto;
- deja el buscador y el filtro por categoría funcionando del lado del cliente.

Al terminar, subís el contenido de `dist/` a Netlify, GitHub Pages, Vercel o cualquier hosting estático.

## Deploy en Render (Static Site)

La opción recomendada es publicar el `dist/` ya generado. No necesita Python, base de datos ni variables de entorno en Render.

1. Generá el sitio localmente:

   ```bash
   python manage.py build_static
   ```

2. Commiteá y pusheá la carpeta `dist/` (ya no está en `.gitignore`).
3. En Render: **New → Static Site**, elegí el repo y la rama.
4. Completá:
   - **Build Command**: `true` (no hace nada)
   - **Publish Directory**: `dist`
5. Deploy.

También podés usar el archivo `render.yaml` incluido: Render crea el servicio automáticamente con esa configuración.

### Alternativa: build en Render

Si preferís que Render ejecute el generador en cada deploy:

- **Build Command**: `pip install -r requirements.txt && python manage.py build_static`
- **Publish Directory**: `dist`
- **Environment Variables**: `DATABASE_URL` y las credenciales `CLOUDINARY_*`.

Esta variante necesita que la base de datos esté accesible durante el build. Como la base actual de Supabase no responde, por ahora conviene la opción de publicar `dist/` directamente.

### Actualizar el catálogo

1. Cargás o editás productos/combos en el admin.
2. Corrés `python manage.py build_static`.
3. Commiteás `dist/` y pusheás.

### Opciones del comando

```bash
python manage.py build_static --output dist
python manage.py build_static --sin-imagenes
```

## Configuración

- La base de datos se lee de `DATABASE_URL` (archivo `.env`). En esta máquina quedó en `sqlite:///db.sqlite3`, así que los comandos se corren sin prefijos.
- Si se restablece Supabase, actualizá `DATABASE_URL` en `.env` (la configuración anterior quedó respaldada fuera del repo).
- Las imágenes se buscan primero en `media/`. Si no están, y hay credenciales de Cloudinary (`CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY`, `CLOUDINARY_API_SECRET`), se descargan desde la nube.
- Los videos **no** pasan por Cloudinary: se suben desde el admin y se guardan en `media/video/`.

## WhatsApp

El número se configura en `productos/management/commands/build_static.py`, constante `WHATSAPP`.
