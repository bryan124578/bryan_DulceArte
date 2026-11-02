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

    def save(self, *args, **kwargs):
        with transaction.atomic():
            # Evitar modificar producto o cantidad si ya se descontó inventario.
            if self.pk:
                pedido_anterior = Pedido.objects.filter(pk=self.pk).values(
                    'producto_id',
                    'cantidad',
                    'descuento_bom_aplicado'
                ).first()

                if pedido_anterior and pedido_anterior['descuento_bom_aplicado']:
                    if (
                        self.producto_id != pedido_anterior['producto_id']
                        or self.cantidad != pedido_anterior['cantidad']
                    ):
                        raise ValidationError(
                            "No puedes modificar el producto o la cantidad "
                            "de un pedido que ya descontó inventario. "
                            "Cancela el pedido primero."
                        )
            

            estados_que_consumen_stock = [
                'EN_PREPARACION',
                'HORNEADO_DECORADO',
                'CONTROL_CALIDAD',
                'LISTO',
                'ENTREGADO'
            ]

            # Caso 1: Devolver ingredientes al cancelar.
            if self.estado == 'CANCELADO' and self.descuento_bom_aplicado:

                if self.producto:
                    receta_items = self.producto.ingredientes.select_related('insumo').all()

                    for item in receta_items:
                        insumo = item.insumo
                        insumo.stock_actual += item.cantidad_requerida * self.cantidad
                        insumo.save(update_fields=['stock_actual'])

                self.descuento_bom_aplicado = False

            # Caso 2: Descontar ingredientes al iniciar preparación.
            elif (
                self.producto
                and not self.descuento_bom_aplicado
                and self.estado in estados_que_consumen_stock
            ):

                receta_items = self.producto.ingredientes.select_related('insumo').all()

                # Comprobar primero todos los ingredientes.
                for item in receta_items:
                    insumo = item.insumo
                    cantidad_total = item.cantidad_requerida * self.cantidad

                    if insumo.stock_actual < cantidad_total:
                        raise ValidationError(
                            f"Stock insuficiente de {insumo.nombre}. "
                            f"Disponible: {insumo.stock_actual} "
                            f"{insumo.unidad_medida}. "
                            f"Necesario: {cantidad_total}."
                        )

                # Descontar ingredientes.
                for item in receta_items:
                    insumo = item.insumo
                    insumo.stock_actual -= item.cantidad_requerida * self.cantidad
                    insumo.save(update_fields=['stock_actual'])

                self.descuento_bom_aplicado = True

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
        super().save(*args, **kwargs)

        if self.completado and self.pedido.estado != 'CANCELADO':
            self.pedido.estado = 'ENTREGADO'
            self.pedido.save(update_fields=['estado'])

    def __str__(self):
        return f"Despacho Pedido #{self.pedido.id} - {self.direccion_entrega}"
