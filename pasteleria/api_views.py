import base64
import binascii
from collections.abc import Mapping

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.files.base import ContentFile
from django.db import IntegrityError, transaction
from django.db.models import Count, Exists, F, OuterRef, Q
from django.http import FileResponse, Http404
from django.utils import timezone
from rest_framework import filters, serializers, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.permissions import BasePermission
from rest_framework.response import Response

from .models import Despacho, Insumo, Pedido, Producto, RecetaItem
from .permissions import PermisoCocina, REPARTIDOR, es_administrador, tiene_rol
from .serializers import (
    DespachoSerializer, IngredienteRecetaSerializer, InsumoSerializer, PedidoSerializer,
    ProductoSerializer, RecetaAgrupadaSerializer, RecetaItemSerializer,
)


TRANSICIONES = {
    'RECIBIDO': 'EN_PREPARACION',
    'EN_PREPARACION': 'HORNEADO_DECORADO',
    'HORNEADO_DECORADO': 'CONTROL_CALIDAD',
    'CONTROL_CALIDAD': 'LISTO',
}


class PermisoDespacho(BasePermission):
    def has_permission(self, request, view):
        return es_administrador(request.user) or (
            tiene_rol(request.user, REPARTIDOR)
            and view.action in ('list', 'retrieve', 'confirmar', 'comprobante')
        )


class GestionViewSet(viewsets.ModelViewSet):
    permission_classes = [PermisoCocina]
    filter_backends = [filters.SearchFilter]
    campos_filtro = {}

    def get_queryset(self):
        queryset = super().get_queryset()
        if self.action == 'list':
            for parametro, campo in self.campos_filtro.items():
                valor = self.request.query_params.get(parametro)
                if valor:
                    queryset = queryset.filter(**{campo: valor})
        if self.request.method in ('PUT', 'PATCH', 'DELETE') or self.action in ('estado', 'confirmar', 'subir_comprobante'):
            queryset = queryset.select_for_update(of=('self',))
        return queryset

    def filter_queryset(self, queryset):
        return super().filter_queryset(queryset) if self.action == 'list' else queryset

    def ejecutar_cambio(self, operacion, *args, **kwargs):
        try:
            with transaction.atomic():
                return operacion(*args, **kwargs)
        except DjangoValidationError as exc:
            raise ValidationError(exc.messages) from exc
        except IntegrityError as exc:
            raise ValidationError('Hay registros relacionados o el registro cambió. Actualiza el listado.') from exc

    def create(self, *args, **kwargs):
        return self.ejecutar_cambio(super().create, *args, **kwargs)

    def update(self, *args, **kwargs):
        return self.ejecutar_cambio(super().update, *args, **kwargs)

    def destroy(self, *args, **kwargs):
        return self.ejecutar_cambio(super().destroy, *args, **kwargs)


class InsumoViewSet(GestionViewSet):
    queryset = Insumo.objects.order_by('nombre', 'pk')
    serializer_class = InsumoSerializer
    search_fields = ('nombre', 'unidad_medida')
    campos_filtro = {'unidad': 'unidad_medida'}

    def get_queryset(self):
        queryset = super().get_queryset()
        if self.action == 'list' and self.request.query_params.get('stock') == 'bajo':
            queryset = queryset.filter(stock_actual__lte=F('stock_minimo'))
        return queryset

    @action(detail=False)
    def unidades(self, request):
        return Response(list(Insumo.objects.order_by('unidad_medida').values_list('unidad_medida', flat=True).distinct()))

    def perform_destroy(self, instance):
        if RecetaItem.objects.filter(insumo=instance).exists():
            raise ValidationError('Retira el insumo de las recetas antes de eliminarlo.')
        pedidos = Pedido.objects.filter(descuento_bom_aplicado=True).exclude(estado='ENTREGADO')
        if pedidos.filter(consumo_insumos__has_key=str(instance.pk)).exists():
            raise ValidationError('El insumo tiene consumo pendiente en un pedido.')
        instance.delete()


