from django.contrib import admin
from .models import Producto, Categoria, SubCategoria

@admin.register(Producto)
class ProductoAdmin(admin.ModelAdmin):
    list_display = ('nombre', 'precio', )

admin.site.register(Categoria)
admin.site.register(SubCategoria)