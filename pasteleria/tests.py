import base64
from io import BytesIO
from unittest.mock import patch

from django.contrib.auth.models import Group, Permission, User
from django.db import IntegrityError
from django.test import override_settings
from PIL import Image
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import AccessToken

from .models import Insumo, Pedido, Producto, RecetaItem


class PanelTests(APITestCase):
    clave = 'Mariposa!lunar-4839'
    clave_nueva = 'TrenDeNubes!6574'

    @classmethod
    def setUpTestData(cls):
        cls.root = User.objects.create_superuser('root', password=cls.clave)
        cls.admin = cls.crear_usuario('gestion', 'Administrador')
        cls.cocina = cls.crear_usuario('panadero', 'Cocina', 'Zapata')
        cls.repartidor = cls.crear_usuario('entregas', 'Repartidor', 'Alonso')
        cls.otro_repartidor = cls.crear_usuario('entregas2', 'Repartidor', 'Bello')

    @classmethod
    def crear_usuario(cls, username, rol, apellido=''):
        usuario = User.objects.create_user(username, password=cls.clave, last_name=apellido)
        usuario.groups.add(Group.objects.get(name=rol))
        return usuario

    def iniciar(self, usuario, clave=None):
        self.client.credentials()
        respuesta = self.client.post('/api/auth/token/', {
            'username': usuario.username, 'password': clave or self.clave,
        }, format='json')
        self.assertEqual(respuesta.status_code, 200, respuesta.data)
        token = respuesta.data['access']
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')
        return token

    def crear(self, recurso, datos):
        respuesta = self.client.post(f'/api/{recurso}/', datos, format='json')
        self.assertEqual(respuesta.status_code, 201, respuesta.data)
        return respuesta.data['id']

    def actualizar(self, recurso, pk, datos):
        respuesta = self.client.patch(f'/api/{recurso}/{pk}/', datos, format='json')
        self.assertEqual(respuesta.status_code, 200, respuesta.data)
        return respuesta.data

    def avanzar(self, pk, estado):
        respuesta = self.client.post(f'/api/pedidos/{pk}/estado/', {'estado': estado}, format='json')
        self.assertEqual(respuesta.status_code, 200, respuesta.data)
        return respuesta.data

    def test_ruta_propia_y_backend_jwt(self):
        self.assertEqual(self.client.get('/admin/').status_code, 404)
        self.assertContains(self.client.get('/usuarios/'), 'dulcearte/panel.js')
        self.assertEqual(self.client.get('/api/insumos/').status_code, 401)
        self.iniciar(self.cocina)
        self.assertEqual(self.client.get('/api/usuarios/').status_code, 403)
        self.assertEqual(self.client.get('/api/despachos/').status_code, 403)

    @override_settings(CORS_ALLOWED_ORIGINS=['https://panel.example'])
    def test_preflight_para_frontend_separado(self):
        cabeceras = {
            'HTTP_ACCESS_CONTROL_REQUEST_METHOD': 'PATCH',
            'HTTP_ACCESS_CONTROL_REQUEST_HEADERS': 'authorization, content-type',
        }
        aceptada = self.client.options('/api/pedidos/1/', HTTP_ORIGIN='https://panel.example', **cabeceras)
        self.assertEqual(aceptada.headers.get('Access-Control-Allow-Origin'), 'https://panel.example')
        rechazada = self.client.options('/api/pedidos/1/', HTTP_ORIGIN='https://otro.example', **cabeceras)
        self.assertNotIn('Access-Control-Allow-Origin', rechazada.headers)

    def test_usuarios_roles_busqueda_y_protecciones(self):
        self.iniciar(self.admin)
        cocina = Group.objects.get(name='Cocina')
        admin = Group.objects.get(name='Administrador')
        resultado = self.client.get('/api/usuarios/?rol=Repartidor').data
        self.assertEqual([usuario['last_name'] for usuario in resultado], ['Alonso', 'Bello'])
        self.assertEqual(len(self.client.get('/api/usuarios/?search=Zapata').data), 1)
        datos = {'username': 'cuenta-nueva', 'last_name': 'Bravo', 'password': self.clave,
                 'roles': [cocina.pk]}
        self.assertEqual(self.client.post('/api/usuarios/', {**datos, 'password': '12345678'}, format='json').status_code, 400)
        self.assertEqual(self.client.post('/api/usuarios/', {**datos, 'roles': [admin.pk]}, format='json').status_code, 400)
        objetivo = self.crear('usuarios', datos)
        self.assertTrue(User.objects.get(pk=objetivo).check_password(self.clave))
        self.assertEqual(self.actualizar('usuarios', objetivo, {'first_name': 'Amanda'})['first_name'], 'Amanda')
        url = f'/api/usuarios/{objetivo}/'
        self.assertEqual(self.client.patch(url, {'is_superuser': True}, format='json').status_code, 403)
        self.assertEqual(self.client.patch(url, {'permisos': [1]}, format='json').status_code, 403)
        self.assertEqual(self.client.post(f'/api/usuarios/{self.root.pk}/restablecer-clave/',
                                         {'password': self.clave_nueva}, format='json').status_code, 403)
        self.assertEqual(self.client.get('/api/roles/').status_code, 403)
        self.iniciar(self.root)
        permiso = Permission.objects.get(content_type__app_label='pasteleria', codename='add_insumo')
        rol = self.crear('roles', {'nombre': 'Inventario especial', 'permisos': [permiso.pk]})
        self.actualizar('roles', rol, {'nombre': 'Inventario auxiliar'})
        self.assertEqual(self.actualizar('usuarios', objetivo, {'roles': [rol], 'permisos': [permiso.pk]})['roles'], [rol])
        self.assertEqual(self.client.delete(f'/api/roles/{rol}/').status_code, 400)
        self.iniciar(self.admin)
        self.assertEqual(self.client.post(url + 'estado/', {'is_active': False}, format='json').status_code, 403)

    def test_estado_y_cambios_de_clave(self):
        token = self.iniciar(self.cocina)
        self.iniciar(self.admin)
        estado = f'/api/usuarios/{self.cocina.pk}/estado/'
        self.assertEqual(self.client.post(estado, {'is_active': False}, format='json').status_code, 204)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')
        self.assertEqual(self.client.get('/api/cuenta/').status_code, 401)
        self.iniciar(self.admin)
        self.assertEqual(self.client.post(estado, {'is_active': True}, format='json').status_code, 204)
        restablecer = f'/api/usuarios/{self.cocina.pk}/restablecer-clave/'
        self.assertEqual(self.client.post(restablecer, {'password': self.clave_nueva}, format='json').status_code, 204)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')
        self.assertEqual(self.client.get('/api/cuenta/').status_code, 401)
        self.iniciar(self.cocina, self.clave_nueva)
        url = '/api/cuenta/cambiar-clave/'
        self.assertEqual(self.client.post(url, {'actual': 'incorrecta', 'password': self.clave}, format='json').status_code, 400)
        self.assertEqual(self.client.post(url, {'actual': self.clave_nueva, 'password': self.clave}, format='json').status_code, 204)
        self.assertEqual(self.client.get('/api/cuenta/').status_code, 401)
        self.iniciar(self.cocina)

    @override_settings(STORAGES={
        'default': {'BACKEND': 'django.core.files.storage.InMemoryStorage'},
        'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
    })
    def test_crud_inventario_y_despacho(self):
        self.iniciar(self.admin)
        insumo = self.crear('insumos', {'nombre': 'Harina', 'unidad_medida': 'g', 'stock_actual': '20'})
        producto = self.crear('productos', {'nombre': 'Torta', 'precio_base': '1000'})
        receta = self.crear('recetas', {'producto': producto, 'insumo': insumo, 'cantidad_requerida': '3'})
        datos = {
            'cliente_nombre': 'Cliente prueba', 'cliente_telefono': '12345678',
            'producto': producto, 'cantidad': 2, 'direccion_entrega': 'Los Alerces 20',
            'detalles_personalizacion': 'Chocolate', 'fecha_hora_entrega': '2026-12-15T20:00:00Z',
        }
        cancelado = self.crear('pedidos', datos)
        self.avanzar(cancelado, 'EN_PREPARACION')
        self.assertEqual(Insumo.objects.get(pk=insumo).stock_actual, 14)
        self.actualizar('recetas', receta, {'cantidad_requerida': '4'})
        self.avanzar(cancelado, 'CANCELADO')
        self.assertEqual(Insumo.objects.get(pk=insumo).stock_actual, 20)
        self.assertEqual(self.client.delete(f'/api/pedidos/{cancelado}/').status_code, 204)

        listo = self.crear('pedidos', datos)
        self.actualizar('pedidos', listo, {'cliente_nombre': 'Ana'})
        for estado in ('EN_PREPARACION', 'HORNEADO_DECORADO', 'CONTROL_CALIDAD', 'LISTO'):
            self.avanzar(listo, estado)
        self.assertEqual(len(self.client.get('/api/pedidos/?estado=LISTO&search=Ana').data), 1)

        despacho = self.crear('despachos', {'pedido': listo, 'repartidor': self.repartidor.pk})
        self.assertEqual(self.actualizar('despachos', despacho, {'direccion_entrega': 'Los Alerces 35'})['direccion_entrega'], 'Los Alerces 35')
        self.iniciar(self.otro_repartidor)
        self.assertEqual(self.client.get('/api/despachos/').data, [])
        url = f'/api/despachos/{despacho}/'
        self.assertEqual(self.client.post(url + 'confirmar/', {}, format='json').status_code, 404)
        self.iniciar(self.repartidor)
        self.assertEqual(self.client.patch(url, {'direccion_entrega': 'Otra'}, format='json').status_code, 403)
        self.assertEqual(self.client.post(url + 'confirmar/', {}, format='json').status_code, 400)
        imagen = BytesIO()
        Image.new('RGB', (5, 5)).save(imagen, 'PNG')
        firma = 'data:image/png;base64,' + base64.b64encode(imagen.getvalue()).decode('ascii')
        respuesta = self.client.post(
            url + 'confirmar/', {'firma_digital': firma, 'comprobante_foto': firma}, format='json',
        )
        self.assertEqual(respuesta.status_code, 200, respuesta.data)
        self.assertEqual(Pedido.objects.get(pk=listo).estado, 'ENTREGADO')
        comprobante = self.client.get(url + 'comprobante/')
        self.assertEqual(comprobante.status_code, 200)
        self.assertEqual(b''.join(comprobante.streaming_content), imagen.getvalue())
        self.iniciar(self.admin)
        self.assertEqual(self.actualizar('despachos', despacho, {'direccion_entrega': 'Los Alerces 45'})['direccion_entrega'], 'Los Alerces 45')
        for recurso, pk in [('despachos', despacho), ('pedidos', listo), ('recetas', receta),
                            ('productos', producto), ('insumos', insumo)]:
            self.assertEqual(self.client.delete(f'/api/{recurso}/{pk}/').status_code, 204)


    def preparar_receta(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {AccessToken.for_user(self.cocina)}')
        producto = Producto.objects.create(nombre='Queque casero', precio_base=4000)
        harina = Insumo.objects.create(nombre='Harina', unidad_medida='Gramos', stock_actual=1000)
        huevos = Insumo.objects.create(nombre='Huevos', unidad_medida='Unidades', stock_actual=20)
        return producto, harina, huevos

    def test_recetas_agrupadas_busqueda_y_permisos(self):
        producto, harina, huevos = self.preparar_receta()
        RecetaItem.objects.create(producto=producto, insumo=harina, cantidad_requerida=250)
        RecetaItem.objects.create(producto=producto, insumo=huevos, cantidad_requerida=2)
        otro = Producto.objects.create(nombre='Pan', precio_base=2000)
        RecetaItem.objects.create(producto=otro, insumo=harina, cantidad_requerida=100)
        Producto.objects.create(nombre='Sin receta', precio_base=1)
        url = '/api/recetas/agrupadas/'
        self.assertEqual(len(self.client.get(url).data), 2)
        esperado = [{'id': producto.pk, 'nombre': producto.nombre, 'cantidad_ingredientes': 2}]
        self.assertEqual(self.client.get(url, {'search': 'Queque'}).data, esperado)
        self.assertEqual(self.client.get(url, {'search': 'Harina Huevos'}).data, esperado)
        self.assertEqual(self.client.get(url, {'search': 'Harina', 'producto': producto.pk}).data, esperado)
        detalle = self.client.get(f'{url}{producto.pk}/').data
        self.assertEqual(
            [(item['insumo_nombre'], item['cantidad_requerida'], item['unidad_medida']) for item in detalle['ingredientes']],
            [('Harina', '250.00', 'Gramos'), ('Huevos', '2.00', 'Unidades')],
        )
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {AccessToken.for_user(self.admin)}')
        self.assertEqual(self.client.get(url).status_code, 200)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {AccessToken.for_user(self.repartidor)}')
        self.assertEqual(self.client.get(url).status_code, 403)
        self.assertEqual(self.client.delete(f'{url}{producto.pk}/').status_code, 403)

    def test_edicion_agrupada_atomica_y_stock_bom(self):
        producto, harina, huevos = self.preparar_receta()
        azucar = Insumo.objects.create(nombre='Azúcar', unidad_medida='Gramos', stock_actual=1000)
        ingredientes = [
            {'insumo': harina.pk, 'cantidad_requerida': '250'},
            {'insumo': huevos.pk, 'cantidad_requerida': '2'},
        ]
        recurso = 'recetas/agrupadas'
        url = f'/api/{recurso}/{producto.pk}/'
        datos = {'producto': producto.pk, 'ingredientes': ingredientes}
        self.assertEqual(self.crear(recurso, datos), producto.pk)
        self.assertEqual(self.client.post(f'/api/{recurso}/', datos, format='json').status_code, 400)
        self.assertEqual(self.client.patch(url, {'ingredientes': [ingredientes[0]] * 2}, format='json').status_code, 400)
        id_harina = producto.ingredientes.get(insumo=harina).pk
        nuevos = [{'insumo': harina.pk, 'cantidad_requerida': '300'}, {'insumo': azucar.pk, 'cantidad_requerida': '150'}]
        with patch.object(RecetaItem.objects, 'create', side_effect=IntegrityError):
            respuesta = self.client.patch(url, {'ingredientes': nuevos}, format='json')
        self.assertEqual(respuesta.status_code, 400)
        self.assertEqual(dict(producto.ingredientes.values_list('insumo_id', 'cantidad_requerida')), {harina.pk: 250, huevos.pk: 2})

        pedido = self.crear('pedidos', {
            'cliente_nombre': 'Cliente', 'cliente_telefono': '123456789', 'producto': producto.pk, 'cantidad': 2,
            'detalles_personalizacion': 'Sin cambios', 'fecha_hora_entrega': '2026-12-15T20:00:00Z',
        })
        self.avanzar(pedido, 'EN_PREPARACION')
        harina.refresh_from_db()
        huevos.refresh_from_db()
        self.assertEqual((harina.stock_actual, huevos.stock_actual), (500, 16))

        self.actualizar(recurso, producto.pk, {'ingredientes': nuevos})
        self.assertEqual(producto.ingredientes.get(insumo=harina).pk, id_harina)
        self.assertEqual(set(producto.ingredientes.values_list('insumo_id', flat=True)), {harina.pk, azucar.pk})
        self.assertEqual(self.client.delete(url).status_code, 204)
        self.assertTrue(Producto.objects.filter(pk=producto.pk).exists())
        self.assertFalse(producto.ingredientes.exists())
        self.avanzar(pedido, 'CANCELADO')
        harina.refresh_from_db()
        huevos.refresh_from_db()
        azucar.refresh_from_db()
        self.assertEqual((harina.stock_actual, huevos.stock_actual, azucar.stock_actual), (1000, 20, 1000))