class ProductoViewSet(GestionViewSet):
    queryset = Producto.objects.prefetch_related('ingredientes__insumo', 'ingredientes__producto').order_by('nombre', 'pk')
    serializer_class = ProductoSerializer
    search_fields = ('nombre', 'descripcion')

    def get_queryset(self):
        queryset = super().get_queryset()
        if self.action == 'list':
            receta = self.request.query_params.get('receta')
            if receta in ('true', 'false'):
                queryset = queryset.filter(ingredientes__isnull=receta == 'false').distinct()
        return queryset

    def perform_destroy(self, instance):
        if Pedido.objects.filter(producto=instance, descuento_bom_aplicado=True).exclude(estado='ENTREGADO').exists():
            raise ValidationError('Finaliza o cancela los pedidos con consumo registrado antes de eliminar este producto.')
        super().perform_destroy(instance)


def bloquear_recetas(*productos):
    bloqueados = list(Producto.objects.select_for_update().filter(pk__in=productos).order_by('pk'))
    if len(bloqueados) != len(set(productos)):
        raise NotFound('El producto ya no está disponible.')
    if Pedido.objects.filter(
        producto_id__in=productos, descuento_bom_aplicado=True, consumo_insumos__isnull=True,
    ).exclude(estado='ENTREGADO').exists():
        raise ValidationError('Finaliza o cancela los pedidos anteriores que ya consumieron esta receta.')


def filtrar_producto_receta(queryset, valor, campo):
    if valor.isascii() and valor.isdigit() and len(valor) < 19:
        return queryset.filter(**{campo: valor})
    return queryset


class RecetaItemViewSet(GestionViewSet):
    queryset = RecetaItem.objects.select_related('producto', 'insumo').order_by('producto__nombre', 'insumo__nombre', 'pk')
    serializer_class = RecetaItemSerializer
    search_fields = ('producto__nombre', 'insumo__nombre')

    def get_queryset(self):
        queryset = self.queryset.all()
        if self.action == 'list':
            return filtrar_producto_receta(queryset, self.request.query_params.get('producto', ''), 'producto_id')
        return queryset

    def guardar_ingrediente(self, serializer):
        anterior = serializer.instance
        attrs = serializer.validated_data
        producto = attrs['producto'] if 'producto' in attrs else anterior.producto
        insumo = attrs['insumo'] if 'insumo' in attrs else anterior.insumo
        bloquear_recetas(producto.pk, anterior.producto_id if anterior else producto.pk)
        if anterior:
            self.comprobar_ingrediente_vigente(anterior)
        repetido = RecetaItem.objects.filter(producto=producto, insumo=insumo)
        if repetido.exclude(pk=anterior.pk if anterior else None).exists():
            raise ValidationError({'insumo': 'Este insumo ya está en la receta.'})
        serializer.save()

    perform_create = guardar_ingrediente
    perform_update = guardar_ingrediente

    def comprobar_ingrediente_vigente(self, ingrediente):
        if not RecetaItem.objects.filter(
            pk=ingrediente.pk, producto_id=ingrediente.producto_id, insumo_id=ingrediente.insumo_id,
            cantidad_requerida=ingrediente.cantidad_requerida,
        ).exists():
            raise ValidationError('El ingrediente cambió. Actualiza la receta y vuelve a intentarlo.')

    def perform_destroy(self, instance):
        bloquear_recetas(instance.producto_id)
        self.comprobar_ingrediente_vigente(instance)
        instance.delete()


