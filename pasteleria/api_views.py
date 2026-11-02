
from rest_framework import viewsets
from rest_framework.permissions import BasePermission, SAFE_METHODS

from .models import (
    Insumo,
    Producto,
    RecetaItem,
    Pedido,
    Despacho,
)

from .serializers import (
    InsumoSerializer,
    ProductoSerializer,
    RecetaItemSerializer,
    PedidoSerializer,
    DespachoSerializer,
)


def es_administrador(user):
    return (
        user.is_authenticated
        and (
            user.is_superuser
            or user.groups.filter(name='Administrador').exists()
        )
    )


def es_cocina(user):
    return (
        user.is_authenticated
        and user.groups.filter(name='Cocina').exists()
    )


class PermisoCocina(BasePermission):
    def has_permission(self, request, view):
        return es_administrador(request.user) or es_cocina(request.user)


class PermisoDespacho(BasePermission):
    def has_permission(self, request, view):
        user = request.user

        if es_administrador(user):
            return True

        return (
            user.is_authenticated
            and user.groups.filter(name='Repartidor').exists()
            and request.method in SAFE_METHODS
        )

    def has_object_permission(self, request, view, obj):
        if es_administrador(request.user):
            return True

        return (
            request.method in SAFE_METHODS
            and obj.repartidor_id == request.user.id
        )


class InsumoViewSet(viewsets.ModelViewSet):
    queryset = Insumo.objects.all()
    serializer_class = InsumoSerializer
    permission_classes = [PermisoCocina]


class ProductoViewSet(viewsets.ModelViewSet):
    queryset = Producto.objects.all()
    serializer_class = ProductoSerializer
    permission_classes = [PermisoCocina]


class RecetaItemViewSet(viewsets.ModelViewSet):
    queryset = RecetaItem.objects.all()
    serializer_class = RecetaItemSerializer
    permission_classes = [PermisoCocina]


class PedidoViewSet(viewsets.ModelViewSet):
    queryset = Pedido.objects.all()
    serializer_class = PedidoSerializer
    permission_classes = [PermisoCocina]


class DespachoViewSet(viewsets.ModelViewSet):
    serializer_class = DespachoSerializer
    permission_classes = [PermisoDespacho]

    def get_queryset(self):
        user = self.request.user

        if es_administrador(user):
            return Despacho.objects.all()

        return Despacho.objects.filter(repartidor=user)
