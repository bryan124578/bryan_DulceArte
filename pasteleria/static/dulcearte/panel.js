const $ = (id) => document.getElementById(id);
const config = (id) => JSON.parse($(id).textContent);
const apiBase = new URL(config('api-base'), location.origin);
const estados = {
    RECIBIDO: 'Recibido',
    EN_PREPARACION: 'En preparación',
    HORNEADO_DECORADO: 'Horneado / Decorado',
    CONTROL_CALIDAD: 'Control de calidad',
    LISTO: 'Listo',
    ENTREGADO: 'Entregado',
    CANCELADO: 'Cancelado',
};
const flujo = Object.keys(estados);
const fecha = (valor) => valor ? new Date(valor).toLocaleString('es-CL') : '—';
const siNo = (valor) => valor ? 'Sí' : 'No';
const pedido = (dato) => `#${dato.id} · ${dato.cliente_nombre}`;
const usuario = (dato) => [dato.first_name, dato.last_name].filter(Boolean).join(' ') || dato.username;
const dato = (nombre, etiqueta, tipo = 'text', opciones = {}) => ({nombre, etiqueta, tipo, ...opciones});
const modulos = {
    kanban: {titulo: 'Tablero Kanban', recurso: 'pedidos', permiso: 'cocina'},
    insumos: {
        titulo: 'Insumos', permiso: 'cocina',
        columnas: [['Insumo', 'nombre'], ['Unidad', 'unidad_medida'], ['Stock actual', 'stock_actual'], ['Stock mínimo', 'stock_minimo']],
        campos: [
            dato('nombre', 'Nombre', 'text', {maxLength: 100}),
            dato('unidad_medida', 'Unidad de medida', 'text', {maxLength: 20}),
            dato('stock_actual', 'Stock actual', 'number', {min: 0, step: .01, valor: '0.00'}),
            dato('stock_minimo', 'Stock mínimo', 'number', {min: 0, step: .01, valor: '5.00'}),
        ],
    },
    productos: {
        titulo: 'Productos', permiso: 'cocina',
        columnas: [['Producto', 'nombre'], ['Precio base', 'precio_base'], ['Ingredientes', (r) => r.ingredientes.length]],
        campos: [
            dato('nombre', 'Nombre', 'text', {maxLength: 100}),
            dato('descripcion', 'Descripción', 'textarea', {opcional: true}),
            dato('precio_base', 'Precio base', 'number', {min: 0, step: .01}),
        ],
    },
    recetas: {
        titulo: 'Recetas', permiso: 'cocina',
        columnas: [
            ['Producto', (r) => boton(r.nombre, () => verReceta(r.id), 'nombre-receta')],
            ['Ingredientes', 'cantidad_ingredientes'],
        ],
    },
    pedidos: {
        titulo: 'Pedidos', permiso: 'cocina',
        columnas: [['Pedido', pedido], ['Producto', 'producto_nombre'], ['Cantidad', 'cantidad'], ['Estado', (r) => estados[r.estado]], ['Fecha de entrega', (r) => fecha(r.fecha_hora_entrega)]],
        campos: [
            dato('cliente_nombre', 'Cliente', 'text', {maxLength: 100}),
            dato('cliente_telefono', 'Teléfono', 'tel', {maxLength: 20}),
            dato('direccion_entrega', 'Dirección de entrega', 'text', {maxLength: 255, opcional: true}),
            dato('producto', 'Producto', 'select', {lista: 'productos', opcional: true}),
            dato('cantidad', 'Cantidad', 'number', {min: 1, step: 1, valor: 1}),
            dato('detalles_personalizacion', 'Detalles de personalización', 'textarea'),
            dato('fecha_hora_entrega', 'Fecha y hora de entrega', 'datetime-local'),
        ],
    },
    despachos: {
        titulo: 'Despachos', permiso: 'administrador',
        columnas: [['Pedido', (r) => `#${r.pedido} · ${r.cliente_nombre}`], ['Dirección', 'direccion_entrega'], ['Repartidor', 'repartidor_nombre'], ['Estado', (r) => r.completado ? 'Confirmado' : estados[r.pedido_estado]], ['Entrega programada', (r) => fecha(r.pedido_entrega)]],
        campos: [
            dato('pedido', 'Pedido', 'select', {lista: 'pedidos'}),
            dato('repartidor', 'Repartidor', 'select', {lista: 'repartidores', opcional: true}),
            dato('direccion_entrega', 'Dirección de entrega', 'text', {maxLength: 255}),
        ],
    },
    repartidor: {titulo: 'Mis entregas', recurso: 'despachos', permiso: 'repartidor'},
    usuarios: {
        titulo: 'Usuarios', permiso: 'administrador',
        columnas: [['Apellido', 'last_name'], ['Nombre', 'first_name'], ['Usuario', 'username'], ['Correo', 'email'], ['Roles', (r) => r.roles_nombres.join(', ')], ['Activo', (r) => siNo(r.is_active)]],
        campos: [
            dato('username', 'Usuario', 'text', {maxLength: 150}),
            dato('first_name', 'Nombre', 'text', {maxLength: 150, opcional: true}),
            dato('last_name', 'Apellido', 'text', {maxLength: 150, opcional: true}),
            dato('email', 'Correo electrónico', 'email', {maxLength: 254, opcional: true}),
            dato('roles', 'Roles', 'checks'),
        ],
    },
    roles: {
        titulo: 'Roles y permisos', permiso: 'superusuario',
        columnas: [['Rol', 'nombre'], ['Permisos asignados', (r) => r.permisos.length]],
        campos: [dato('nombre', 'Nombre del rol', 'text', {maxLength: 150}), dato('permisos', 'Permisos', 'checks')],
    },
    cuenta: {titulo: 'Mi cuenta'},
};
const ruta = (recurso, id, accion) => [recurso, id, accion].filter((item) => item != null).join('/') + '/';
let token = sessionStorage.getItem('dulce-token');
let perfil;
let seccion = config('seccion-inicial');
const modulo = () => modulos[seccion];
const recursoActual = () => modulo().recurso || seccion;
const lectura = (recurso, id) => api(ruta(recurso, id));
const escribir = (recurso, id, datos, accion) => api(ruta(recurso, id, accion), {
    method: !id || accion ? 'POST' : 'PATCH',
    body: datos,
});

