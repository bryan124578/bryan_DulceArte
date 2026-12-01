from django.conf import settings
from django.shortcuts import render
from django.views.decorators.http import require_safe


@require_safe
def panel(request, seccion='kanban', registro=None):
    return render(request, 'panel.html', {
        'api_base': settings.DULCE_API_BASE,
        'seccion': seccion,
        'registro': registro,
    })
