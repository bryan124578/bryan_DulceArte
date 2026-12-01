from django.urls import path

from .views import panel

urlpatterns = [
    path('', panel, name='inicio'),
    path('accounts/login/', panel, name='login'),
    path('accounts/password_change/', panel, {'seccion': 'cuenta'}, name='password_change'),
    path('kanban/', panel, name='kanban'),
    path('repartidor/', panel, {'seccion': 'repartidor'}, name='repartidor'),
    path('insumos/', panel, {'seccion': 'insumos'}, name='insumos'),
    path('productos/', panel, {'seccion': 'productos'}, name='productos'),
    path('recetas/', panel, {'seccion': 'recetas'}, name='recetas'),
    path('roles/', panel, {'seccion': 'roles'}, name='roles'),
    path('usuarios/', panel, {'seccion': 'usuarios'}, name='usuarios'),
    path('pedidos/', panel, {'seccion': 'pedidos'}, name='listar_pedidos'),
    path('pedido/nuevo/', panel, {'seccion': 'pedidos', 'registro': 'nuevo'}, name='crear_pedido'),
    path('pedido/<int:registro>/editar/', panel, {'seccion': 'pedidos'}, name='editar_pedido'),
    path('despachos/', panel, {'seccion': 'despachos'}, name='listar_despachos'),
    path('despachos/nuevo/', panel, {'seccion': 'despachos', 'registro': 'nuevo'}, name='crear_despacho'),
]