function nodo(etiqueta, texto, clase) {
    const elemento = document.createElement(etiqueta);
    if (texto != null) elemento.textContent = texto;
    if (clase) elemento.className = clase;
    return elemento;
}

function boton(texto, accion, clase) {
    const control = nodo('button', texto, clase);
    control.type = 'button';
    control.addEventListener('click', () => atender(accion));
    return control;
}

function aviso(id, mensaje, error = false) {
    const elemento = $(id);
    elemento.textContent = mensaje;
    elemento.hidden = !mensaje;
    elemento.classList.toggle('error', error);
}

async function atender(accion) {
    try {
        await accion();
    } catch (error) {
        const destino = $('dialogo').open ? 'error-editor' : perfil ? 'aviso' : 'error-login';
        aviso(destino, error.message, true);
    }
}

function errores(datos) {
    if (Array.isArray(datos)) return datos.map(errores).join('\n');
    if (datos && typeof datos === 'object') {
        const campos = [
            ...Object.values(modulos).flatMap((m) => m.campos || []),
            dato('password', 'Contraseña'), dato('actual', 'Contraseña actual'),
        ];
        return Object.entries(datos).map(([campo, valor]) => {
            const etiqueta = campos.find((item) => item.nombre === campo)?.etiqueta;
            return etiqueta ? `${etiqueta}: ${errores(valor)}` : errores(valor);
        }).join('\n');
    }
    return String(datos || 'No se pudo completar la operación.');
}

function mostrarAcceso(mensaje = '') {
    token = null;
    perfil = null;
    sessionStorage.removeItem('dulce-token');
    if ($('dialogo').open) $('dialogo').close();
    $('carga').hidden = true;
    $('panel').hidden = true;
    $('contenido').replaceChildren();
    $('navegacion').replaceChildren();
    $('filtros').reset();
    aviso('aviso', '');
    $('acceso').hidden = false;
    aviso('error-login', mensaje, Boolean(mensaje));
    $('login').elements.username.focus();
}

async function api(rutaApi, {method = 'GET', body, binario = false} = {}) {
    const headers = {Accept: binario ? '*/*' : 'application/json'};
    if (body !== undefined) headers['Content-Type'] = 'application/json';
    if (token) headers.Authorization = `Bearer ${token}`;
    let respuesta;
    try {
        respuesta = await fetch(new URL(rutaApi, apiBase), {
            method, headers, body: body === undefined ? undefined : JSON.stringify(body), credentials: 'omit',
        });
    } catch {
        throw new Error('No se pudo conectar con Dulce Arte. Comprueba tu conexión e inténtalo de nuevo.');
    }
    if (respuesta.status === 401 && token) {
        mostrarAcceso('Tu sesión terminó. Ingresa nuevamente.');
        throw new Error('Tu sesión terminó. Ingresa nuevamente.');
    }
    if (!respuesta.ok) {
        const datos = await respuesta.json().catch(() => null);
        throw new Error(errores(datos));
    }
    if (respuesta.status === 204) return null;
    if (binario) return respuesta.blob();
    return respuesta.json();
}

async function listar(recurso, parametros = '') {
    return api(ruta(recurso) + (parametros ? `?${parametros}` : ''));
}

function permitido(nombre) {
    const permiso = modulos[nombre].permiso;
    return perfil && (!permiso || perfil[permiso]);
}

async function iniciarPanel() {
    perfil = await api('cuenta/');
    $('nombre-usuario').textContent = perfil.nombre;
    const registro = config('registro-inicial');
    if (!permitido(seccion)) {
        if (!['/', '/accounts/login/'].includes(location.pathname)) {
            aviso('aviso', 'Tu cuenta no tiene acceso a ese módulo.', true);
        }
        seccion = ['kanban', 'repartidor', 'cuenta'].find(permitido);
    }
    $('acceso').hidden = true;
    $('carga').hidden = true;
    $('panel').hidden = false;
    dibujarNavegacion();
    prepararSeccion();
    await cargar();
    if (registro && seccion === config('seccion-inicial')) {
        await editar(recursoActual(), registro === 'nuevo' ? null : await lectura(recursoActual(), registro));
    }
}

