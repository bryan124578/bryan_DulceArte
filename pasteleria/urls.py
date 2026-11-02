from django.urls import path
from . import views

urlpatterns = [
    path(
    'despacho/<int:despacho_id>/confirmar/',
    views.confirmar_entrega,
    name='confirmar_entrega'
    ),
    path('pedido/nuevo/', views.crear_pedido, name='crear_pedido'),
    path('kanban/', views.tablero_kanban, name='kanban'),
    path('pedidos/', views.listar_pedidos, name='listar_pedidos'),
    path('pedido/<int:pedido_id>/editar/', views.editar_pedido, name='editar_pedido'),
    path(
    'pedido/<int:pedido_id>/cancelar/',
    views.cancelar_pedido,
    name='cancelar_pedido'
    ),
    path('despachos/', views.listar_despachos, name='listar_despachos'),
    path('despachos/nuevo/', views.crear_despacho, name='crear_despacho'),
    path(
        'pedido/<int:pedido_id>/cambiar/<str:nuevo_estado>/',
        views.cambiar_estado_pedido,
        name='cambiar_estado'
    ),

    path('repartidor/', views.tablero_repartidor, name='repartidor'),
]