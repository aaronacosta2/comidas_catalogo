from pathlib import Path
import shutil
from urllib.parse import quote_plus, urlparse

import requests
from django.conf import settings
from django.core.management.base import BaseCommand
from django.template.loader import render_to_string
from django.utils.text import slugify

from productos.models import Categoria, Combo, Producto, VideoCatalogo

WHATSAPP = "5493541212281"
EXTENSIONES = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".avif"}


class Command(BaseCommand):
    help = "Genera el catálogo estático (productos + combos) en la carpeta dist/"

    def add_arguments(self, parser):
        parser.add_argument(
            "--output",
            default="dist",
            help="Carpeta de salida (por defecto: dist)",
        )
        parser.add_argument(
            "--sin-imagenes",
            action="store_true",
            help="No intentar descargar imágenes remotas (Cloudinary).",
        )

    def handle(self, *args, **options):
        self.out = Path(settings.BASE_DIR) / options["output"]
        self.img_dir = self.out / "img"
        self.video_dir = self.out / "video"
        self.descargar_remotas = not options["sin_imagenes"]

        if self.out.exists():
            shutil.rmtree(self.out)

        (self.img_dir / "productos").mkdir(parents=True)
        (self.img_dir / "combos").mkdir(parents=True)
        self.video_dir.mkdir(parents=True)

        origen_static = Path(settings.BASE_DIR) / "static"
        if origen_static.exists():
            shutil.copytree(origen_static, self.out / "static", dirs_exist_ok=True)

        productos = (
            Producto.objects.select_related("categoria", "subcategoria")
            .prefetch_related(
                "imagenes",
                "variantes__opciones__grupo",
                "escalones_precio",
            )
            .order_by("categoria__nombre", "nombre")
        )
        combos = (
            Combo.objects.filter(activo=True)
            .prefetch_related("items__producto")
            .order_by("nombre")
        )
        categorias = (
            Categoria.objects.prefetch_related("subcategoria_set").order_by("nombre")
        )

        productos_ctx = [self._producto_ctx(p) for p in productos]
        combos_ctx = [self._combo_ctx(c) for c in combos]
        categorias_ctx = [
            {
                "nombre": c.nombre,
                "subcategorias": [s.nombre for s in c.subcategoria_set.all()],
            }
            for c in categorias
        ]

        wsp_general = (
            f"https://wa.me/{WHATSAPP}?text="
            + quote_plus("Hola, quiero consultar por el catálogo")
        )

        videos_catalogo = []
        # Videos principales (independientes de productos)
        for vc in VideoCatalogo.objects.filter(activo=True).order_by('-principal', '-id'):
            ruta = self._guardar_video(vc.video, f"catalogo-{vc.id}")
            if ruta:
                videos_catalogo.append({
                    "src": ruta,
                    "poster": None,
                    "nombre": vc.titulo or "Video del catálogo",
                    "archivo": "",
                    "principal": vc.principal,
                })
        # Videos de productos
        for producto in productos_ctx:
            for indice, video in enumerate(producto.get("videos", [])):
                videos_catalogo.append({
                    "src": video,
                    "poster": producto.get("imagen"),
                    "nombre": producto["nombre"],
                    "archivo": producto["archivo"],
                    "principal": False,
                })

        hero_imagenes = [p["imagen"] for p in productos_ctx if p["imagen"]][:3]
        hero_imagenes += [
            c["imagen"] for c in combos_ctx if c["imagen"]
        ][: 3 - len(hero_imagenes)]
        for numero in (1, 2, 3):
            if len(hero_imagenes) >= 3:
                break
            hero_imagenes.append(f"static/img/banner{numero}.jpg")

        index_ctx = {
            "productos": productos_ctx,
            "combos": combos_ctx,
            "categorias": categorias_ctx,
            "hero_imagenes": hero_imagenes,
            "videos_catalogo": videos_catalogo,
            "whatsapp_url": wsp_general,
        }
        (self.out / "index.html").write_text(
            render_to_string("static_site/index.html", index_ctx),
            encoding="utf-8",
        )

        for producto in productos_ctx:
            detalle_ctx = {
                "producto": producto,
                "root": "",
                "whatsapp_url": wsp_general,
            }
            (self.out / producto["archivo"]).write_text(
                render_to_string("static_site/detalle.html", detalle_ctx),
                encoding="utf-8",
            )

        self.stdout.write(
            self.style.SUCCESS(
                f"Catálogo generado en {self.out} "
                f"({len(productos_ctx)} productos, {len(combos_ctx)} combos)"
            )
        )

    def _producto_ctx(self, producto):
        imagenes = []
        if producto.imagen:
            ruta = self._guardar_imagen(
                producto.imagen, self.img_dir / "productos", f"producto-{producto.id}"
            )
            if ruta:
                imagenes.append(ruta)

        for indice, extra in enumerate(producto.imagenes.all(), start=1):
            ruta = self._guardar_imagen(
                extra.imagen,
                self.img_dir / "productos",
                f"producto-{producto.id}-{indice}",
            )
            if ruta:
                imagenes.append(ruta)

        videos = []
        if producto.video:
            ruta = self._guardar_video(producto.video, f"producto-{producto.id}-video")
            if ruta:
                videos.append(ruta)
        for indice, extra in enumerate(producto.videos.all(), start=1):
            ruta = self._guardar_video(extra.video, f"producto-{producto.id}-video-{indice}")
            if ruta:
                videos.append(ruta)

        variantes = []
        for variante in producto.variantes.all():
            opciones = list(variante.opciones.all())
            nombre = " - ".join(opcion.nombre for opcion in opciones) or "Variante"
            precio = producto.precio + variante.precio_extra
            variantes.append(
                {
                    "nombre": nombre,
                    "precio_extra": variante.precio_extra,
                    "precio": precio,
                    "wsp": (
                        f"https://wa.me/{WHATSAPP}?text="
                        + quote_plus(
                            f"Hola, quiero consultar por {producto.nombre} - {nombre} (${precio:g})"
                        )
                    ),
                }
            )

        escalones = [
            {
                "cantidad_minima": escalon.cantidad_minima,
                "precio_unitario": escalon.precio_unitario,
            }
            for escalon in producto.escalones_precio.all()
        ]

        slug = slugify(producto.nombre)[:60] or f"producto-{producto.id}"
        archivo = f"producto-{slug}-{producto.id}.html"

        return {
            "id": producto.id,
            "nombre": producto.nombre,
            "descripcion": producto.descripcion,
            "precio": producto.precio,
            "categoria": producto.categoria.nombre,
            "subcategoria": (
                producto.subcategoria.nombre if producto.subcategoria_id else ""
            ),
            "oferta": producto.oferta,
            "destacado": producto.destacado,
            "imagen": imagenes[0] if imagenes else None,
            "imagenes": imagenes,
            "video": videos[0] if videos else None,
            "videos": videos,
            "variantes": variantes,
            "escalones": escalones,
            "archivo": archivo,
            "wsp": (
                f"https://wa.me/{WHATSAPP}?text="
                + quote_plus(f"Hola, quiero consultar por {producto.nombre}")
            ),
        }

    def _combo_ctx(self, combo):
        imagen = None
        if combo.imagen:
            imagen = self._guardar_imagen(
                combo.imagen, self.img_dir / "combos", f"combo-{combo.id}"
            )

        items = [
            {"cantidad": item.cantidad, "nombre": item.producto.nombre}
            for item in combo.items.all()
        ]

        return {
            "id": combo.id,
            "nombre": combo.nombre,
            "descripcion": combo.descripcion,
            "precio": combo.precio,
            "destacado": combo.destacado,
            "imagen": imagen,
            "items": items,
            "wsp": (
                f"https://wa.me/{WHATSAPP}?text="
                + quote_plus(f"Hola, quiero consultar por el combo {combo.nombre}")
            ),
        }

    def _guardar_imagen(self, campo, destino_dir, base):
        """Copia la imagen local o la descarga de Cloudinary. Devuelve la ruta relativa a dist/."""
        nombre = ""
        for atributo in ("public_id", "name"):
            valor = getattr(campo, atributo, None)
            if isinstance(valor, str) and valor:
                nombre = valor
                break
        if not nombre:
            nombre = str(campo)

        if nombre:
            archivo_local = self._buscar_archivo_local(nombre)
            if archivo_local:
                extension = archivo_local.suffix.lower()
                if extension not in EXTENSIONES:
                    extension = ".jpg"
                destino = destino_dir / f"{base}{extension}"
                try:
                    shutil.copyfile(archivo_local, destino)
                    return destino.relative_to(self.out).as_posix()
                except OSError as error:
                    self.stderr.write(
                        f"  ! No se pudo copiar {archivo_local}: {error}"
                    )

        if not self.descargar_remotas:
            return None

        try:
            url = campo.url
        except Exception:
            return None

        if not url:
            return None

        extension = Path(urlparse(url).path).suffix.lower()
        if extension not in EXTENSIONES:
            extension = ".jpg"
        destino = destino_dir / f"{base}{extension}"

        try:
            respuesta = requests.get(url, timeout=25)
            respuesta.raise_for_status()
            destino.write_bytes(respuesta.content)
            return destino.relative_to(self.out).as_posix()
        except Exception as error:
            self.stderr.write(f"  ! No se pudo descargar {url}: {error}")
            return None

    def _guardar_video(self, campo, nombre_destino=None):
        """Copia un video subido desde el admin a dist/video/. Devuelve su ruta relativa."""
        nombre = getattr(campo, "name", None)
        if not nombre:
            return None
        origen = Path(settings.MEDIA_ROOT) / nombre
        if not origen.is_file():
            self.stderr.write(f"  ! No se encontró el video {origen}")
            return None
        if nombre_destino:
            extension = Path(nombre).suffix.lower() or ".mp4"
            destino = self.video_dir / f"{nombre_destino}{extension}"
        else:
            destino = self.video_dir / Path(nombre).name
        try:
            shutil.copyfile(origen, destino)
        except OSError as error:
            self.stderr.write(f"  ! No se pudo copiar {origen}: {error}")
            return None
        return destino.relative_to(self.out).as_posix()

    @staticmethod
    def _buscar_archivo_local(nombre):
        base = Path(settings.MEDIA_ROOT) / nombre
        if base.is_file():
            return base
        for extension in EXTENSIONES:
            candidato = base.with_suffix(extension)
            if candidato.is_file():
                return candidato
        return None
