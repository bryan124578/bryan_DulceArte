
from django.contrib.auth.models import User
from rest_framework import serializers

from .models import (
    Insumo,
    Producto,
    RecetaItem,
    Pedido,
    Despacho,
)


class InsumoSerializer(serializers.ModelSerializer):
    class Meta:
        model = Insumo
        fields = '__all__'


class RecetaItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = RecetaItem
        fields = '__all__'


class ProductoSerializer(serializers.ModelSerializer):
    ingredientes = RecetaItemSerializer(many=True, read_only=True)

    class Meta:
        model = Producto
        fields = '__all__'


class PedidoSerializer(serializers.ModelSerializer):
    class Meta:
        model = Pedido
        fields = '__all__'
        read_only_fields = [
            'creado_el',
            'descuento_bom_aplicado',
            'estado',
        ]


class DespachoSerializer(serializers.ModelSerializer):
    repartidor = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.filter(
            groups__name='Repartidor'
        ).distinct(),
        allow_null=True,
        required=False
    )

    direccion_entrega = serializers.CharField(read_only=True)

    class Meta:
        model = Despacho
        fields = '__all__'
        read_only_fields = [
            'direccion_entrega',
            'completado',
            'firma_digital',
            'fecha_entrega_real',
            'comprobante_foto',
        ]

    def validate_pedido(self, pedido):
        # Al crear, solo se permiten pedidos listos y sin despacho.
        if self.instance is None:
            if pedido.estado != 'LISTO':
                raise serializers.ValidationError(
                    "Solo se pueden despachar pedidos en estado LISTO."
                )

            if hasattr(pedido, 'despacho'):
                raise serializers.ValidationError(
                    "Este pedido ya tiene un despacho asignado."
                )

        return pedido

    def create(self, validated_data):
        pedido = validated_data['pedido']

        # Utilizar la dirección registrada en el pedido.
        validated_data['direccion_entrega'] = pedido.direccion_entrega

        return super().create(validated_data)
