from decimal import Decimal

from django.db import models
from django.contrib.auth.models import User
from django.db import transaction
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator

# 1. BODEGA E INSUMOS
class Insumo(models.Model):
    nombre = models.CharField(max_length=100)
    unidad_medida = models.CharField(max_length=20, help_text="Ej: Gramos, Kilos, Unidades, Litros")
    stock_actual = models.DecimalField(max_digits=10, decimal_places=2, default=0.0)
    stock_minimo = models.DecimalField(max_digits=10, decimal_places=2, default=5.0)

    def __str__(self):
        return f"{self.nombre} ({self.stock_actual} {self.unidad_medida})"


# 2. CATÁLOGO DE PRODUCTOS Y LISTA DE MATERIALES (BOM)
class Producto(models.Model):
    nombre = models.CharField(max_length=100)
    descripcion = models.TextField(blank=True, null=True)
    precio_base = models.DecimalField(max_digits=10, decimal_places=2)

    def __str__(self):
        return self.nombre


class RecetaItem(models.Model):
    """
    Lista de Materiales (BOM): Define qué insumos y qué cantidad 
    se requiere para preparar 1 unidad de este producto.
    """
    producto = models.ForeignKey(Producto, on_delete=models.CASCADE, related_name='ingredientes')
    insumo = models.ForeignKey(Insumo, on_delete=models.CASCADE)
    cantidad_requerida = models.DecimalField(max_digits=10, decimal_places=2)

    def __str__(self):
        return f"{self.cantidad_requerida} de {self.insumo.nombre} para {self.producto.nombre}"


# 3. PEDIDOS PERSONALIZADOS Y TABLERO KANBAN
class Pedido(models.Model):
    ESTADOS_KANBAN = [
        ('RECIBIDO', 'Recibido'),
        ('EN_PREPARACION', 'En Preparación'),
        ('HORNEADO_DECORADO', 'Horneado / Decorado'),
        ('CONTROL_CALIDAD', 'Control de Calidad'),
        ('LISTO', 'Listo'),
        ('ENTREGADO', 'Entregado'),
        ('CANCELADO', 'Cancelado'),
    ]

    cliente_nombre = models.CharField(max_length=100)
    cliente_telefono = models.CharField(max_length=20)
    direccion_entrega = models.CharField(
    max_length=255,
    blank=True,
    verbose_name="Dirección de entrega"
    )
    cantidad = models.PositiveIntegerField(
        default=1,
        validators=[MinValueValidator(1)]
        )
    producto = models.ForeignKey(Producto, on_delete=models.SET_NULL, null=True, blank=True)
    detalles_personalizacion = models.TextField(help_text="Especificaciones de diseño, temática, colores, etc.")
    fecha_hora_entrega = models.DateTimeField()
    estado = models.CharField(max_length=20, choices=ESTADOS_KANBAN, default='RECIBIDO')
    creado_el = models.DateTimeField(auto_now_add=True)
    descuento_bom_aplicado = models.BooleanField(default=False, help_text="Indica si ya se descontaron los insumos de bodega")

    consumo_insumos = models.JSONField(null=True, blank=True, editable=False)

    ESTADOS_CON_CONSUMO = {
        'EN_PREPARACION', 'HORNEADO_DECORADO', 'CONTROL_CALIDAD', 'LISTO', 'ENTREGADO',
    }

    def cantidades_receta(self):
        cantidades = {}
        if self.producto_id:
            Producto.objects.select_for_update().get(pk=self.producto_id)
            for item in RecetaItem.objects.filter(producto_id=self.producto_id):
                cantidades[item.insumo_id] = cantidades.get(item.insumo_id, 0) + (
                    item.cantidad_requerida * self.cantidad
                )
        return cantidades

    def ajustar_stock(self, cantidades, devolver=False):
        insumos = Insumo.objects.select_for_update().filter(pk__in=cantidades).order_by('pk')
        for insumo in insumos:
            cantidad = cantidades[insumo.pk]
            if not devolver and insumo.stock_actual < cantidad:
                raise ValidationError(
                    f"Stock insuficiente de {insumo.nombre}. "
                    f"Disponible: {insumo.stock_actual} {insumo.unidad_medida}. "
                    f"Necesario: {cantidad}."
                )
            insumo.stock_actual += cantidad if devolver else -cantidad
            insumo.save(update_fields=['stock_actual'])

    def devolver_insumos(self):
        cantidades = self.cantidades_receta() if self.consumo_insumos is None else {
            int(insumo): Decimal(cantidad) for insumo, cantidad in self.consumo_insumos.items()
        }
        self.ajustar_stock(cantidades, devolver=True)
        self.descuento_bom_aplicado = False
        self.consumo_insumos = None

    def save(self, *args, **kwargs):
        with transaction.atomic():
            anterior = Pedido.objects.select_for_update().filter(pk=self.pk).first() if self.pk else None
            if anterior:
                if anterior.descuento_bom_aplicado and (
                    self.producto_id != anterior.producto_id or self.cantidad != anterior.cantidad
                ):
                    raise ValidationError(
                        "No puedes modificar el producto o la cantidad de un pedido que ya descontó inventario."
                    )
                self.descuento_bom_aplicado = anterior.descuento_bom_aplicado
                self.consumo_insumos = anterior.consumo_insumos

            consumo_cambio = False
            if self.estado == 'CANCELADO' and self.descuento_bom_aplicado:
                self.devolver_insumos()
                consumo_cambio = True
            elif self.producto_id and not self.descuento_bom_aplicado and self.estado in self.ESTADOS_CON_CONSUMO:
                cantidades = self.cantidades_receta()
                self.ajustar_stock(cantidades)
                self.consumo_insumos = {str(insumo): str(cantidad) for insumo, cantidad in cantidades.items()}
                self.descuento_bom_aplicado = True
                consumo_cambio = True

            if consumo_cambio and kwargs.get('update_fields') is not None:
                kwargs['update_fields'] = set(kwargs['update_fields']) | {'descuento_bom_aplicado', 'consumo_insumos'}
            super().save(*args, **kwargs)


# 4. RUTAS DE DESPACHO Y CONFIRMACIÓN
class Despacho(models.Model):
    pedido = models.OneToOneField(Pedido, on_delete=models.CASCADE, related_name='despacho')
    repartidor = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    direccion_entrega = models.CharField(max_length=255)
    comprobante_foto = models.ImageField(upload_to='comprobantes/', null=True, blank=True)
    firma_digital = models.TextField(null=True, blank=True, help_text="Representación Base64 o SVG de la firma")
    completado = models.BooleanField(default=False)
    fecha_entrega_real = models.DateTimeField(null=True, blank=True)

    def save(self, *args, **kwargs):
        with transaction.atomic():
            super().save(*args, **kwargs)
            campos = kwargs.get('update_fields')
            if self.completado and (campos is None or 'completado' in campos):
                pedido = Pedido.objects.select_for_update().get(pk=self.pedido_id)
                if pedido.estado not in ('CANCELADO', 'ENTREGADO'):
                    pedido.estado = 'ENTREGADO'
                    pedido.save(update_fields=['estado'])
                self.pedido = pedido

    def __str__(self):
        return f"Despacho Pedido #{self.pedido.id} - {self.direccion_entrega}"