class RecetaAgrupadaViewSet(GestionViewSet):
    queryset = Producto.objects.order_by('nombre', 'pk')
    serializer_class = RecetaAgrupadaSerializer

    def get_queryset(self):
        queryset = super().get_queryset().filter(Exists(RecetaItem.objects.filter(producto_id=OuterRef('pk'))))
        if self.action == 'list':
            return filtrar_producto_receta(queryset, self.request.query_params.get('producto', ''), 'pk')
        return queryset

    def list(self, request):
        queryset = self.get_queryset()
        items = RecetaItem.objects.filter(producto_id=OuterRef('pk'))
        for termino in filters.SearchFilter().get_search_terms(request):
            queryset = queryset.filter(
                Q(nombre__icontains=termino) | Exists(items.filter(insumo__nombre__icontains=termino))
            )
        queryset = queryset.annotate(cantidad_ingredientes=Count('ingredientes'))
        return Response(list(queryset.values('id', 'nombre', 'cantidad_ingredientes')))

    def detalle(self, producto):
        items = producto.ingredientes.select_related('insumo').order_by('insumo__nombre', 'pk')
        return {
            'id': producto.pk, 'nombre': producto.nombre,
            'ingredientes': IngredienteRecetaSerializer(items, many=True).data,
        }

    def retrieve(self, request, *args, **kwargs):
        return Response(self.detalle(self.get_object()))

    def create(self, request, *args, **kwargs):
        return self.ejecutar_cambio(self.guardar_receta, request.data)

    def update(self, request, *args, **kwargs):
        return self.ejecutar_cambio(lambda: self.guardar_receta(request.data, self.get_object()))

    def guardar_receta(self, datos, producto=None):
        serializer = self.get_serializer(data=datos)
        serializer.is_valid(raise_exception=True)
        elegido = serializer.validated_data.get('producto')
        creando = producto is None
        if creando and elegido is None:
            raise ValidationError({'producto': 'Selecciona un producto.'})
        if producto and elegido and producto.pk != elegido.pk:
            raise ValidationError({'producto': 'La receta debe conservar su producto.'})
        producto = producto or elegido
        bloquear_recetas(producto.pk)
        actuales = list(producto.ingredientes.order_by('pk'))
        if creando and actuales:
            raise ValidationError({'producto': 'Este producto ya tiene una receta. Edítala desde el listado.'})
        if not creando and not actuales:
            raise NotFound('La receta ya no está disponible.')

        ingredientes = serializer.validated_data['ingredientes']
        ids = {item['insumo'].pk for item in ingredientes}
        disponibles = list(Insumo.objects.select_for_update().filter(pk__in=ids).order_by('pk'))
        if len(ids) != len(disponibles):
            raise ValidationError({'ingredientes': 'Un insumo ya no está disponible.'})

        por_insumo = {item.insumo_id: item for item in reversed(actuales)}
        conservados = []
        for datos_item in ingredientes:
            item = por_insumo.get(datos_item['insumo'].pk)
            if item:
                item.cantidad_requerida = datos_item['cantidad_requerida']
                item.save(update_fields=['cantidad_requerida'])
            else:
                item = RecetaItem.objects.create(producto=producto, **datos_item)
            conservados.append(item.pk)
        producto.ingredientes.exclude(pk__in=conservados).delete()
        return Response(self.detalle(producto), status=201 if creando else 200)

    def perform_destroy(self, instance):
        bloquear_recetas(instance.pk)
        eliminado, _ = instance.ingredientes.all().delete()
        if not eliminado:
            raise NotFound('La receta ya no está disponible.')


class PedidoViewSet(GestionViewSet):
    queryset = Pedido.objects.select_related('producto', 'despacho').order_by('-creado_el', '-pk')
    serializer_class = PedidoSerializer
    search_fields = ('cliente_nombre', 'cliente_telefono', 'producto__nombre', 'detalles_personalizacion')
    campos_filtro = {'estado': 'estado'}

    def perform_destroy(self, instance):
        if hasattr(instance, 'despacho'):
            raise ValidationError('Elimina el despacho asociado antes de eliminar el pedido.')
        if instance.descuento_bom_aplicado and instance.estado != 'ENTREGADO':
            instance.devolver_insumos()
        instance.delete()

    @action(detail=True, methods=['post'])
    def estado(self, request, pk=None):
        return self.ejecutar_cambio(self.actualizar_estado, valor_json(request.data, 'estado'))

    def actualizar_estado(self, nuevo):
        pedido = self.get_object()
        permitido = nuevo is not None and nuevo == TRANSICIONES.get(pedido.estado)
        cancelar = nuevo == 'CANCELADO' and pedido.estado not in ('ENTREGADO', 'CANCELADO')
        if not (permitido or cancelar):
            raise ValidationError('La transición solicitada no está disponible.')
        pedido.estado = nuevo
        pedido.save(update_fields=['estado'])
        return Response(self.get_serializer(pedido).data)


def valor_json(datos, campo):
    if not isinstance(datos, Mapping):
        raise ValidationError('Envía un objeto JSON.')
    return datos.get(campo)


def imagen_base64(valor, formatos, limite):
    if not isinstance(valor, str):
        raise ValidationError('Adjunta una imagen válida.')
    if len(valor) > limite:
        raise ValidationError('El tamaño de la imagen supera el límite.')
    cabecera, separador, datos = valor.partition(',')
    extension = formatos.get(cabecera)
    if not separador or extension is None:
        raise ValidationError('El formato de imagen no es válido.')
    try:
        contenido = base64.b64decode(datos, validate=True)
    except (ValueError, binascii.Error) as exc:
        raise ValidationError('La imagen no es válida.') from exc
    imagen = serializers.ImageField().run_validation(ContentFile(contenido, name=f'entrega.{extension}'))
    if imagen.image.format.lower() != extension:
        raise ValidationError('El contenido de la imagen no coincide con su formato.')
    return imagen


