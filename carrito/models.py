from django.db import models
from productos.models import Producto
from ventas.models import Venta


class Carrito(models.Model):
    producto = models.ForeignKey(Producto, on_delete=models.CASCADE)
    cantidad = models.IntegerField(default=1)
    session_key = models.CharField(max_length=100, null=True, blank=True)
    variante = models.CharField(max_length=100, null=True, blank=True)

    @property
    def subtotal(self):
        return self.producto.precio * self.cantidad


class DetalleVenta(models.Model):
    venta = models.ForeignKey(Venta, on_delete=models.CASCADE, related_name='items')
    producto = models.ForeignKey(Producto, on_delete=models.CASCADE)
    cantidad = models.IntegerField()
    subtotal = models.DecimalField(max_digits=10, decimal_places=2) 