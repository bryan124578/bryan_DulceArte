from django.contrib.auth import password_validation
from django.contrib.auth.models import Group, Permission, User
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from rest_framework import filters, mixins, serializers, status, viewsets
from rest_framework.decorators import action, api_view
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import BasePermission
from rest_framework.response import Response
from rest_framework.validators import UniqueValidator

from .permissions import (
    ADMINISTRADOR, ROLES_OPERATIVOS, PermisoAdministrador, REPARTIDOR, es_administrador,
    puede_gestionar_cocina, puede_gestionar_usuario, roles_asignables, tiene_rol,
)


def validar_clave(clave, usuario):
    try:
        password_validation.validate_password(clave, usuario)
    except DjangoValidationError as exc:
        raise serializers.ValidationError(exc.messages) from exc


class UsuarioSerializer(serializers.ModelSerializer):
    roles = serializers.PrimaryKeyRelatedField(source='groups', many=True, queryset=Group.objects.none())
    password = serializers.CharField(write_only=True, required=False, trim_whitespace=False, max_length=128)
    roles_nombres = serializers.SlugRelatedField(source='groups', slug_field='name', many=True, read_only=True)
    permisos = serializers.PrimaryKeyRelatedField(
        source='user_permissions', many=True, queryset=Permission.objects.all(), required=False,
    )
    editable = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ('id', 'username', 'first_name', 'last_name', 'email', 'is_active',
                  'roles', 'roles_nombres', 'permisos', 'password', 'editable')
        read_only_fields = ('is_active',)

    def get_fields(self):
        fields = super().get_fields()
        fields['roles'].child_relation.queryset = roles_asignables(self.context['request'].user)
        if not self.context['request'].user.is_superuser:
            fields.pop('permisos')
        return fields

    def get_editable(self, usuario):
        return puede_gestionar_usuario(self.context['request'].user, usuario)

    def validate(self, attrs):
        if {'is_superuser', 'is_staff', 'groups', 'user_permissions'}.intersection(self.initial_data):
            raise PermissionDenied('Estos atributos de autorización no pueden modificarse aquí.')
        if 'permisos' in self.initial_data and not self.context['request'].user.is_superuser:
            raise PermissionDenied('Solo un superusuario puede asignar permisos individuales.')
        clave = attrs.get('password')
        if self.instance:
            if clave is not None:
                raise serializers.ValidationError({'password': 'Usa Restablecer contraseña.'})
            return attrs

        if clave is None:
            raise serializers.ValidationError({'password': 'Ingresa una contraseña inicial.'})
        perfil = User(**{key: value for key, value in attrs.items() if key not in ('password', 'groups', 'user_permissions')})
        try:
            validar_clave(clave, perfil)
        except serializers.ValidationError as exc:
            raise serializers.ValidationError({'password': exc.detail}) from exc
        return attrs

    def create(self, validated_data):
        roles = validated_data.pop('groups')
        permisos = validated_data.pop('user_permissions', [])
        usuario = User.objects.create_user(**validated_data)
        usuario.user_permissions.set(permisos)
        usuario.groups.set(roles)
        return usuario


class EstadoUsuarioSerializer(serializers.Serializer):
    is_active = serializers.BooleanField()


class ClaveSerializer(serializers.Serializer):
    password = serializers.CharField(trim_whitespace=False, max_length=128)

    def validate_password(self, clave):
        validar_clave(clave, self.context['usuario'])
        return clave


class CambioClaveSerializer(ClaveSerializer):
    actual = serializers.CharField(trim_whitespace=False, max_length=128)

    def validate_actual(self, clave):
        if not self.context['usuario'].check_password(clave):
            raise serializers.ValidationError('La contraseña actual es incorrecta.')
        return clave


class UsuarioViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin,
                     mixins.CreateModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    queryset = User.objects.order_by('last_name', 'first_name', 'username').prefetch_related('groups')
    serializer_class = UsuarioSerializer
    permission_classes = [PermisoAdministrador]
    filter_backends = [filters.SearchFilter]
    search_fields = ('last_name', 'first_name', 'username', 'email')

    def get_queryset(self):
        queryset = super().get_queryset()
        if self.action == 'list':
            activo = self.request.query_params.get('activo')
            if activo in ('true', 'false'):
                queryset = queryset.filter(is_active=activo == 'true')
            rol = self.request.query_params.get('rol')
            if rol:
                queryset = queryset.filter(groups__name=rol)
        return queryset

    def bloquear_usuarios(self, objetivo=None):
        ids = {self.request.user.pk}
        if objetivo is not None:
            ids.add(objetivo.pk)
        usuarios = User.objects.select_for_update().filter(pk__in=ids).order_by('pk')
        usuarios = {usuario.pk: usuario for usuario in usuarios}
        self.request.user = usuarios[self.request.user.pk]
        if not es_administrador(self.request.user):
            raise PermissionDenied()
        if objetivo is not None:
            objetivo = usuarios.get(objetivo.pk)
            if objetivo is None or not puede_gestionar_usuario(self.request.user, objetivo):
                raise PermissionDenied('No puedes administrar esta cuenta.')
        return objetivo

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        self.bloquear_usuarios()
        return super().create(request, *args, **kwargs)

    @transaction.atomic
    def update(self, request, *args, **kwargs):
        usuario = self.bloquear_usuarios(self.get_object())
        serializer = self.get_serializer(usuario, data=request.data, partial=kwargs.get('partial', False))
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    @action(detail=False)
    def opciones(self, request):
        return Response({
            'roles': list(Group.objects.order_by('name').values_list('name', flat=True)),
            'asignables': list(roles_asignables(request.user).values('id', 'name')),
            'permisos': opciones_permisos() if request.user.is_superuser else [],
        })

    @action(detail=True, methods=['post'])
    @transaction.atomic
    def estado(self, request, pk=None):
        usuario = self.bloquear_usuarios(self.get_object())
        serializer = EstadoUsuarioSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        usuario.is_active = serializer.validated_data['is_active']
        usuario.save(update_fields=['is_active'])
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=['post'], url_path='restablecer-clave')
    @transaction.atomic
    def restablecer_clave(self, request, pk=None):
        usuario = self.bloquear_usuarios(self.get_object())
        serializer = ClaveSerializer(data=request.data, context={'usuario': usuario})
        serializer.is_valid(raise_exception=True)
        usuario.set_password(serializer.validated_data['password'])
        usuario.save(update_fields=['password'])
        return Response(status=status.HTTP_204_NO_CONTENT)


@api_view(['GET'])
def cuenta(request):
    usuario = request.user
    return Response({
        'nombre': usuario.get_full_name() or usuario.username,
        'superusuario': usuario.is_superuser,
        'administrador': es_administrador(usuario),
        'cocina': puede_gestionar_cocina(usuario),
        'repartidor': usuario.is_superuser or tiene_rol(usuario, REPARTIDOR),
    })


@api_view(['POST'])
@transaction.atomic
def cambiar_clave(request):
    usuario = User.objects.select_for_update().get(pk=request.user.pk)
    if not usuario.is_active or usuario.password != request.user.password:
        raise PermissionDenied('Vuelve a iniciar sesión.')
    serializer = CambioClaveSerializer(data=request.data, context={'usuario': usuario})
    serializer.is_valid(raise_exception=True)
    usuario.set_password(serializer.validated_data['password'])
    usuario.save(update_fields=['password'])
    return Response(status=status.HTTP_204_NO_CONTENT)



class PermisoSuperusuario(BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.is_active and request.user.is_superuser


ROLES_RESERVADOS = (ADMINISTRADOR, *ROLES_OPERATIVOS)


def opciones_permisos():
    permisos = Permission.objects.select_related('content_type').order_by('content_type__app_label', 'codename')
    return [{'id': p.pk, 'nombre': p.name, 'codigo': f'{p.content_type.app_label}.{p.codename}'} for p in permisos]


class RolSerializer(serializers.ModelSerializer):
    nombre = serializers.CharField(source='name', max_length=150, validators=[
        UniqueValidator(queryset=Group.objects.all()),
    ])
    permisos = serializers.PrimaryKeyRelatedField(source='permissions', many=True, queryset=Permission.objects.all())
    reservado = serializers.SerializerMethodField()

    class Meta:
        model = Group
        fields = ('id', 'nombre', 'permisos', 'reservado')

    def get_reservado(self, rol):
        return rol.name in ROLES_RESERVADOS

    def validate_nombre(self, nombre):
        if self.instance and self.get_reservado(self.instance) and nombre != self.instance.name:
            raise serializers.ValidationError('El nombre de un rol operativo no puede modificarse.')
        return nombre


class RolViewSet(viewsets.ModelViewSet):
    queryset = Group.objects.order_by('name').prefetch_related('permissions')
    serializer_class = RolSerializer
    permission_classes = [PermisoSuperusuario]
    filter_backends = [filters.SearchFilter]
    search_fields = ('name',)

    @action(detail=False)
    def opciones(self, request):
        return Response(opciones_permisos())

    @transaction.atomic
    def destroy(self, request, *args, **kwargs):
        rol = Group.objects.select_for_update().get(pk=self.get_object().pk)
        if rol.name in ROLES_RESERVADOS or rol.user_set.exists():
            raise serializers.ValidationError('Solo se pueden eliminar roles personalizados sin usuarios asignados.')
        rol.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
