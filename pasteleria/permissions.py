from django.contrib.auth.models import Group
from rest_framework.permissions import BasePermission

ADMINISTRADOR = 'Administrador'
COCINA = 'Cocina'
REPARTIDOR = 'Repartidor'
ROLES_OPERATIVOS = (COCINA, REPARTIDOR)


def tiene_rol(user, *roles):
    return user.is_authenticated and user.is_active and user.groups.filter(name__in=roles).exists()


def es_administrador(user):
    return user.is_authenticated and user.is_active and (
        user.is_superuser or tiene_rol(user, ADMINISTRADOR)
    )


def puede_gestionar_cocina(user):
    return es_administrador(user) or tiene_rol(user, COCINA)


def puede_gestionar_usuario(actor, objetivo):
    if not es_administrador(actor) or actor.pk == objetivo.pk:
        return False
    if objetivo.is_superuser:
        return False
    return actor.is_superuser or not (
        objetivo.is_staff
        or objetivo.user_permissions.exists()
        or objetivo.groups.exclude(name__in=ROLES_OPERATIVOS).exists()
        or objetivo.groups.filter(permissions__isnull=False).exists()
    )


def roles_asignables(actor):
    roles = Group.objects.order_by('name')
    if actor.is_superuser:
        return roles
    return roles.filter(name__in=ROLES_OPERATIVOS, permissions__isnull=True)


class PermisoAdministrador(BasePermission):
    def has_permission(self, request, view):
        return es_administrador(request.user)


class PermisoCocina(BasePermission):
    def has_permission(self, request, view):
        return puede_gestionar_cocina(request.user)
