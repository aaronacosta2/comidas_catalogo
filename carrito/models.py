from django.db import models
from productos.models import Producto

class Carrito(models.Model):
    producto = models.ForeignKey(Producto, on_delete=models.CASCADE)
    cantidad = models.IntegerField(default=1)
    session_key = models.CharField(max_length=100, null=True, blank=True)
    variante = models.CharField(max_length=100, null=True, blank=True)

    @property
    def subtotal(self):
        return self.producto.precio * self.cantidad


class Venta(models.Model):
    fecha = models.DateTimeField(auto_now_add=True)
    total = models.DecimalField(max_digits=10, decimal_places=2)
    metodo_entrega = models.CharField(max_length=50, blank=True, null=True)  # ← estaba duplicado, lo dejamos una vez
    direccion = models.TextField(blank=True, null=True)
    
    # ── Campos nuevos ──────────────────────────────────────
    metodo_pago = models.CharField(max_length=20, default='debito')   # 'debito' o 'credito'
    pagado = models.BooleanField(default=False)                        # True recién cuando MP confirma
    session_key = models.CharField(max_length=100, null=True, blank=True)  # para limpiar el carrito en el webhook


class DetalleVenta(models.Model):
    venta = models.ForeignKey(Venta, on_delete=models.CASCADE, related_name='items')  # ← agregamos related_name
    producto = models.ForeignKey(Producto, on_delete=models.CASCADE)
    cantidad = models.IntegerField()
    subtotal = models.DecimalField(max_digits=10, decimal_places=2)