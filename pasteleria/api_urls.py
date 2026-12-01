from django.urls import path
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.tokens import AccessToken
from rest_framework_simplejwt.serializers import TokenObtainSerializer
from rest_framework_simplejwt.views import TokenViewBase

from .accounts_api import RolViewSet, UsuarioViewSet, cambiar_clave, cuenta
from .api_views import (
    DespachoViewSet, InsumoViewSet, PedidoViewSet, ProductoViewSet, RecetaAgrupadaViewSet, RecetaItemViewSet,
)


class InicioSesionSerializer(TokenObtainSerializer):
    token_class = AccessToken

    def validate(self, attrs):
        super().validate(attrs)
        return {'access': str(self.get_token(self.user))}


class InicioSesionView(TokenViewBase):
    serializer_class = InicioSesionSerializer
    throttle_scope = 'inicio_sesion'


router = DefaultRouter()
router.register('insumos', InsumoViewSet, basename='insumo')
router.register('productos', ProductoViewSet, basename='producto')
router.register('recetas/agrupadas', RecetaAgrupadaViewSet, basename='receta-agrupada')
router.register('recetas', RecetaItemViewSet, basename='receta')
router.register('pedidos', PedidoViewSet, basename='pedido')
router.register('despachos', DespachoViewSet, basename='despacho')
router.register('roles', RolViewSet, basename='rol')
router.register('usuarios', UsuarioViewSet, basename='usuario')

urlpatterns = [
    path('auth/token/', InicioSesionView.as_view(), name='token'),
    path('cuenta/', cuenta, name='cuenta'),
    path('cuenta/cambiar-clave/', cambiar_clave, name='cambiar_clave'),
] + router.urls
