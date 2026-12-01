# Dulce Arte – Evaluación 4

Sistema de Trazabilidad y Gestión de Pedidos para Pastelería Artesanal. Asignatura: Desarrollo Backend.

## 1. Descripción y objetivos

Dulce Arte centraliza la recepción de pedidos personalizados, el inventario, las recetas, la preparación y el despacho. Permite seguir cada pedido hasta su entrega, automatizar el consumo de ingredientes y administrar usuarios y permisos.

## 2. Funcionalidades

- Administración de insumos, productos, recetas, pedidos y despachos mediante un panel propio.
- Inventario: nombre, unidad de medida, stock actual y mínimo; búsqueda y filtros.
- Recetas agrupadas por producto (BOM), con cantidades de ingredientes y validación de duplicados.
- Pedidos: cliente, teléfono, producto, cantidad, personalización y fecha de entrega.
- Kanban: RECIBIDO, EN_PREPARACION, HORNEADO_DECORADO, CONTROL_CALIDAD, LISTO, ENTREGADO y CANCELADO.
- Despachos: asignación de repartidor, dirección, firma digital del cliente y comprobante fotográfico opcional.
- Usuarios: creación, edición, activación, desactivación, restablecimiento de contraseña y cambio de contraseña propia.

### Roles

| Rol | Funciones |
|---|---|
| Administrador | Gestión de entidades y cuentas operativas según permisos. |
| Cocina | Consulta de pedidos y avance de preparación. |
| Repartidor | Consulta de despachos asignados y confirmación de entrega. |
| Superusuario | Gestión de permisos protegidos y asignación del rol Administrador. |

### Reglas de negocio

El consumo de insumos se calcula multiplicando las cantidades de la receta por la cantidad solicitada. Se valida la disponibilidad antes de iniciar la preparación y se muestra un mensaje si el stock es insuficiente. El descuento se aplica una sola vez y se revierte al cancelar cuando corresponde. La edición de producto y cantidad queda restringida cuando ya se consumieron insumos. La confirmación de despacho actualiza el pedido a entregado según las validaciones del sistema.

## 3. Tecnologías

Python, Django, Django REST Framework, Simple JWT, PostgreSQL, HTML5, CSS3, JavaScript, Pillow, Gunicorn, Nginx, Git, GitHub, AWS EC2, RDS, S3, API Gateway, Application Load Balancer, CloudWatch, SNS, Docker, SonarQube y OWASP ZAP.

## 4. Arquitectura desplegada

Región AWS: us-east-1 (Norte de Virginia).

```mermaid
flowchart TD
    U[Navegador] -->|HTTPS| F[EC2 Frontend - Nginx]
    S[S3 privado - CSS y JS] -->|Sincronización mediante IAM| F
    F -->|HTTPS /api| G[API Gateway HTTP API]
    G --> V[VPC Link]
    V --> A[ALB interno]
    A -->|HTTP 8080| B[EC2 Backend - Nginx y Gunicorn / Django REST]
    B -->|PostgreSQL 5432 TLS| D[RDS PostgreSQL]
    B -. Métricas .-> C[CloudWatch]
    C -. Alarma .-> N[SNS]
    D --> R[Backups y snapshots]
```

| Componente | Recurso y función |
|---|---|
| EC2 Frontend | `dulce-arte-frontend`: Nginx sirve HTML, CSS y JavaScript sin depender de Django para servir la interfaz. |
| EC2 Backend | `dulce-arte-server`: Django REST Framework, Gunicorn (`dulcearte-e4.service`) y Nginx en puerto 8080. Gunicorn escucha localmente en 8001. |
| RDS | `dulce-arte-db`, PostgreSQL 18.3, base `dulce_arte_db`, db.t3.micro. |
| S3 | `dulce-arte-recursos-e4`: recursos CSS y JS privados, versionado y SSE-S3. |
| API Gateway | `dulce-arte-api`: HTTP API, ruta `ANY /api/{proxy+}`, etapa `$default`. |
| VPC Link y ALB | `dulce-arte-vpc-link`, `dulce-arte-alb` interno y grupo `dulce-arte-backend-tg`. |
| CloudWatch | Alarma `dulce-arte-backend-cpu-alta`. |

Frontend de demostración: https://54.236.74.241/ (IP pública sujeta a cambios y disponibilidad del laboratorio).

API Gateway: https://oc4i1hik3e.execute-api.us-east-1.amazonaws.com

El navegador consume la API por el mismo origen del frontend, usando `/api/`. Nginx reenvía las peticiones HTTPS a API Gateway, que utiliza VPC Link y ALB interno para llegar al backend. Se eligió HTTP API por su simplicidad, integración HTTP privada y capacidad de limitar solicitudes. La autenticación JWT se verifica en Django, no en un autorizador de API Gateway.

