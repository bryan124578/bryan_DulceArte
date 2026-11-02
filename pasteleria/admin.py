from django.contrib import admin
from .models import Insumo, Producto, RecetaItem, Pedido, Despacho
from django import forms
from django.core.exceptions import ValidationError
from django.utils.html import format_html

class PedidoAdminForm(forms.ModelForm):

    class Meta:
        model = Pedido
        fields = '__all__'

    def clean(self):
        cleaned_data = super().clean()

        producto = cleaned_data.get('producto')
        estado = cleaned_data.get('estado')
        descuento_aplicado = cleaned_data.get('descuento_bom_aplicado')
        cantidad = cleaned_data.get('cantidad') or 1

        estados_que_consumen_stock = [
            'EN_PREPARACION',
            'HORNEADO_DECORADO',
            'CONTROL_CALIDAD',
            'LISTO',
            'ENTREGADO'
        ]

        if producto and not descuento_aplicado and estado in estados_que_consumen_stock:

            receta_items = producto.ingredientes.select_related('insumo').all()

            for item in receta_items:
                insumo = item.insumo

                cantidad_total = item.cantidad_requerida * cantidad

                if insumo.stock_actual < cantidad_total:
                    raise forms.ValidationError(
                        f"Stock insuficiente de {insumo.nombre}. "
                        f"Disponible: {insumo.stock_actual} {insumo.unidad_medida}. "
                        f"Necesario: {cantidad_total}."
                    )

        return cleaned_data

# Inline para ver los ingredientes de la receta (BOM) directamente dentro del Producto
class RecetaItemInline(admin.TabularInline):
    model = RecetaItem
    extra = 1

@admin.register(Insumo)
class InsumoAdmin(admin.ModelAdmin):
    list_display = ('nombre', 'stock_actual', 'unidad_medida', 'stock_minimo')
    search_fields = ('nombre',)
    list_filter = ('unidad_medida',)

@admin.register(Producto)
class ProductoAdmin(admin.ModelAdmin):
    list_display = ('nombre', 'precio_base',)
    search_fields = ('nombre', 'descripcion')
    inlines = [RecetaItemInline]

@admin.register(Pedido)
class PedidoAdmin(admin.ModelAdmin):
    form = PedidoAdminForm
    list_display = ('id', 'cliente_nombre', 'cliente_telefono', 'producto', 'estado', 'fecha_hora_entrega')
    search_fields = ('cliente_nombre', 'cliente_telefono', 'detalles_personalizacion')
    list_filter = ('estado', 'fecha_hora_entrega', 'descuento_bom_aplicado')
    readonly_fields = ('creado_el', 'descuento_bom_aplicado')

@admin.register(Despacho)
class DespachoAdmin(admin.ModelAdmin):

    list_display = (
        'pedido',
        'repartidor',
        'direccion_entrega',
        'completado',
        'fecha_entrega_real',
    )

    search_fields = (
        'repartidor__username',
        'direccion_entrega',
    )

    list_filter = (
        'completado',
        'fecha_entrega_real',
    )

    readonly_fields = (
        'mostrar_firma',
        'fecha_entrega_real',
    )

    exclude = ('firma_digital',)

    def mostrar_firma(self, obj):
        if obj and obj.firma_digital:
            return format_html(
                '<img src="{}" style="max-width:500px; '
                'border:1px solid #ccc; background:white; padding:10px;">',
                obj.firma_digital
            )

        return "Sin firma registrada"

    mostrar_firma.short_description = "Firma digital del cliente"