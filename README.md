Dulce Arte
Sistema de Trazabilidad y Gestión de Pedidos para Pastelería Artesanal
1. Descripción del proyecto
Dulce Arte es un sistema web desarrollado para gestionar y controlar los procesos operativos de una pastelería artesanal. Su objetivo es mejorar la coordinación entre la recepción de pedidos personalizados, la disponibilidad de insumos, la preparación de productos y su posterior despacho al cliente.
El sistema permite centralizar la información de clientes, pedidos, productos, recetas, inventario y entregas, facilitando el seguimiento de cada pedido desde su registro hasta su entrega final.
Dulce Arte se desarrolló para la asignatura Desarrollo Backend. Esta versión corresponde a la Evaluación 4.
2. Objetivos del sistema
•	Digitalizar el registro y administración de pedidos personalizados.
•	Mantener un control actualizado de los insumos disponibles en bodega.
•	Automatizar el descuento de ingredientes según las recetas de cada producto.
•	Visualizar el estado de preparación de los pedidos mediante un tablero Kanban.
•	Coordinar la asignación de repartidores y los despachos.
•	Registrar la confirmación de entrega mediante firma digital o comprobante.
•	Administrar los usuarios y sus permisos de acceso.
3. Funcionalidades principales
3.1. Gestión de usuarios y autenticación
El sistema incorpora autenticación de usuarios y control de acceso según sus roles.
Los perfiles contemplados son:
•	Administrador: administra usuarios, productos, insumos, pedidos, recetas y despachos.
•	Cocina: consulta los pedidos y gestiona su avance en el proceso de preparación.
•	Repartidor: consulta los despachos asignados y registra la confirmación de entrega.
3.2. Gestión de productos
Permite registrar, consultar, modificar y administrar los productos ofrecidos por la pastelería.
Cada producto puede incluir:
•	Nombre.
•	Descripción.
•	Precio base.
•	Receta asociada.
•	Ingredientes necesarios para su elaboración.
3.3. Gestión de insumos e inventario
Permite administrar los ingredientes y materiales disponibles en bodega.
Cada insumo considera:
•	Nombre.
•	Unidad de medida.
•	Stock actual.
•	Stock mínimo.
El sistema permite controlar las existencias y mantener un seguimiento de los movimientos de inventario asociados a los pedidos.
3.4. Recetas y Lista de Materiales (BOM)
Cada producto puede tener una receta compuesta por distintos ingredientes y cantidades necesarias para su elaboración.
Al gestionar un pedido, el sistema utiliza la receta asociada para calcular los insumos requeridos y realizar el descuento correspondiente del inventario, de acuerdo con las reglas de negocio implementadas.
3.5. Gestión de pedidos personalizados
Permite registrar pedidos considerando información como:
•	Nombre del cliente.
•	Número de teléfono.
•	Producto solicitado.
•	Cantidad.
•	Detalles de personalización.
•	Fecha y hora de entrega.
•	Información adicional del pedido.
También permite consultar, modificar y cancelar pedidos, aplicando las reglas correspondientes para el inventario.
3.6. Tablero Kanban
El sistema incorpora un tablero visual para realizar el seguimiento del proceso de elaboración de cada pedido.
Los estados del flujo de trabajo son:
1.	RECIBIDO.
2.	EN_PREPARACION.
3.	HORNEADO_DECORADO.
4.	CONTROL_CALIDAD.
5.	LISTO.
6.	ENTREGADO.
También se contempla el estado CANCELADO para los pedidos anulados.
El tablero permite visualizar el avance de los pedidos y controlar su transición entre las distintas etapas de producción.
3.7. Gestión de despachos
Permite gestionar la entrega de los pedidos que se encuentran listos.
Sus funcionalidades incluyen:
•	Asignación de repartidores.
•	Registro de dirección de entrega.
•	Consulta de despachos.
•	Registro de comprobantes de entrega.
•	Captura de firma digital.
•	Confirmación de entrega del pedido.
Una vez confirmada la entrega, el pedido puede pasar al estado correspondiente de finalización.
3.8. Panel de gestión
El panel de Dulce Arte permite gestionar insumos, productos, recetas, pedidos y despachos. Cada usuario puede cambiar su contraseña en Mi cuenta.
Los administradores pueden crear y editar cuentas, asignar roles operativos sin permisos adicionales, activar o desactivar cuentas y restablecer contraseñas. Los superusuarios pueden gestionar los roles y permisos de Django, asignar el rol Administrador y administrar cuentas protegidas. Los repartidores consultan sus despachos asignados y confirman entregas mediante la firma del cliente.

