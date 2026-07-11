from django.contrib import admin
from .models import (
    Producto,
    Categoria,
    SubCategoria,
    ImagenProducto,
    VarianteProducto,
    GrupoVariante,
    OpcionVariante,
    PriceTier,
)


class ImagenProductoInline(admin.TabularInline):
    model = ImagenProducto
    extra = 3


class VarianteProductoInline(admin.TabularInline):
    model = VarianteProducto
    extra = 1
    filter_horizontal = ('opciones',)


class PriceTierInline(admin.TabularInline):
    model = PriceTier
    extra = 1


class ProductoAdmin(admin.ModelAdmin):
    inlines = [ImagenProductoInline, VarianteProductoInline, PriceTierInline]
    list_display = ('nombre', 'precio', 'destacado', 'oferta', 'stock')
    list_filter = ('categoria', 'subcategoria', 'destacado', 'oferta')
    search_fields = ('nombre',)


class OpcionVarianteAdmin(admin.ModelAdmin):
    list_display = ('nombre', 'grupo')
    list_filter = ('grupo',)
    search_fields = ('nombre',)


class VarianteProductoAdmin(admin.ModelAdmin):
    list_display = ('producto', 'precio_extra', 'stock')
    filter_horizontal = ('opciones',)
    search_fields = ('producto__nombre',)


admin.site.register(Producto, ProductoAdmin)
admin.site.register(Categoria)
admin.site.register(SubCategoria)
admin.site.register(ImagenProducto)
admin.site.register(GrupoVariante)
admin.site.register(OpcionVariante, OpcionVarianteAdmin)
admin.site.register(VarianteProducto, VarianteProductoAdmin)    