class DespachoViewSet(GestionViewSet):
    queryset = Despacho.objects.select_related('pedido', 'repartidor').order_by('-pk')
    serializer_class = DespachoSerializer
    campos_filtro = {'estado_pedido': 'pedido__estado'}
    permission_classes = [PermisoDespacho]
    search_fields = ('direccion_entrega', 'pedido__cliente_nombre', 'repartidor__username',
                     'repartidor__first_name', 'repartidor__last_name')

    def get_queryset(self):
        queryset = super().get_queryset()
        if not es_administrador(self.request.user):
            queryset = queryset.filter(repartidor=self.request.user)
        if self.action == 'list':
            completado = self.request.query_params.get('completado')
            if completado in ('true', 'false'):
                queryset = queryset.filter(completado=completado == 'true')
        return queryset

    def guardar_despacho(self, serializer):
        anterior = serializer.instance
        pedido = serializer.validated_data.get('pedido')
        if pedido and (not anterior or pedido.pk != anterior.pedido_id):
            pedido = Pedido.objects.select_for_update().get(pk=pedido.pk)
            serializer.validate_pedido(pedido)
            if 'direccion_entrega' not in serializer.initial_data:
                serializer.validated_data['direccion_entrega'] = pedido.direccion_entrega
        serializer.save()

    perform_create = guardar_despacho
    perform_update = guardar_despacho

    @action(detail=False)
    def opciones(self, request):
        pedidos = Pedido.objects.filter(estado='LISTO', despacho__isnull=True).order_by('fecha_hora_entrega')
        repartidores = User.objects.filter(is_active=True, groups__name=REPARTIDOR).order_by('last_name', 'first_name', 'username')
        return Response({
            'pedidos': list(pedidos.values('id', 'cliente_nombre', 'direccion_entrega')),
            'repartidores': [{'id': u.pk, 'nombre': u.get_full_name() or u.username} for u in repartidores],
        })

    @action(detail=True, methods=['post'])
    def confirmar(self, request, pk=None):
        return self.ejecutar_cambio(self.confirmar_entrega, request.data)

    def confirmar_entrega(self, datos):
        despacho = self.get_object()
        if not self.request.user.is_superuser and despacho.repartidor_id != self.request.user.pk:
            raise PermissionDenied('Este despacho no está asignado a tu usuario.')
        if despacho.completado:
            return Response(self.get_serializer(despacho).data)
        despacho.pedido = Pedido.objects.select_for_update().get(pk=despacho.pedido_id)
        if despacho.pedido.estado != 'LISTO':
            raise ValidationError('Solo puedes confirmar la entrega de un pedido listo.')
        firma = valor_json(datos, 'firma_digital')
        imagen_base64(firma, {'data:image/png;base64': 'png'}, 2_000_000)
        foto = datos.get('comprobante_foto')
        if foto:
            despacho.comprobante_foto = self.validar_comprobante(foto)
        despacho.firma_digital = firma
        despacho.completado = True
        despacho.fecha_entrega_real = timezone.now()
        despacho.save()
        return Response(self.get_serializer(despacho).data)

    def validar_comprobante(self, foto):
        return imagen_base64(foto, {'data:image/png;base64': 'png', 'data:image/jpeg;base64': 'jpeg'}, 7_000_000)

    @action(detail=True, methods=['post'], url_path='subir-comprobante')
    def subir_comprobante(self, request, pk=None):
        return self.ejecutar_cambio(self.guardar_comprobante, valor_json(request.data, 'comprobante_foto'))

    def guardar_comprobante(self, foto):
        despacho = self.get_object()
        despacho.comprobante_foto = self.validar_comprobante(foto)
        despacho.save(update_fields=['comprobante_foto'])
        return Response(self.get_serializer(despacho).data)

    @action(detail=True)
    def comprobante(self, request, pk=None):
        foto = self.get_object().comprobante_foto
        if not foto:
            raise NotFound()
        try:
            return FileResponse(foto.open('rb'), as_attachment=True, filename=foto.name.rsplit('/', 1)[-1])
        except FileNotFoundError as exc:
            raise Http404 from exc
