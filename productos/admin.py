from django.contrib import admin
from .models import Producto, Categoria, SubCategoria, ImagenProducto, VarianteProducto


class ImagenProductoInline(admin.TabularInline):
    model = ImagenProducto
    extra = 3


class VarianteProductoInline(admin.TabularInline):
    model = VarianteProducto
    extra = 3


class ProductoAdmin(admin.ModelAdmin):
    inlines = [ImagenProductoInline, VarianteProductoInline]
    list_display = ('nombre', 'precio', 'destacado', 'oferta')


admin.site.register(Producto, ProductoAdmin)
admin.site.register(Categoria)
admin.site.register(SubCategoria)   