S3 almacena los recursos estáticos; se sincronizan al servidor frontend con AWS CLI y Nginx sirve la copia local. El navegador no accede directamente al bucket. Se utiliza el perfil `LabInstanceProfile`, ya que AWS Academy impidió crear un rol IAM personalizado. El perfil disponible tiene permisos más amplios que los deseados.

## 5. Estructura del repositorio

```text
DulceArte/
├── config/
│   ├── settings.py
│   ├── urls.py
│   ├── wsgi.py
│   └── asgi.py
├── pasteleria/
│   ├── migrations/
│   ├── templates/
│   ├── static/dulcearte/
│   │   ├── panel.css
│   │   └── panel.js
│   ├── models.py
│   ├── views.py
│   ├── urls.py
│   ├── api_urls.py
│   ├── api_views.py
│   ├── accounts_api.py
│   ├── serializers.py
│   └── tests.py
├── manage.py
├── modelo_3em.png
├── requirements.txt
├── README.md
└── prompts_ia.md
```

## 6. Instalación local

Requisitos: Python compatible con Django 6.1.2 (3.12 o superior, según las dependencias), PostgreSQL, Git y pip.

```bash
git clone --branch evaluacion-4 --single-branch https://github.com/bryan124578/bryan_DulceArte.git
cd bryan_DulceArte
python -m venv venv
```

