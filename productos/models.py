from django.conf import settings
from django.core.files.storage import FileSystemStorage
from django.db import models
from django.utils.deconstruct import deconstructible
from cloudinary.models import CloudinaryField


@deconstructible
class MediaStorage(FileSystemStorage):
    """Guarda archivos en media/ localmente (sin pasar por Cloudinary)."""
    pass


def image_storage():
    return MediaStorage(location=settings.MEDIA_ROOT, base_url=settings.MEDIA_URL)


def video_storage():
    return MediaStorage(location=settings.MEDIA_ROOT, base_url=settings.MEDIA_URL)


class Categoria(models.Model):
    nombre = models.CharField(max_length=100)

    def __str__(self):
        return self.nombre


class SubCategoria(models.Model):
    nombre = models.CharField(max_length=100)
    categoria = models.ForeignKey(Categoria, on_delete=models.CASCADE)

    def __str__(self):
        return f"{self.categoria.nombre} - {self.nombre}"


class Producto(models.Model):
    nombre = models.CharField(max_length=200)
    categoria = models.ForeignKey(Categoria, on_delete=models.CASCADE)
    subcategoria = models.ForeignKey(SubCategoria, on_delete=models.CASCADE, null=True, blank=True)
    precio = models.DecimalField(max_digits=10, decimal_places=2)
    descripcion = models.TextField()
    imagen = models.ImageField(
        'Imagen principal', upload_to='productos/', storage=image_storage, null=True, blank=True
    )
    video = models.FileField(
        'Video MP4', upload_to='video/', storage=video_storage, blank=True
    )
    destacado = models.BooleanField(default=False)
    oferta = models.BooleanField(default=False)
    stock = models.PositiveIntegerField(default=0, blank=True)

    def __str__(self):
        return self.nombre

    # ── NUEVO ──────────────────────────────────────────
    def get_unit_price(self, cantidad):
        """Precio por unidad según cantidad total pedida (para descuento por mayor)."""
        escalon = self.escalones_precio.filter(cantidad_minima__lte=cantidad).order_by('-cantidad_minima').first()
        return escalon.precio_unitario if escalon else self.precio
    # ─────────────────────────────────────────────────


class ImagenProducto(models.Model):
    producto = models.ForeignKey(Producto, on_delete=models.CASCADE, related_name='imagenes')
    imagen = models.ImageField('Imagen', upload_to='productos/', storage=image_storage)

    def __str__(self):
        return f"Imagen de {self.producto.nombre}"


class VideoProducto(models.Model):
    producto = models.ForeignKey(Producto, on_delete=models.CASCADE, related_name='videos')
    video = models.FileField('Video MP4', upload_to='video/', storage=video_storage)

    def __str__(self):
        return f"Video de {self.producto.nombre}"


class GrupoVariante(models.Model):
    nombre = models.CharField(max_length=100)

    def __str__(self):
        return self.nombre


class OpcionVariante(models.Model):
    grupo = models.ForeignKey(GrupoVariante, on_delete=models.CASCADE, related_name='opciones')
    nombre = models.CharField(max_length=100)

    def __str__(self):
        return f"{self.grupo.nombre}: {self.nombre}"


class VarianteProducto(models.Model):
    producto = models.ForeignKey(Producto, on_delete=models.CASCADE, related_name='variantes')
    opciones = models.ManyToManyField(OpcionVariante)
    precio_extra = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    stock = models.PositiveIntegerField(default=0)

    def __str__(self):
        return f"Variante de {self.producto.nombre}"


# ── NUEVO ──────────────────────────────────────────
class PriceTier(models.Model):
    producto = models.ForeignKey(Producto, on_delete=models.CASCADE, related_name='escalones_precio')
    cantidad_minima = models.PositiveIntegerField(help_text="Cantidad mínima para activar este precio")
    precio_unitario = models.DecimalField(max_digits=10, decimal_places=2, help_text="Precio por unidad a partir de esta cantidad")

    class Meta:
        ordering = ['cantidad_minima']
        unique_together = ['producto', 'cantidad_minima']

    def __str__(self):
        return f"{self.producto.nombre}: {self.cantidad_minima}+ = ${self.precio_unitario} c/u"


class Combo(models.Model):
    nombre = models.CharField(max_length=200)
    descripcion = models.TextField(blank=True)
    imagen = models.ImageField('Imagen', upload_to='combos/', storage=image_storage, null=True, blank=True)
    precio = models.DecimalField(max_digits=10, decimal_places=2)
    destacado = models.BooleanField(default=False)
    activo = models.BooleanField(default=True)

    class Meta:
        ordering = ['nombre']

    def __str__(self):
        return self.nombre


class ComboProducto(models.Model):
    combo = models.ForeignKey(Combo, on_delete=models.CASCADE, related_name='items')
    producto = models.ForeignKey(Producto, on_delete=models.CASCADE)
    cantidad = models.PositiveIntegerField(default=1)

    def __str__(self):
        return f"{self.cantidad}x {self.producto.nombre} ({self.combo.nombre})"


class VideoCatalogo(models.Model):
    titulo = models.CharField('Título', max_length=200, default='Video principal del catálogo')
    video = models.FileField('Video MP4', upload_to='video/', storage=video_storage)
    principal = models.BooleanField('Mostrar como principal', default=True)
    activo = models.BooleanField(default=True)

    class Meta:
        verbose_name = 'Video del catálogo'
        verbose_name_plural = 'Videos del catálogo'
        ordering = ['-principal', '-id']

    def __str__(self):
        return self.titulo