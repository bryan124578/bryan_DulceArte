from decimal import Decimal

from django.contrib.auth.models import User
from rest_framework import serializers

from .models import Despacho, Insumo, Pedido, Producto, RecetaItem
from .permissions import REPARTIDOR


class InsumoSerializer(serializers.ModelSerializer):
    class Meta:
        model = Insumo
        fields = '__all__'
        extra_kwargs = {campo: {'min_value': Decimal('0')} for campo in ('stock_actual', 'stock_minimo')}


class RecetaItemSerializer(serializers.ModelSerializer):
    producto_nombre = serializers.CharField(source='producto.nombre', read_only=True)
    insumo_nombre = serializers.CharField(source='insumo.nombre', read_only=True)

    class Meta:
        model = RecetaItem
        fields = '__all__'
        extra_kwargs = {'cantidad_requerida': {'min_value': Decimal('0.01')}}


class IngredienteRecetaSerializer(serializers.ModelSerializer):
    insumo_nombre = serializers.CharField(source='insumo.nombre', read_only=True)
    unidad_medida = serializers.CharField(source='insumo.unidad_medida', read_only=True)

    class Meta:
        model = RecetaItem
        fields = ('insumo', 'insumo_nombre', 'cantidad_requerida', 'unidad_medida')
        extra_kwargs = RecetaItemSerializer.Meta.extra_kwargs


class RecetaAgrupadaSerializer(serializers.Serializer):
    producto = serializers.PrimaryKeyRelatedField(queryset=Producto.objects.all(), required=False)
    ingredientes = IngredienteRecetaSerializer(many=True, allow_empty=False)

    def validate_ingredientes(self, ingredientes):
        ids = [item['insumo'].pk for item in ingredientes]
        if len(ids) != len(set(ids)):
            raise serializers.ValidationError('Cada insumo debe aparecer una sola vez en la receta.')
        return ingredientes


class ProductoSerializer(serializers.ModelSerializer):
    ingredientes = RecetaItemSerializer(many=True, read_only=True)

    class Meta:
        model = Producto
        fields = '__all__'
        extra_kwargs = {'precio_base': {'min_value': Decimal('0')}}


class PedidoSerializer(serializers.ModelSerializer):
    producto_nombre = serializers.CharField(source='producto.nombre', default=None, read_only=True)
    tiene_despacho = serializers.SerializerMethodField()

    def get_tiene_despacho(self, pedido):
        return hasattr(pedido, 'despacho')

    class Meta:
        model = Pedido
        exclude = ('consumo_insumos',)
        read_only_fields = ('creado_el', 'descuento_bom_aplicado', 'estado')


class DespachoSerializer(serializers.ModelSerializer):
    repartidor = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.filter(groups__name=REPARTIDOR, is_active=True),
        allow_null=True, required=False,
    )
    repartidor_nombre = serializers.SerializerMethodField()
    cliente_nombre = serializers.CharField(source='pedido.cliente_nombre', read_only=True)
    pedido_estado = serializers.CharField(source='pedido.estado', read_only=True)
    pedido_entrega = serializers.DateTimeField(source='pedido.fecha_hora_entrega', read_only=True)
    comprobante_foto = serializers.SerializerMethodField()
    puede_confirmar = serializers.SerializerMethodField()
    firma_digital = serializers.SerializerMethodField()

    class Meta:
        model = Despacho
        fields = '__all__'
        read_only_fields = ('completado', 'fecha_entrega_real')
        extra_kwargs = {'direccion_entrega': {'required': False}}

    def get_repartidor_nombre(self, despacho):
        usuario = despacho.repartidor
        return (usuario.get_full_name() or usuario.username) if usuario else None

    def get_puede_confirmar(self, despacho):
        usuario = self.context['request'].user
        return usuario.is_superuser or despacho.repartidor_id == usuario.pk

    def get_comprobante_foto(self, despacho):
        return bool(despacho.comprobante_foto)

    def get_firma_digital(self, despacho):
        firma = despacho.firma_digital or ''
        return firma if firma.startswith('data:image/png;base64,') else None

    def validate_pedido(self, pedido):
        if self.instance and pedido.pk == self.instance.pedido_id:
            return pedido
        if pedido.estado != 'LISTO' or hasattr(pedido, 'despacho'):
            raise serializers.ValidationError('Selecciona un pedido listo y sin despacho asignado.')
        return pedido

    def validate(self, attrs):
        if self.instance and self.instance.completado:
            for campo in ('pedido', 'repartidor'):
                if campo in attrs and getattr(self.instance, campo) != attrs[campo]:
                    raise serializers.ValidationError('No se puede reasignar un despacho confirmado.')
        if not self.instance or ('pedido' in attrs and attrs['pedido'].pk != self.instance.pedido_id):
            attrs.setdefault('direccion_entrega', attrs['pedido'].direccion_entrega)
        if not attrs.get('direccion_entrega', self.instance.direccion_entrega if self.instance else ''):
            raise serializers.ValidationError({'direccion_entrega': 'Ingresa una dirección de entrega.'})
        return attrs