function dibujarNavegacion() {
    $('navegacion').replaceChildren();
    for (const [nombre, moduloNav] of Object.entries(modulos)) {
        if (!permitido(nombre)) continue;
        const enlace = nodo('a', moduloNav.titulo);
        enlace.href = nombre === 'cuenta' ? '/accounts/password_change/' : `/${nombre}/`;
        if (seccion === nombre) enlace.setAttribute('aria-current', 'page');
        $('navegacion').append(enlace);
    }
}

function opcionSelect(valor, etiqueta, elegido) {
    const opcion = nodo('option', etiqueta);
    opcion.value = valor;
    opcion.selected = String(valor) === String(elegido ?? '');
    return opcion;
}

function filtro(nombre, etiqueta, opciones) {
    const anterior = $('filtros').elements[nombre];
    const control = nodo('select');
    control.name = nombre;
    control.append(opcionSelect('', 'Todos'));
    for (const [valor, texto] of opciones) control.append(opcionSelect(valor, texto));
    if (anterior) control.value = [...control.options].some((item) => item.value === anterior.value) ? anterior.value : '';
    const campo = etiquetarCampo(etiqueta, control, 'filtro');
    if (anterior) anterior.closest('.campo').replaceWith(campo);
    else $('filtros-campos').append(campo);
}

function prepararSeccion() {
    $('titulo').textContent = modulo().titulo;
    $('nuevo').hidden = !(modulo().campos || ['kanban', 'recetas'].includes(seccion));
    $('nuevo').textContent = seccion === 'recetas' ? 'Crear receta' : 'Crear';
    $('filtros').hidden = seccion === 'cuenta';
    $('filtros-campos').replaceChildren();
    const recurso = recursoActual();
    if (recurso === 'pedidos') filtro('estado', 'Estado', Object.entries(estados));
    if (recurso === 'despachos') filtro('completado', 'Entrega', [['false', 'Pendiente'], ['true', 'Confirmada']]);
    if (recurso === 'productos') filtro('receta', 'Receta', [['true', 'Con receta'], ['false', 'Sin receta']]);
    if (recurso === 'insumos') filtro('stock', 'Inventario', [['bajo', 'Stock bajo']]);
    if (recurso === 'despachos') {
        filtro('estado_pedido', 'Estado del pedido', Object.entries(estados));
    }
    if (recurso === 'usuarios') filtro('activo', 'Cuenta', [['true', 'Activa'], ['false', 'Desactivada']]);
}

let numeroCarga = 0;
async function cargar() {
    const numero = ++numeroCarga;
    if (!perfil) return;
    if (seccion === 'cuenta') {
        const cuenta = nodo('section', null, 'tarjeta formulario');
        cuenta.append(nodo('p', perfil.nombre), boton('Cambiar mi contraseña', cambiarClave, 'primario'));
        $('contenido').replaceChildren(cuenta);
        return;
    }
    const recurso = recursoActual();
    const filtros = new URLSearchParams(new FormData($('filtros')));
    const [filas, opciones] = await Promise.all([
        listar(recurso === 'recetas' ? rutaRecetas : recurso, filtros.toString()),
        cargarOpcionesFiltro(recurso),
    ]);
    if (numero !== numeroCarga || !perfil) return;
    if (opciones) filtro(...opciones);
    $('contenido').replaceChildren(seccion === 'kanban' ? tablero(filas) : tabla(recurso, filas));
}

async function cargarOpcionesFiltro(recurso) {
    const controles = $('filtros').elements;
    if (recurso === 'usuarios' && !controles.rol) {
        const {roles} = await api('usuarios/opciones/');
        return ['rol', 'Rol', roles.map((rol) => [rol, rol])];
    }
    if (recurso === 'insumos') {
        const unidades = await api('insumos/unidades/');
        return ['unidad', 'Unidad de medida', unidades.map((unidad) => [unidad, unidad])];
    }
    if (recurso === 'recetas' && !controles.producto) {
        const productos = await listar('productos');
        return ['producto', 'Producto', productos.map(({id, nombre}) => [id, nombre])];
    }
    return null;
}

function tabla(recurso, filas) {
    if (!filas.length) return nodo('p', 'No se encontraron registros.', 'tarjeta');
    const contenedor = nodo('div', null, 'tabla');
    const tablaDatos = nodo('table');
    const encabezado = tablaDatos.createTHead().insertRow();
    const columnas = modulos[recurso].columnas;
    for (const texto of [...columnas.map(([etiqueta]) => etiqueta), 'Acciones']) {
        const celda = nodo('th', texto);
        celda.scope = 'col';
        encabezado.append(celda);
    }
    const cuerpo = tablaDatos.createTBody();
    for (const registro of filas) {
        const fila = cuerpo.insertRow();
        for (const [, campo] of columnas) {
            const valor = typeof campo === 'function' ? campo(registro) : registro[campo];
            const celda = fila.insertCell();
            if (valor instanceof Node) celda.append(valor);
            else celda.textContent = valor === '' || valor == null ? '—' : valor;
        }
        fila.insertCell().append(acciones(recurso, registro));
    }
    contenedor.append(tablaDatos);
    return contenedor;
}

