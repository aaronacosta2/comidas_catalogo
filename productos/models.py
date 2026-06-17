from django.db import models
from cloudinary.models import CloudinaryField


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
    imagen = CloudinaryField('image', null=True, blank=True)
    destacado = models.BooleanField(default=False)
    oferta = models.BooleanField(default=False)
    stock = models.PositiveIntegerField(default=0, blank=True)

    def __str__(self):
        return self.nombre


class ImagenProducto(models.Model):
    producto = models.ForeignKey(Producto, on_delete=models.CASCADE, related_name='imagenes')
    imagen = CloudinaryField('image')

    def __str__(self):
        return f"Imagen de {self.producto.nombre}"


class GrupoVariante(models.Model):
    nombre = models.CharField(max_length=100)  # ej: Masa, Preparación

    def __str__(self):
        return self.nombre


class OpcionVariante(models.Model):
    grupo = models.ForeignKey(GrupoVariante, on_delete=models.CASCADE, related_name='opciones')
    nombre = models.CharField(max_length=100)  # ej: Tradicional, Sin TACC, Vegana

    def __str__(self):
        return f"{self.grupo.nombre}: {self.nombre}"


class VarianteProducto(models.Model):
    producto = models.ForeignKey(Producto, on_delete=models.CASCADE, related_name='variantes')
    opciones = models.ManyToManyField(OpcionVariante)
    precio_extra = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    stock = models.PositiveIntegerField(default=0)

    def __str__(self):
        return f"Variante de {self.producto.nombre}"