from django.db import models

class Venta(models.Model):
    fecha = models.DateTimeField(auto_now_add=True)
    total = models.DecimalField(max_digits=10, decimal_places=2)

    metodo_entrega = models.CharField(max_length=50, blank=True, null=True)
    direccion = models.TextField(blank=True, null=True)

    latitud = models.CharField(max_length=50, blank=True, null=True)
    longitud = models.CharField(max_length=50, blank=True, null=True)

    metodo_pago = models.CharField(max_length=20, blank=True, null=True)
    session_key = models.CharField(max_length=100, blank=True, null=True)
    pagado = models.BooleanField(default=False)

    def __str__(self):
        return f"Venta {self.id}"