function tablero(filas) {
    const contenedor = nodo('div', null, 'kanban');
    for (const estado of flujo.filter((id) => id !== 'CANCELADO' || $('filtros').elements.estado.value === id)) {
        const columna = nodo('section', null, 'columna');
        columna.append(nodo('h2', estados[estado]));
        for (const registro of filas.filter((fila) => fila.estado === estado)) {
            const tarjeta = nodo('article', null, 'tarjeta');
            tarjeta.append(nodo('h3', pedido(registro)), nodo('p', registro.producto_nombre || 'Pedido personalizado'),
                nodo('p', fecha(registro.fecha_hora_entrega)), acciones('pedidos', registro));
            columna.append(tarjeta);
        }
        if (columna.children.length === 1) columna.append(nodo('p', 'Sin pedidos'));
        contenedor.append(columna);
    }
    return contenedor;
}

function acciones(recurso, registro) {
    const grupo = nodo('div', null, 'acciones');
    if (recurso === 'recetas') {
        grupo.append(
            boton('Ver receta', () => verReceta(registro.id)),
            boton('Editar receta', () => editarReceta(registro.id)),
            boton('Eliminar receta', () => eliminarReceta(registro), 'peligro'),
        );
        return grupo;
    }
    grupo.append(boton('Ver', () => detalle(recurso, registro.id)));
    if (recurso === 'usuarios') {
        if (registro.editable) {
            grupo.append(
                boton('Editar', () => editar(recurso, registro)),
                boton(registro.is_active ? 'Desactivar' : 'Activar', () => confirmarEstadoUsuario(registro)),
                boton('Restablecer contraseña', () => restablecerClave(registro)),
            );
        }
        return grupo;
    }
    const puedeEditar = seccion !== 'repartidor';
    if (puedeEditar) grupo.append(boton('Editar', () => editar(recurso, registro)));
    const protegido = (recurso === 'pedidos' && registro.tiene_despacho) || (recurso === 'roles' && registro.reservado);
    if (seccion !== 'repartidor' && !protegido) {
        grupo.append(boton('Eliminar', () => eliminar(recurso, registro), 'peligro'));
    }
    if (recurso === 'pedidos') {
        const siguiente = flujo[flujo.indexOf(registro.estado) + 1];
        if (siguiente && flujo.indexOf(registro.estado) < flujo.indexOf('LISTO')) {
            grupo.append(boton(`Avanzar a ${estados[siguiente]}`, () => cambiarEstado(registro, siguiente)));
        }
        if (!['CANCELADO', 'ENTREGADO'].includes(registro.estado)) {
            grupo.append(boton('Cancelar pedido', () => cambiarEstado(registro, 'CANCELADO'), 'peligro'));
        }
    }
    if (recurso === 'despachos' && seccion === 'despachos') {
        grupo.append(boton('Subir comprobante', () => subirComprobante(registro)));
    }
    if (recurso === 'despachos' && !registro.completado && registro.pedido_estado === 'LISTO' && registro.puede_confirmar) {
        grupo.append(boton('Confirmar entrega', () => confirmarEntrega(registro), 'primario'));
    }
    return grupo;
}

function abrirDialogo(titulo, campos, operacion, texto = 'Guardar') {
    $('dialogo-titulo').textContent = titulo;
    $('campos').replaceChildren(...campos);
    aviso('error-editor', '');
    $('guardar').hidden = !operacion;
    $('guardar').textContent = texto;
    $('cancelar-dialogo').textContent = operacion ? 'Cancelar' : 'Cerrar';
    $('editor').onsubmit = (evento) => {
        evento.preventDefault();
        if (operacion) atender(() => enviarDialogo(operacion));
    };
    if (!$('dialogo').open) $('dialogo').showModal();
}

async function enviarDialogo(operacion) {
    const guardar = $('guardar');
    if (guardar.disabled) return;
    guardar.disabled = true;
    aviso('error-editor', '');
    try {
        await operacion(new FormData($('editor')));
    } finally {
        guardar.disabled = false;
    }
}

async function realizado(mensaje) {
    $('dialogo').close();
    aviso('aviso', mensaje);
    await cargar();
}

const singular = {insumos: 'insumo', productos: 'producto', pedidos: 'pedido', despachos: 'despacho', usuarios: 'usuario', roles: 'rol'};

