
from rest_framework.routers import DefaultRouter

from .api_views import (
    InsumoViewSet,
    ProductoViewSet,
    RecetaItemViewSet,
    PedidoViewSet,
    DespachoViewSet,
)

router = DefaultRouter()

router.register(r'insumos', InsumoViewSet, basename='insumo')
router.register(r'productos', ProductoViewSet, basename='producto')
router.register(r'recetas', RecetaItemViewSet, basename='receta')
router.register(r'pedidos', PedidoViewSet, basename='pedido')
router.register(r'despachos', DespachoViewSet, basename='despacho')

urlpatterns = router.urls
