from django.db import models
from productos.models import Producto
from ventas.models import Venta


class Carrito(models.Model):
    producto = models.ForeignKey(Producto, on_delete=models.CASCADE)
    cantidad = models.IntegerField(default=1)
    session_key = models.CharField(max_length=100, null=True, blank=True)
    variante = models.CharField(max_length=150, null=True, blank=True)
    precio_extra = models.DecimalField(max_digits=10, decimal_places=2, default=0)

    @property
    def cantidad_total_producto(self):
        """Suma la cantidad de este producto en TODO el carrito, sin importar la variante."""
        total = Carrito.objects.filter(
            session_key=self.session_key,
            producto=self.producto
        ).aggregate(total=models.Sum('cantidad'))['total']
        return total or self.cantidad

    @property
    def precio_unitario(self):
        precio_base = self.producto.get_unit_price(self.cantidad_total_producto)
        return precio_base + self.precio_extra

    @property
    def subtotal(self):
        return self.precio_unitario * self.cantidad


class DetalleVenta(models.Model):
    venta = models.ForeignKey(Venta, on_delete=models.CASCADE, related_name='items')
    producto = models.ForeignKey(Producto, on_delete=models.CASCADE)
    cantidad = models.IntegerField()
    subtotal = models.DecimalField(max_digits=10, decimal_places=2)