4. Tecnologías utilizadas
Tecnología	Utilización
Python	Lenguaje de programación principal
Django	Framework de desarrollo backend
Django REST Framework	Desarrollo de API REST
PostgreSQL	Sistema de gestión de base de datos
HTML5	Estructura de las interfaces
CSS3	Diseño y estilos
JavaScript	Funcionalidades interactivas
Pillow	Procesamiento de imágenes
Gunicorn	Servidor de aplicaciones WSGI
Nginx	Servidor web y proxy inverso
AWS EC2	Alojamiento de la aplicación
5. Arquitectura del sistema
El proyecto utiliza una arquitectura basada en Django, con PostgreSQL como sistema de persistencia de datos.
La aplicación se ejecuta en una instancia EC2 de Amazon Web Services.
El flujo de comunicación es el siguiente:
1.	El usuario accede al sistema desde un navegador web.
2.	Nginx recibe las solicitudes HTTP.
3.	Gunicorn gestiona la ejecución de la aplicación Django.
4.	Django procesa las solicitudes, aplica las reglas de negocio y consulta la base de datos.
5.	PostgreSQL almacena la información del sistema.
6.	La respuesta se entrega nuevamente al navegador.
6. Estructura del proyecto
La estructura principal del proyecto es la siguiente:
DulceArte/
│
├── config/
│   ├── settings.py
│   ├── urls.py
│   ├── wsgi.py
│   └── asgi.py
│
├── pasteleria/
│   ├── migrations/
│   ├── templates/
│   ├── models.py
│   ├── views.py
│   ├── urls.py
│   ├── accounts_api.py
│   ├── serializers.py
│   └── ...
│
├── templates/
│
├── static/
│
├── media/
│
├── manage.py
├── requirements.txt
├── README.md
└── prompts_ia.md
La estructura puede incluir archivos adicionales de configuración, recursos estáticos y plantillas según la implementación.
7. Requisitos para ejecutar el proyecto localmente
Para ejecutar el proyecto en un entorno local se requiere:
•	Python 3.12 o una versión compatible con las dependencias del proyecto.
•	PostgreSQL.
•	pip.
•	Git.
•	Un entorno virtual de Python.
8. Instalación y configuración local
8.1. Clonar el repositorio
git clone URL_DEL_REPOSITORIO
Ingresar a la carpeta:
cd DulceArte
8.2. Crear el entorno virtual
En Windows:
python -m venv venv
Activarlo:
.\venv\Scripts\Activate.ps1
En Linux:
python3 -m venv venv
source venv/bin/activate
8.3. Instalar dependencias
pip install -r requirements.txt
8.4. Configurar PostgreSQL
Conecta el proyecto a PostgreSQL mediante las variables de entorno `DULCE_DB_NAME`, `DULCE_DB_USER`, `DULCE_DB_PASSWORD`, `DULCE_DB_HOST` y `DULCE_DB_PORT`. Para una actualización, apunta a la base de datos existente.
Los parámetros necesarios son:
•	Nombre de la base de datos.
•	Usuario de PostgreSQL.
•	Contraseña.
•	Host.
•	Puerto.
No se deben publicar credenciales reales en el repositorio.
8.5. Aplicar migraciones
python manage.py migrate
8.6. Acceso inicial
Ingresa con el superusuario existente para administrar roles y permisos. En una instalación nueva sin cuentas, el responsable del despliegue puede crear el primer superusuario con `python manage.py createsuperuser`.
8.7. Ejecutar el servidor de desarrollo
python manage.py runserver
Abrir en el navegador:
http://127.0.0.1:8000/
9. API REST
El navegador inicia sesión con `POST /api/auth/token/` enviando `username` y `password` en JSON. Las solicitudes protegidas envían `Authorization: Bearer <access>`. El JWT dura 30 minutos y se invalida cuando cambia la contraseña. La API comprueba el estado y los roles de la cuenta en cada solicitud.
Los principales recursos disponibles son:
Recurso	Endpoint
Insumos	/api/insumos/
Productos	/api/productos/
Recetas	/api/recetas/
Pedidos	/api/pedidos/
Despachos	/api/despachos/
Usuarios	/api/usuarios/
Roles y permisos	/api/roles/
Mi cuenta	/api/cuenta/
Estos endpoints permiten consultar y gestionar información mediante las operaciones habilitadas y los permisos configurados en la aplicación.
10. Despliegue en AWS
El sistema puede desplegarse en Amazon EC2 con Ubuntu.
Componentes utilizados:
•	Amazon EC2 para alojar la aplicación.
•	PostgreSQL para persistencia de datos.
•	Gunicorn para ejecutar Django.
•	Nginx como servidor web y proxy inverso.
•	Archivos estáticos recopilados mediante collectstatic.
Por defecto, el panel y la API comparten el mismo origen. En dos instancias EC2, configura `DULCE_API_BASE=https://api.ejemplo.cl/api/` en el servidor que renderiza el panel y `DULCE_FRONTEND_ORIGINS=https://gestion.ejemplo.cl` en la API. Esta última admite varios orígenes exactos separados por espacios. Sirve ambos orígenes por HTTPS y los archivos estáticos del panel desde el frontend. Configura `DJANGO_ALLOWED_HOSTS`, `DJANGO_DEBUG=false` y una `DJANGO_SECRET_KEY` privada y estable para todos los procesos de la API. Conserva el almacenamiento de comprobantes al actualizar el backend.
11. Reglas de negocio implementadas
El sistema contempla las siguientes reglas:
•	Los pedidos deben mantener información del cliente y del producto solicitado.
•	Los productos pueden tener recetas asociadas con cantidades específicas de ingredientes.
•	El inventario se descuenta según los ingredientes requeridos por la receta.
•	Se controla que el descuento de inventario no se aplique más de una vez al mismo pedido.
•	Al cancelar un pedido con inventario previamente descontado, se realiza la devolución correspondiente.
•	Los pedidos avanzan por las etapas definidas del tablero Kanban.
•	Los despachos permiten asignar un repartidor a un pedido.
•	La entrega se confirma mediante la firma digital del cliente y admite un comprobante fotográfico opcional.
•	Los permisos de acceso se gestionan según los roles de usuario.
12. Seguridad y control de acceso
El sistema utiliza el mecanismo de autenticación de Django y su sistema de usuarios, grupos y permisos.
Se contemplan medidas como:
•	Autenticación para acceder a las funcionalidades protegidas.
•	Control de permisos según el rol del usuario.
•	Autenticación JWT para las solicitudes JSON y validación de contraseñas mediante las funciones de Django.
•	Uso de configuración de producción con DEBUG = False.
•	Configuración de hosts permitidos.
•	Separación entre la aplicación y la base de datos.
Las credenciales y claves privadas de infraestructura deben mantenerse fuera del repositorio.
13. Estado del proyecto
El repositorio contiene el panel de gestión y la API para su demostración y despliegue.
Se han realizado pruebas funcionales de los procesos de pedidos, inventario, avance Kanban y gestión de despachos.
El proyecto queda disponible para su demostración y evaluación académica.
14. Autoría
Proyecto: Sistema de Trazabilidad y Gestión de Pedidos para Pastelería Artesanal – Dulce Arte.
Asignatura: Desarrollo Backend.
Evaluación: Evaluación 4.
Repositorio: URL_DEL_REPOSITORIO.
Despliegue: Amazon Web Services (AWS EC2).