Activar en Windows PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
```

En Linux:

```bash
source venv/bin/activate
```

```bash
pip install -r requirements.txt
```

Crear previamente una base PostgreSQL y un usuario con permisos sobre su esquema. Configurar las variables de entorno:

| Variable | Valor de ejemplo |
|---|---|
| DULCE_DB_NAME | dulce_arte_db |
| DULCE_DB_USER | dulce_usuario |
| DULCE_DB_PASSWORD | Contraseña del usuario PostgreSQL |
| DULCE_DB_HOST | localhost |
| DULCE_DB_PORT | 5432 |
| DJANGO_DEBUG | true (solo desarrollo) |
| DJANGO_ALLOWED_HOSTS | localhost 127.0.0.1 |
| DJANGO_SECRET_KEY | Clave privada estable |

En PowerShell se asignan mediante `$env:NOMBRE = 'valor'`; en Linux mediante `export NOMBRE='valor'`. No publicar valores secretos.

```bash
python manage.py migrate
python manage.py check
```

En una instalación nueva sin cuentas, crear el primer administrador:

```bash
python manage.py createsuperuser
```

```bash
python manage.py runserver
```

Abrir http://127.0.0.1:8000/. Para ejecutar las pruebas automatizadas usar `python manage.py test` con una configuración PostgreSQL que permita crear una base de pruebas.

## 7. API REST y autenticación

El inicio de sesión utiliza `POST /api/auth/token/` con `username` y `password` en JSON. Las peticiones protegidas incluyen `Authorization: Bearer <access>`. El token de acceso dura 30 minutos y se invalida al cambiar la contraseña. Django verifica la cuenta y sus permisos.

| Recurso | Endpoint |
|---|---|
| Autenticación | /api/auth/token/ |
| Insumos | /api/insumos/ |
| Productos | /api/productos/ |
| Recetas | /api/recetas/ |
| Recetas agrupadas | /api/recetas/agrupadas/ |
| Pedidos | /api/pedidos/ |
| Despachos | /api/despachos/ |
| Usuarios | /api/usuarios/ |
| Roles | /api/roles/ |
| Mi cuenta | /api/cuenta/ |
| Cambio de contraseña | /api/cuenta/cambiar-clave/ |

Los recursos admiten las operaciones CRUD que correspondan a sus permisos y reglas de negocio. Las peticiones y respuestas utilizan JSON cuando poseen cuerpo; DELETE exitoso devuelve 204 sin contenido.

### Evidencias funcionales

Pruebas realizadas desde el navegador y API Gateway:

| Operación | Resultado observado |
|---|---|
| GET sin autenticación | 401 Unauthorized |
| GET autenticado | 200 OK |
| POST insumo de prueba | 201 Created |
| GET detalle | 200 OK |
| PATCH stock de 100 a 200 gramos | 200 OK |
| DELETE insumo de prueba | 204 No Content |

La prueba se hizo con un insumo ficticio, eliminado al finalizar. Las respuestas incluyen `Apigw-Requestid`, que evidencia el paso por API Gateway. Una consulta directa a RDS confirmó 3 insumos con los mismos valores del panel y 16 pedidos al momento de la prueba del 1 de diciembre de 2026.

## 8. Despliegue y seguridad

### Backend

Instalar las dependencias en un entorno virtual, configurar las variables de PostgreSQL con el endpoint privado de RDS y aplicar migraciones. Usar `DJANGO_DEBUG=false`, una `DJANGO_SECRET_KEY` estable y privada y `DJANGO_ALLOWED_HOSTS` apropiado. Gunicorn se ejecuta mediante systemd y Nginx expone únicamente `/api/` y una ruta de salud en el puerto 8080 al ALB. La ruta de salud comprueba Nginx, no la disponibilidad de PostgreSQL. Conservar los comprobantes y archivos de medios al actualizar el backend.

### Frontend

El despliegue separa las plantillas del panel y sus recursos estáticos, convirtiendo las plantillas en HTML estático con la configuración de sección y API correspondiente. Nginx publica las páginas y reenvía `/api/` al endpoint HTTPS de API Gateway. La sincronización de recursos desde S3 es manual:

```bash
sudo aws s3 sync s3://dulce-arte-recursos-e4/static/ /var/www/dulcearte-s3/static/
```

Nginx sirve `/static/` desde `/var/www/dulcearte-s3`. La generación de páginas estáticas y los archivos de configuración específicos de AWS requieren reproducir la configuración del servidor; este apartado describe el despliegue y no constituye un script automatizado de infraestructura.

### Medidas de protección

- Contraseñas almacenadas mediante los mecanismos de hash y salt de Django, no como texto plano.
- Autenticación JWT y autorización por roles y permisos del backend.
- HTTPS entre navegador y frontend, y entre frontend y API Gateway. El tramo interno ALB–backend utiliza HTTP.
- RDS sin acceso público, cifrado en reposo y conexión TLS 1.3 comprobada. El grupo `rds-ec2-1` permite TCP 5432 desde `ec2-rds-1`. La aplicación utiliza un usuario PostgreSQL dedicado; la conexión cifrada observada no demuestra por sí sola verificación de identidad del servidor.
- S3 con bloqueo de acceso público, ACL deshabilitadas, SSE-S3 y versionado.
- Cabeceras de seguridad del frontend: CSP, HSTS, X-Frame-Options, X-Content-Type-Options, Referrer-Policy, Permissions-Policy y Cache-Control.
- Secretos de producción almacenados fuera del repositorio.

### Limitación de solicitudes

API Gateway limita las solicitudes en la etapa `$default`. Se probó temporalmente con 2 solicitudes por segundo y una ráfaga de 5; una prueba de 50 solicitudes concurrentes obtuvo 49 respuestas 401 y una 429 (Too Many Requests). El límite es de mejor esfuerzo. Después se dejó configurado en 20 solicitudes por segundo y ráfaga de 50. El rate limiting complementa la autenticación y no sustituye una protección integral contra DDoS.

## 9. Monitorización y respaldos

CloudWatch monitorea `CPUUtilization` del backend. La alarma `dulce-arte-backend-cpu-alta` se activa si la CPU supera el 80 % en un periodo de cinco minutos (1 de 1 puntos). Se comprobó su estado correcto y el gráfico de métricas. Se configuró una acción SNS mediante el tema `dulce-arte-alertas`; la recepción efectiva por correo requiere confirmar la suscripción y no se da por demostrada.

RDS tiene respaldos automáticos con retención de siete días y snapshot manual `dulce-arte-e4-respaldo`, verificado como disponible. Un snapshot manual se conserva hasta su eliminación. La restauración permite crear otra instancia y validar los datos antes de cambiar el endpoint del backend. No se afirma haber realizado una restauración efectiva.

## 10. Análisis de seguridad

### SonarQube (SAST)

Análisis estático de `config` y `pasteleria` con SonarQube Community y SonarScanner en Docker. Quality Gate aprobado. Dos hallazgos de seguridad se clasificaron como falsos positivos tras revisar las claves `password` de mensajes de validación, que no eran contraseñas incrustadas. Seguridad A después de esa revisión; quedaron observaciones de fiabilidad y mantenibilidad (promesas JavaScript y accesibilidad). El análisis no equivale a una auditoría completa ni a cobertura de pruebas medida.

### OWASP ZAP (DAST)

Escaneo baseline sobre el frontend HTTPS, sin autenticación. Resultados registrados: inicial 54 PASS, 14 WARN y 0 FAIL; segunda ejecución 61 PASS, 7 WARN y 0 FAIL, tras aplicar cabeceras de seguridad y ocultar la versión pública de Nginx. Las alertas restantes requieren revisión o justificación (CSP con estilos inline, caché, información de autenticación y otras). Ocultar la versión no demuestra que el software esté actualizado. El análisis pasivo no cubre todas las operaciones autenticadas ni garantiza ausencia de vulnerabilidades.

Los informes HTML generados y las capturas de las pruebas forman parte de las evidencias de evaluación, que se documentan por separado.

## 11. Estado y autoría

Versión académica de Evaluación 4. Se comprobó el flujo de inventario, pedidos, Kanban, despachos, CRUD, autenticación, conexión a RDS, API Gateway, S3, respaldos y monitorización. La separación de infraestructura no elimina la dependencia del frontend respecto a la API para operaciones con datos.

Autor: Bryan Contreras.

Repositorio: https://github.com/bryan124578/bryan_DulceArte

Rama de entrega: `evaluacion-4`. La rama original `main` conserva la entrega anterior.