async function detalle(recurso, id) {
    const registro = await lectura(recurso, id);
    const camposExtra = {
        productos: [['Descripción', 'descripcion'], ['Receta', (r) => r.ingredientes.map((item) => `${item.insumo_nombre} · ${item.cantidad_requerida}`).join('\n')]],
        pedidos: [['Teléfono', 'cliente_telefono'], ['Dirección', 'direccion_entrega'], ['Personalización', 'detalles_personalizacion'], ['Creado', (r) => fecha(r.creado_el)], ['Consumo de insumos aplicado', (r) => siNo(r.descuento_bom_aplicado)]],
        despachos: [['Entrega confirmada', (r) => fecha(r.fecha_entrega_real)]],
    };
    const lista = nodo('dl');
    for (const [etiqueta, campo] of [...modulos[recurso].columnas, ...(camposExtra[recurso] || [])]) {
        const valor = typeof campo === 'function' ? campo(registro) : registro[campo];
        lista.append(nodo('dt', etiqueta), nodo('dd', valor === '' || valor == null ? '—' : valor));
    }
    const campos = [lista];
    if (recurso === 'roles') {
        const permisos = await api('roles/opciones/');
        const nombres = permisos.filter((item) => registro.permisos.includes(item.id)).map((item) => item.codigo);
        lista.append(nodo('dt', 'Permisos'), nodo('dd', nombres.join('\n') || '—'));
    }
    if (registro.firma_digital) {
        const firma = nodo('img', null, 'firma');
        firma.src = registro.firma_digital;
        firma.alt = 'Firma del cliente';
        campos.push(nodo('h3', 'Firma del cliente'), firma);
    }
    if (registro.comprobante_foto) {
        campos.push(boton('Descargar comprobante', () => descargarComprobante(registro.id)));
    }
    abrirDialogo(`Detalle de ${singular[recurso]}`, campos);
}

