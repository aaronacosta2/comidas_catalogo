from django.contrib import admin
from .models import (
    Producto,
    Categoria,
    SubCategoria,
    ImagenProducto,
    VideoProducto,
    VarianteProducto,
    GrupoVariante,
    OpcionVariante,
    PriceTier,
    Combo,
    ComboProducto,
    VideoCatalogo,
)


class ImagenProductoInline(admin.TabularInline):
    model = ImagenProducto
    extra = 3


class VideoProductoInline(admin.TabularInline):
    model = VideoProducto
    extra = 1


class VarianteProductoInline(admin.TabularInline):
    model = VarianteProducto
    extra = 1
    filter_horizontal = ('opciones',)


class PriceTierInline(admin.TabularInline):
    model = PriceTier
    extra = 1


class ComboProductoInline(admin.TabularInline):
    model = ComboProducto
    extra = 2
    autocomplete_fields = ('producto',)


class ProductoAdmin(admin.ModelAdmin):
    inlines = [ImagenProductoInline, VideoProductoInline, VarianteProductoInline, PriceTierInline]
    list_display = ('nombre', 'precio', 'destacado', 'oferta', 'tiene_video', 'stock')

    @admin.display(boolean=True, description="Video")
    def tiene_video(self, obj):
        return bool(obj.video) or obj.videos.exists()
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


class ComboAdmin(admin.ModelAdmin):
    inlines = [ComboProductoInline]
    list_display = ('nombre', 'precio', 'destacado', 'activo')
    list_filter = ('destacado', 'activo')
    search_fields = ('nombre',)


class VideoCatalogoAdmin(admin.ModelAdmin):
    list_display = ('titulo', 'principal', 'activo')
    list_filter = ('principal', 'activo')
    search_fields = ('titulo',)


admin.site.register(Producto, ProductoAdmin)
admin.site.register(Categoria)
admin.site.register(SubCategoria)
admin.site.register(ImagenProducto)
admin.site.register(VideoProducto)
admin.site.register(GrupoVariante)
admin.site.register(OpcionVariante, OpcionVarianteAdmin)
admin.site.register(VarianteProducto, VarianteProductoAdmin)
admin.site.register(Combo, ComboAdmin)
admin.site.register(ComboProducto)
admin.site.register(VideoCatalogo, VideoCatalogoAdmin)