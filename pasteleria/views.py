
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_POST
from django.http import HttpResponse, HttpResponseForbidden
from django.contrib.auth.decorators import login_required
from .models import Pedido, Despacho
from django.contrib.auth.views import LoginView
from django.urls import reverse
from django.utils import timezone
from .forms import PedidoForm
from .forms import PedidoForm, DespachoForm


class LoginPorRolView(LoginView):
    template_name = 'login.html'

    def get_success_url(self):
        usuario = self.request.user

        if usuario.is_superuser or usuario.groups.filter(
            name__in=['Cocina', 'Administrador']
        ).exists():
            return reverse('kanban')

        if usuario.groups.filter(name='Repartidor').exists():
            return reverse('repartidor')

        return reverse('kanban')


def puede_gestionar_cocina(usuario):
    """
    Comprueba si el usuario pertenece a Cocina o Administrador.
    Los superusuarios también tienen acceso.
    """
    return (
        usuario.is_superuser
        or usuario.groups.filter(
            name__in=['Cocina', 'Administrador']
        ).exists()
    )


@login_required
def tablero_kanban(request):
    """
    Muestra el tablero Kanban únicamente al personal autorizado.
    """
    if not puede_gestionar_cocina(request.user):
        return HttpResponseForbidden(
            "No tienes permiso para acceder al tablero de cocina."
        )

    pedidos_recibidos = Pedido.objects.filter(estado='RECIBIDO')
    pedidos_en_preparacion = Pedido.objects.filter(estado='EN_PREPARACION')
    pedidos_horneado = Pedido.objects.filter(estado='HORNEADO_DECORADO')
    pedidos_calidad = Pedido.objects.filter(estado='CONTROL_CALIDAD')
    pedidos_listos = Pedido.objects.filter(estado='LISTO')
    pedidos_entregados = Pedido.objects.filter(estado='ENTREGADO')

    context = {
        'recibidos': pedidos_recibidos,
        'en_preparacion': pedidos_en_preparacion,
        'horneado': pedidos_horneado,
        'calidad': pedidos_calidad,
        'listos': pedidos_listos,
        'entregados': pedidos_entregados,
    }

    return render(request, 'kanban.html', context)



@login_required
@require_POST
def cambiar_estado_pedido(request, pedido_id, nuevo_estado):
    """
    Permite avanzar pedidos siguiendo el orden del Kanban.
    Solo personal autorizado puede modificar estados.
    """
    if not puede_gestionar_cocina(request.user):
        return HttpResponseForbidden(
            "No tienes permiso para modificar pedidos."
        )

    pedido = get_object_or_404(Pedido, id=pedido_id)

    if pedido.estado in ['CANCELADO', 'ENTREGADO']:
        return redirect('kanban')

    transiciones_permitidas = {
        'RECIBIDO': 'EN_PREPARACION',
        'EN_PREPARACION': 'HORNEADO_DECORADO',
        'HORNEADO_DECORADO': 'CONTROL_CALIDAD',
        'CONTROL_CALIDAD': 'LISTO',
    }

    siguiente_estado = transiciones_permitidas.get(pedido.estado)

    if nuevo_estado == siguiente_estado:
        pedido.estado = nuevo_estado
        pedido.save()

    return redirect('kanban')



@login_required
def tablero_repartidor(request):
    """
    Muestra al repartidor únicamente los despachos que tiene asignados.
    """
    if not request.user.groups.filter(name='Repartidor').exists():
        if not request.user.is_superuser:
            return HttpResponseForbidden(
                "No tienes permiso para acceder a los despachos."
            )

    if request.user.is_superuser:
        despachos = Despacho.objects.all()
    else:
        despachos = Despacho.objects.filter(
            repartidor=request.user
        )

    context = {
        'despachos': despachos,
    }

    return render(request, 'repartidor.html', context)


@login_required
@require_POST
def confirmar_entrega(request, despacho_id):

    if not request.user.groups.filter(name='Repartidor').exists():
        if not request.user.is_superuser:
            return HttpResponseForbidden(
                "No tienes permiso para confirmar entregas."
            )

    despacho = get_object_or_404(Despacho, id=despacho_id)

    # El repartidor solo puede confirmar sus propios despachos.
    if not request.user.is_superuser and despacho.repartidor != request.user:
        return HttpResponseForbidden(
            "Este despacho no está asignado a tu usuario."
        )

    if despacho.pedido.estado == 'CANCELADO':
        return HttpResponseForbidden(
            "No se puede entregar un pedido cancelado."
        )

    if not despacho.completado:

        firma = request.POST.get('firma_digital', '').strip()

        if not firma.startswith('data:image/png;base64,'):
            return HttpResponse(
                "Debes dibujar tu firma antes de confirmar la entrega.",
                status=400
            )

        if len(firma) > 2_000_000:
            return HttpResponse(
                "La firma es demasiado grande.",
                status=400
            )

        despacho.firma_digital = firma
        despacho.completado = True
        despacho.fecha_entrega_real = timezone.now()
        despacho.save()

    return redirect('repartidor')



@login_required
def crear_pedido(request):
    if not puede_gestionar_cocina(request.user):
        return HttpResponseForbidden("No tienes permiso para registrar pedidos.")

    if request.method == 'POST':
        form = PedidoForm(request.POST)
        if form.is_valid():
            pedido = form.save(commit=False)
            pedido.estado = 'RECIBIDO'
            pedido.save()
            return redirect('kanban')
    else:
        form = PedidoForm()

    return render(request, 'crear_pedido.html', {'form': form})


@login_required
def listar_pedidos(request):
    if not puede_gestionar_cocina(request.user):
        return HttpResponseForbidden("No tienes permiso.")

    pedidos = Pedido.objects.select_related('producto').order_by('-creado_el')

    return render(request, 'listar_pedidos.html', {
        'pedidos': pedidos
    })



@login_required
def editar_pedido(request, pedido_id):
    if not puede_gestionar_cocina(request.user):
        return HttpResponseForbidden("No tienes permiso.")

    pedido = get_object_or_404(Pedido, id=pedido_id)

    if request.method == 'POST':
        form = PedidoForm(request.POST, instance=pedido)
        if form.is_valid():
            form.save()
            return redirect('listar_pedidos')
    else:
        form = PedidoForm(instance=pedido)

    return render(request, 'crear_pedido.html', {
        'form': form,
        'titulo': 'Editar pedido'
    })



@login_required
@require_POST
def cancelar_pedido(request, pedido_id):
    if not puede_gestionar_cocina(request.user):
        return HttpResponseForbidden("No tienes permiso.")

    pedido = get_object_or_404(Pedido, id=pedido_id)

    if pedido.estado not in ['CANCELADO', 'ENTREGADO']:
        pedido.estado = 'CANCELADO'
        pedido.save()

    return redirect('listar_pedidos')


@login_required
def crear_despacho(request):
    if not (request.user.is_superuser or request.user.groups.filter(
        name='Administrador'
    ).exists()):
        return HttpResponseForbidden("No tienes permiso.")

    if request.method == 'POST':
        form = DespachoForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect('listar_despachos')
    else:
        form = DespachoForm()

    return render(request, 'crear_despacho.html', {'form': form})


@login_required
def listar_despachos(request):
    if not (request.user.is_superuser or request.user.groups.filter(
        name='Administrador'
    ).exists()):
        return HttpResponseForbidden("No tienes permiso.")

    despachos = Despacho.objects.select_related(
        'pedido', 'repartidor'
    ).order_by('-id')

    return render(request, 'listar_despachos.html', {
        'despachos': despachos
    })