async function descargarComprobante(id) {
    const blob = await api(ruta('despachos', id, 'comprobante'), {binario: true});
    const url = URL.createObjectURL(blob);
    const enlace = nodo('a');
    enlace.href = url;
    const extension = {'image/png': '.png', 'image/jpeg': '.jpg'}[blob.type] || '';
    enlace.download = `comprobante-${id}${extension}`;
    enlace.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function crearCampo(campo, valor, opciones) {
    if (campo.tipo === 'checks') {
        const grupo = nodo('fieldset', null, 'opcion');
        grupo.append(nodo('legend', campo.etiqueta));
        for (const item of opciones) {
            const control = nodo('input');
            control.type = 'checkbox';
            control.name = campo.nombre;
            control.value = item.id;
            control.checked = valor?.includes(item.id) || false;
            const label = nodo('label');
            label.append(control, item.codigo ? `${item.nombre} (${item.codigo})` : item.nombre);
            grupo.append(label);
        }
        if (!opciones.length) grupo.append(nodo('p', 'No hay roles disponibles para asignar.'));
        return grupo;
    }
    const tipoEtiqueta = ['select', 'textarea'].includes(campo.tipo) ? campo.tipo : 'input';
    const control = nodo(tipoEtiqueta);
    if (tipoEtiqueta === 'input') control.type = campo.tipo;
    control.name = campo.nombre;
    control.required = !campo.opcional;
    for (const atributo of ['maxLength', 'min', 'step', 'autocomplete', 'accept']) {
        if (campo[atributo] != null) control[atributo] = campo[atributo];
    }
    if (campo.tipo === 'select') {
        control.append(opcionSelect('', campo.opcional ? 'Sin asignar' : 'Selecciona una opción', valor));
        for (const item of opciones) control.append(opcionSelect(item.id, item.nombre, valor));
    } else if (campo.tipo !== 'file') {
        control.value = valor ?? campo.valor ?? '';
    }
    return etiquetarCampo(campo.etiqueta, control, 'editor');
}

function etiquetarCampo(etiqueta, control, prefijo) {
    const grupo = nodo('div', null, 'campo');
    const label = nodo('label', etiqueta);
    control.id = `${prefijo}-${control.name}`;
    label.htmlFor = control.id;
    grupo.append(label, control);
    return grupo;
}

function localFecha(valor) {
    const fechaLocal = new Date(valor);
    fechaLocal.setMinutes(fechaLocal.getMinutes() - fechaLocal.getTimezoneOffset());
    return fechaLocal.toISOString().slice(0, 16);
}

async function opcionesEditor(recurso, registro) {
    if (recurso === 'despachos' && registro?.completado) return {};
    if (recurso === 'despachos') {
        const opciones = await api('despachos/opciones/');
        if (registro && !opciones.pedidos.some((item) => item.id === registro.pedido)) {
            opciones.pedidos.unshift({id: registro.pedido, cliente_nombre: registro.cliente_nombre, direccion_entrega: registro.direccion_entrega});
        }
        if (registro?.repartidor && !opciones.repartidores.some((item) => item.id === registro.repartidor)) {
            opciones.repartidores.unshift({id: registro.repartidor, nombre: registro.repartidor_nombre});
        }
        return {...opciones, pedidos: opciones.pedidos.map((item) => ({...item, nombre: pedido(item)}))};
    }
    if (recurso === 'usuarios') {
        const opciones = await api('usuarios/opciones/');
        return {roles: opciones.asignables.map((item) => ({...item, nombre: item.name})), permisos: opciones.permisos};
    }
    if (recurso === 'roles') return {permisos: await api('roles/opciones/')};
    const listas = modulos[recurso].campos.filter((campo) => campo.lista).map((campo) => campo.lista);
    return Object.fromEntries(await Promise.all(listas.map(async (lista) => [lista, await listar(lista)])));
}

async function editar(recurso, registro) {
    if (recurso === 'recetas') return editarReceta(registro?.id);
    if (!perfil[modulos[recurso].permiso] || (recurso === 'usuarios' && registro && !registro.editable)) {
        throw new Error('Tu cuenta no tiene permiso para esta operación.');
    }
    const opciones = await opcionesEditor(recurso, registro);
    let campos = [...modulos[recurso].campos];
    if (recurso === 'despachos' && registro?.completado) campos = campos.filter((campo) => campo.nombre === 'direccion_entrega');
    if (recurso === 'usuarios' && perfil.superusuario) campos.push(dato('permisos', 'Permisos individuales', 'checks'));
    if (recurso === 'roles' && registro?.reservado) campos = campos.filter((campo) => campo.nombre !== 'nombre');
    if (recurso === 'usuarios' && !registro) campos.push(campoClave('password', 'Contraseña inicial'));
    if (recurso === 'pedidos' && registro?.descuento_bom_aplicado) {
        campos = campos.filter((campo) => !['producto', 'cantidad'].includes(campo.nombre));
    }
    const controles = campos.map((campo) => {
        let valor = registro?.[campo.nombre];
        if (valor && campo.tipo === 'datetime-local') valor = localFecha(valor);
        return crearCampo(campo, valor, opciones[campo.lista || campo.nombre]);
    });
    abrirDialogo(`${registro ? 'Editar' : 'Crear'} ${singular[recurso]}`, controles, async (formulario) => {
        const datos = Object.fromEntries(campos.map((campo) => {
            let valor = formulario.get(campo.nombre);
            if (campo.tipo === 'checks') valor = formulario.getAll(campo.nombre).map(Number);
            if (campo.tipo === 'select') valor = valor ? Number(valor) : null;
            if (campo.tipo === 'datetime-local') valor = new Date(valor).toISOString();
            return [campo.nombre, valor];
        }));
        if (recurso === 'despachos' && registro && datos.repartidor === registro.repartidor) delete datos.repartidor;
        await escribir(recurso, registro?.id, datos);
        await realizado('Registro guardado.');
    });
    if (recurso === 'despachos' && !registro?.completado) {
        const {pedido: selector, direccion_entrega: direccion} = $('editor').elements;
        selector.addEventListener('change', () => {
            direccion.value = opciones.pedidos.find((item) => item.id === Number(selector.value))?.direccion_entrega || '';
        });
    }
}

const rutaRecetas = 'recetas/agrupadas';

async function verReceta(id) {
    const receta = await lectura(rutaRecetas, id);
    const contenedor = nodo('div', null, 'tabla');
    const tablaIngredientes = nodo('table');
    tablaIngredientes.append(nodo('caption', 'Cantidades requeridas por unidad de producto'));
    const encabezado = tablaIngredientes.createTHead().insertRow();
    for (const etiqueta of ['Ingrediente', 'Cantidad', 'Unidad']) {
        const celda = nodo('th', etiqueta);
        celda.scope = 'col';
        encabezado.append(celda);
    }
    const cuerpo = tablaIngredientes.createTBody();
    const formatoCantidad = new Intl.NumberFormat('es-CL', {maximumFractionDigits: 2, useGrouping: false});
    for (const item of receta.ingredientes) {
        const fila = cuerpo.insertRow();
        fila.insertCell().textContent = item.insumo_nombre;
        fila.insertCell().textContent = formatoCantidad.format(item.cantidad_requerida);
        fila.insertCell().textContent = item.unidad_medida;
    }
    contenedor.append(tablaIngredientes);
    abrirDialogo(receta.nombre, [contenedor]);
}

async function editarReceta(id) {
    if (!perfil?.cocina) throw new Error('Tu cuenta no tiene permiso para gestionar recetas.');
    const [receta, productos, insumos] = await Promise.all([
        id ? lectura(rutaRecetas, id) : null,
        id ? null : listar('productos', 'receta=false'),
        listar('insumos'),
    ]);
    const titulo = receta ? `Editar receta de ${receta.nombre}` : 'Crear receta';
    if (!insumos.length || (!receta && !productos.length)) {
        const mensaje = !insumos.length ? 'Registra al menos un insumo para continuar.' :
            'Todos los productos registrados ya tienen receta o aún no hay productos.';
        abrirDialogo(titulo, [nodo('p', mensaje)]);
        return;
    }

    const filas = nodo('div', null, 'formulario');
    let numero = 0;
    function agregarFila(item) {
        const sufijo = ++numero;
        const fila = nodo('div', null, 'ingrediente-receta');
        const selector = crearCampo(dato(`insumo-${sufijo}`, 'Ingrediente', 'select'), item?.insumo, insumos);
        const cantidad = crearCampo(dato(`cantidad-${sufijo}`, 'Cantidad por unidad', 'number', {min: .01, step: .01}),
            item?.cantidad_requerida);
        const select = selector.querySelector('select');
        const unidad = nodo('span', '', 'unidad-receta');
        const mostrarUnidad = () => {
            unidad.textContent = insumos.find((insumo) => insumo.id === Number(select.value))?.unidad_medida || '';
        };
        select.addEventListener('change', mostrarUnidad);
        mostrarUnidad();
        const quitar = boton('Quitar', () => {
            fila.remove();
            if (!filas.children.length) agregarFila();
        }, 'peligro');
        quitar.setAttribute('aria-label', `Quitar ingrediente ${sufijo}`);
        fila.append(selector, cantidad, unidad, quitar);
        filas.append(fila);
        return select;
    }

    for (const item of receta?.ingredientes || [null]) agregarFila(item);
    const campos = [
        receta ? nodo('p', receta.nombre) : crearCampo(dato('producto', 'Producto', 'select'), null, productos),
        filas,
        boton('Agregar ingrediente', () => agregarFila().focus()),
    ];
    abrirDialogo(titulo, campos, async (formulario) => {
        const ingredientes = [...filas.children].map((fila) => ({
            insumo: Number(fila.querySelector('select').value),
            cantidad_requerida: fila.querySelector('input').value,
        }));
        if (new Set(ingredientes.map((item) => item.insumo)).size !== ingredientes.length) {
            throw new Error('Cada insumo debe aparecer una sola vez en la receta.');
        }
        const datos = {ingredientes};
        if (!id) datos.producto = Number(formulario.get('producto'));
        await escribir(rutaRecetas, id, datos);
        await realizado(id ? 'Receta actualizada.' : 'Receta creada.');
    });
}

function eliminarReceta(receta) {
    confirmacion('Eliminar receta', `¿Eliminar todos los ingredientes de la receta de ${receta.nombre}?`,
        'Eliminar receta', async () => {
            await api(ruta(rutaRecetas, receta.id), {method: 'DELETE'});
            await realizado('Receta eliminada.');
        });
}

function confirmacion(titulo, mensaje, texto, operacion) {
    abrirDialogo(titulo, [nodo('p', mensaje)], operacion, texto);
}

function eliminar(recurso, registro) {
    const efecto = {
        productos: 'Se eliminarán los ingredientes de su receta y se desvinculará el producto de los pedidos asociados.',
        pedidos: 'Se devolverán al inventario los insumos descontados si el pedido sigue pendiente.',
        despachos: 'Se eliminará el registro de despacho. El pedido conservará su estado actual.',
    }[recurso] || 'Esta acción es definitiva.';
    confirmacion('Confirmar eliminación', `¿Eliminar el registro #${registro.id}? ${efecto}`, 'Eliminar', async () => {
        await api(ruta(recurso, registro.id), {method: 'DELETE'});
        await realizado('Registro eliminado.');
    });
}

function cambiarEstado(registro, estado) {
    confirmacion('Cambiar estado del pedido', `¿Cambiar el pedido #${registro.id} a «${estados[estado]}»?`, 'Confirmar', async () => {
        await escribir('pedidos', registro.id, {estado}, 'estado');
        await realizado('Estado actualizado.');
    });
}

function confirmarEstadoUsuario(registro) {
    const accion = registro.is_active ? 'Desactivar' : 'Activar';
    confirmacion(`${accion} usuario`, `¿${accion} la cuenta de ${usuario(registro)}?`, accion, async () => {
        await escribir('usuarios', registro.id, {is_active: !registro.is_active}, 'estado');
        await realizado('Estado de la cuenta actualizado.');
    });
}

function campoClave(nombre, etiqueta, autocomplete = 'new-password') {
    return dato(nombre, etiqueta, 'password', {maxLength: 128, autocomplete});
}

function restablecerClave(registro) {
    abrirDialogo(`Restablecer contraseña de ${usuario(registro)}`, [
        nodo('p', 'La contraseña nueva reemplazará la anterior y cerrará el acceso con las credenciales vigentes.'),
        crearCampo(campoClave('password', 'Nueva contraseña')),
        crearCampo(campoClave('confirmacion', 'Confirmar contraseña')),
    ], async (formulario) => {
        validarConfirmacion(formulario);
        await escribir('usuarios', registro.id, {password: formulario.get('password')}, 'restablecer-clave');
        await realizado('Contraseña restablecida.');
    }, 'Restablecer');
}

function validarConfirmacion(formulario) {
    if (formulario.get('password') !== formulario.get('confirmacion')) {
        throw new Error('Las contraseñas ingresadas no coinciden.');
    }
}

function cambiarClave() {
    abrirDialogo('Cambiar mi contraseña', [
        crearCampo(campoClave('actual', 'Contraseña actual', 'current-password')),
        crearCampo(campoClave('password', 'Nueva contraseña')),
        crearCampo(campoClave('confirmacion', 'Confirmar contraseña')),
    ], async (formulario) => {
        validarConfirmacion(formulario);
        await api('cuenta/cambiar-clave/', {
            method: 'POST',
            body: {actual: formulario.get('actual'), password: formulario.get('password')},
        });
        mostrarAcceso('Contraseña actualizada. Ingresa con tu nueva contraseña.');
        $('error-login').classList.remove('error');
    });
}

function lienzoFirma() {
    const lienzo = nodo('canvas');
    lienzo.width = 650;
    lienzo.height = 240;
    lienzo.setAttribute('aria-label', 'Área para dibujar la firma del cliente');
    const contexto = lienzo.getContext('2d');
    contexto.lineWidth = 3;
    contexto.lineCap = 'round';
    let puntero;
    let firmado = false;
    const punto = (evento) => {
        const caja = lienzo.getBoundingClientRect();
        return [(evento.clientX - caja.left) * lienzo.width / caja.width,
            (evento.clientY - caja.top) * lienzo.height / caja.height];
    };
    lienzo.addEventListener('pointerdown', (evento) => {
        if (puntero !== undefined) return;
        puntero = evento.pointerId;
        lienzo.setPointerCapture(puntero);
        contexto.beginPath();
        contexto.moveTo(...punto(evento));
    });
    lienzo.addEventListener('pointermove', (evento) => {
        if (puntero !== evento.pointerId) return;
        contexto.lineTo(...punto(evento));
        contexto.stroke();
        firmado = true;
    });
    lienzo.addEventListener('lostpointercapture', () => { puntero = undefined; });
    const limpiar = boton('Limpiar firma', () => {
        contexto.clearRect(0, 0, lienzo.width, lienzo.height);
        firmado = false;
    });
    return {lienzo, limpiar, obtener: () => firmado ? lienzo.toDataURL('image/png') : null};
}

function fotoBase64(foto) {
    if (foto.size > 5_000_000) throw new Error('La foto debe pesar como máximo 5 MB.');
    return new Promise((resolve, reject) => {
        const lector = new FileReader();
        lector.onload = () => resolve(lector.result);
        lector.onerror = () => reject(new Error('No se pudo leer la foto.'));
        lector.readAsDataURL(foto);
    });
}

function subirComprobante(registro) {
    abrirDialogo(`Comprobante del pedido #${registro.pedido}`, [
        crearCampo(dato('comprobante_foto', 'Foto del comprobante', 'file', {accept: 'image/jpeg,image/png'})),
    ], async (formulario) => {
        const comprobante_foto = await fotoBase64(formulario.get('comprobante_foto'));
        await escribir('despachos', registro.id, {comprobante_foto}, 'subir-comprobante');
        await realizado('Comprobante guardado.');
    });
}

function confirmarEntrega(registro) {
    const firma = lienzoFirma();
    abrirDialogo(`Confirmar entrega del pedido #${registro.pedido}`, [
        nodo('p', 'Solicita al cliente que dibuje su firma en el recuadro.'),
        firma.lienzo, firma.limpiar,
        crearCampo(dato('comprobante_foto', 'Foto del comprobante (opcional)', 'file', {opcional: true, accept: 'image/jpeg,image/png'})),
    ], async (formulario) => {
        const firmaDigital = firma.obtener();
        if (!firmaDigital) throw new Error('Dibuja la firma antes de confirmar.');
        const foto = formulario.get('comprobante_foto');
        const datos = {firma_digital: firmaDigital};
        if (foto?.size) datos.comprobante_foto = await fotoBase64(foto);
        await escribir('despachos', registro.id, datos, 'confirmar');
        await realizado('Entrega confirmada.');
    }, 'Confirmar entrega');
}

$('login').addEventListener('submit', async (evento) => {
    evento.preventDefault();
    const formulario = evento.currentTarget;
    const enviar = formulario.querySelector('button');
    if (enviar.disabled) return;
    enviar.disabled = true;
    aviso('error-login', '');
    await atender(async () => {
        const sesion = await api('auth/token/', {method: 'POST', body: Object.fromEntries(new FormData(formulario))});
        token = sesion.access;
        sessionStorage.setItem('dulce-token', token);
        formulario.reset();
        await iniciarPanel();
    });
    enviar.disabled = false;
});
$('salir').addEventListener('click', () => mostrarAcceso());
$('nuevo').addEventListener('click', () => atender(() => editar(recursoActual())));
$('filtros').addEventListener('submit', (evento) => {
    evento.preventDefault();
    atender(cargar);
});
$('filtros').addEventListener('reset', () => setTimeout(() => atender(cargar), 0));
for (const id of ['cancelar-dialogo', 'cerrar-dialogo']) {
    $(id).addEventListener('click', () => {
        if (!$('guardar').disabled) $('dialogo').close();
    });
}
$('dialogo').addEventListener('cancel', (evento) => {
    if ($('guardar').disabled) evento.preventDefault();
});
if (token) {
    iniciarPanel().catch((error) => {
        if (!perfil) mostrarAcceso(error.message);
        else aviso('aviso', error.message, true);
    });
} else {
    mostrarAcceso();
}
