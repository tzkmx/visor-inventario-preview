# Visor de inventario por ubicación

Página estática (HTML + JavaScript, sin servidor ni compilación) para consultar el inventario por ubicación antes de hacer cambios en el almacén.

- Filtra por ubicación y SKU con búsqueda parcial, por cuenta, almacén y tipo de ubicación.
- Marca las ubicaciones con mezcla de almacenes o de cuentas.
- Vista por ubicación, por SKU y tabla plana.
- Reportes por cuenta (copiables a Excel) y observaciones ligadas a una ubicación o a una búsqueda.
- Los datos y las observaciones se guardan solo en el navegador del dispositivo.
- La importación muestra una vista previa, rechazos con causa y conserva el respaldo anterior hasta aceptar o deshacer el reemplazo.
- Se puede registrar la fecha de corte del reporte, separada de la fecha de carga.
- Perfiles opcionales por URL, con datos y almacenamiento local separados por perfil; plugins JS cargados solo cuando se pide un perfil.

## Contenido

| Archivo | Para qué sirve |
|---|---|
| `index.html` | Toda la aplicación. |
| `datos-ejemplo.csv` | Extracto de ejemplo: 1 de cada 10 filas del reporte de existencias, con SKU cifrados y cuentas renombradas. |
| `xlsx.full.min.js` | Lector de `.xlsx` (SheetJS 0.18.5, licencia Apache 2.0 en `LICENSE-xlsx.txt`). |
| `sw.js`, `manifest.webmanifest`, `*.png` | Modo sin internet e instalación en la pantalla de inicio. |

## Tutorial interactivo

En el botón «Tutorial» se abre un recorrido de 10 pasos. Resalta cada zona de la pantalla, puede saltar temporalmente a reportes/observaciones y vuelve a la pestaña previa al cerrarse. No carga ni modifica inventario por sí solo. Se puede avanzar con el botón o las flechas del teclado y salir con Escape.

## Uso seguro y privacidad

El inventario y las observaciones se guardan localmente en el navegador; no se sincronizan con el servidor. Aun así, cualquier persona que use el mismo perfil del navegador puede verlos. **No cargues inventario real en equipos o perfiles compartidos; cierra el visor y borra sus datos locales al terminar si el dispositivo no es tuyo.** La página ofrece «Borrar datos locales del app». La política CSP del HTML restringe recursos y conexiones a este mismo sitio; no convierte un dispositivo compartido en seguro.

## Antes de publicar: privacidad

`datos-ejemplo.csv` sale de un reporte real, pero se modificó antes de incluirlo:

- Las cuentas se renombraron `cuenta1` y `cuenta2`.
- Los SKU conservan su familia (lo que va antes del guión) y el resto se cifró con una clave privada. El cifrado es consistente: un mismo color o característica se ve igual en todos los SKU, sin revelar cuál es.
- Las ubicaciones, los almacenes y las cantidades son reales.

Esto reduce la exposición casual, pero no es anonimato: quien conozca el inventario podría reconocer artículos por sus cantidades y ubicaciones. GitHub Pages es público; con un repositorio público cualquiera puede descargar el CSV. El responsable del proyecto confirma que el archivo fue alterado deliberadamente para reducir la información real y decide conservarlo como ejemplo.

La clave, el script de cifrado y la tabla de equivalencias no van en este paquete y no deben subirse al repositorio.

El reporte que cargues en la página no se sube a ningún lado: se queda en tu navegador.

## Publicar en GitHub Pages

1. Crea un repositorio y sube todos estos archivos a la raíz.
2. En el repositorio: Settings → Pages → Source: «Deploy from a branch», rama `main`, carpeta `/ (root)`.
3. Espera uno o dos minutos y abre la URL que aparece (`https://usuario.github.io/repositorio/`).


## Perfiles y plugins

La URL `?perfil=alpha` activa el perfil `alpha` (nombres admitidos: letras, números, guion y guion bajo, hasta 40 caracteres). Al pulsar «Cargar datos de ejemplo», el visor intenta primero `datos-ejemplo-alpha.csv` junto a la aplicación. **Solo si el servidor responde 404** usa `datos-ejemplo.csv`; los errores de red u otros códigos HTTP se muestran como error. El nombre del archivo de origen aparece en la vista previa. Pegar o subir un reporte sigue funcionando normalmente.

Cada perfil conserva inventario, respaldo de carga, observaciones y filtros en claves locales separadas. El perfil base sin parámetro sigue usando las claves actuales. «Borrar datos locales del app» borra únicamente las claves del perfil activo; borrar el perfil base no borra perfiles con nombre y viceversa.

Si existe el archivo del plugin, el visor intenta cargar `https://apantle.github.io/inventario-plugins/js/alpha.js`. Se omite esa petición cuando no se especifica `perfil`. El plugin se carga antes de inicializar el visor y de procesar vistas previas para ese perfil. El repositorio del plugin y el despliegue deben estar controlados por el responsable del proyecto: JavaScript cargado por la página tiene permisos de la página y puede acceder a su almacenamiento local. Si el plugin no se encuentra o no carga, la página ignora silenciosamente esa ausencia: los hooks quedan inactivos y el visor continúa sin aplicar reglas del plugin. Las reglas de visibilidad no son un mecanismo de seguridad ni de control de acceso: si deben ser obligatorias, no se debe distribuir el inventario completo a ese navegador.

### API y contrato de hooks

El plugin accede a `window.VisorHooks.addFilter(nombre, fn)` y `addAction(nombre, fn)`. `window.VisorHooks.applyFilter(nombre, valor, contexto)` y el alias global `window.applyFilter(...)` ejecutan filtros registrados; `window.VisorHooks.doAction(nombre, contexto)` y `window.doAction(...)` ejecutan acciones.

Reglas comunes: los objetos y arreglos de entrada se entregan congelados como solo lectura; las filas son copias, no las filas internas del visor. Un filtro que devuelve `undefined` conserva el valor que recibió; una excepción queda aislada y no detiene la aplicación. Un filtro debe devolver el tipo esperado. En particular, resultados de `filterInventoryRows` solo pueden ser un subconjunto de los mismos objetos recibidos: no se aceptan filas nuevas. Si el resultado no es válido se conserva el valor anterior. En `ignoreMixAlert` solo se aceptan valores booleanos. Si un modo guardado ya no está disponible, se usa «Contiene». Si `match` falla, esa fila no coincide y el visor continúa. Las acciones son notificaciones: sus errores tampoco bloquean el visor. Ningún hook añade diagnósticos a la interfaz.

| Hook | Tipo y momento | Entrada | Salida/efecto |
|---|---|---|---|
| `filterInventoryRows` | Filtro; al construir las filas visibles al cargar o previsualizar | `(rows, { profile })`; filas clonadas/congeladas y arreglo congelado | Subconjunto de esas mismas filas; no altera ni elimina el inventario original |
| `locationMatchModes` | Filtro; una vez, al inicializar el perfil, antes de restaurar filtros | `(modes, { profile })`; arreglo congelado de modos nativos | Arreglo con los modos adicionales `{ value, label, description, match(location, term) }`; cadenas de ubicación y término ya normalizadas. El valor debe ser único, minúsculo y usar letras, números, guiones o guion bajo. `match` devuelve booleano. No se pueden modificar ni sustituir los modos nativos |
| `ignoreMixAlert` | Filtro; al evaluar una mezcla de una ubicación | `(false, { profile, location, kind, values, rows })`; arreglos y filas congelados | `true` solo suprime alerta/filtro de mezcla; `false` o `undefined` la conserva. `kind`: `almacen` o `cuenta` |
| `afterLoad` | Acción; al inicializar el perfil | `{ profile, rows, locations }` | Notificación; `rows` y `locations` cuentan filas/ubicaciones visibles |
| `afterPreview` | Acción; después de construir la vista previa | `{ profile, label, summary, rejected }` | Notificación; `summary` incluye `rows`, `pieces`, `locations`, `accounts`, sobre filas visibles |
| `afterImport` | Acción; tras confirmar la importación | `{ profile, label, summary, visible, rejected }` | Notificación; `summary` describe todas las filas originales aceptadas y `visible` el resultado después de filtros |
| `afterFilter` | Acción; al terminar de redibujar el filtro | `{ profile, filters, rows, locations, pieces }` | Notificación de cantidades resultantes; `filters` es una copia congelada |

Ejemplo mínimo para el repositorio del plugin:

```js
// js/alpha.js — reglas del perfil alpha; sin panel de diagnóstico en la interfaz.
window.VisorHooks.addFilter('filterInventoryRows', (rows, { profile }) => {
  if (profile !== 'alpha') return rows;
  return rows.filter(row => !row.u.startsWith('ZZ'));
});

window.VisorHooks.addFilter('ignoreMixAlert', (ignore, { location, kind }) =>
  ignore || (kind === 'almacen' && location === 'MA01A1')
);

window.VisorHooks.addAction('afterImport', ({ profile, summary }) => {
  console.log('Carga procesada', profile, summary.rows);
});

// Ejemplo de hooks propios que el plugin puede ejecutar explícitamente:
window.VisorHooks.addFilter('plugin:etiqueta', value => value.toUpperCase());
window.VisorHooks.addAction('plugin:listo', ({ label }) => console.log(label));
const label = window.applyFilter('plugin:etiqueta', 'listo', {});
window.doAction('plugin:listo', { label });
```

La prueba de integración (`tests-integration-no-plugin.py`) cubre el visor sin cargar plugins específicos. Instala la dependencia y ejecútala así:

```sh
python -m pip install -r requirements-test.txt
python tests-integration-no-plugin.py
```

El arnés usa QuickJS y un DOM simulado; no sustituye una prueba end-to-end en navegador. Pruebas propias de cada plugin, incluyendo sus reglas concretas, pertenecen a su repositorio.


## Uso en el iPad, también sin internet

1. Abre la URL una vez con internet. La página guarda una copia local.
2. En Safari: Compartir → «Agregar a pantalla de inicio». Abierta así funciona sin conexión y Safari no borra sus datos por inactividad.
3. Las actualizaciones llegan solas cuando hay internet. Si cambias archivos y quieres forzar la renovación de la copia local, cambia `VERSION` en `sw.js`.

Si solo la usas desde una pestaña de Safari, el navegador puede borrar los datos guardados tras unos 7 días sin abrir el sitio. Para no perder observaciones, cópialas antes con «Copiar todas» en la pestaña Observaciones.

## Formato del reporte

Una fila por combinación de cuenta, ubicación, SKU y almacén, con estas columnas:

```
Cuenta  Ubicación  SKU  Almacén  Cantidad
```

La página muestra un ejemplo con filas del extracto en «Cargar reporte de existencias» → «Formato esperado del reporte». Se puede pegar desde Excel o subir un `.xlsx` o un `.csv`/`.tsv` UTF-8. El CSV admite campos entrecomillados, comillas escapadas y saltos de línea en campos; se detectan coma, punto y coma o tabulador. Sin encabezados se asume ese orden de columnas. La vista previa compara filas, piezas, ubicaciones y cuentas contra lo que ya está cargado, lista las filas rechazadas con su causa y no reemplaza el inventario hasta confirmar. Después de reemplazar, el respaldo anterior permanece en el almacenamiento local incluso al recargar, hasta pulsar «Aceptar carga y liberar respaldo» o «Deshacer carga». Guardar ambos conjuntos requiere espacio adicional; si falla, no se reemplazan los datos. La fecha de corte es independiente de la fecha y hora de carga.

## Casos de regresión de importación

Las muestras ficticias `tests-import-quoted.csv` y `tests-import-quantities.csv` en la raíz comprueban comas entrecomilladas, BOM/CRLF, comillas dobles escapadas, un salto de línea en un campo, separadores de coma y punto y coma, filas inválidas, cantidades agrupadas (`1,200`) y cantidades ambiguas (`1,5`). También se debe comprobar por separado el separador de tabulador. También comprobar: cancelar vista previa no cambia el inventario; confirmar lo reemplaza; Deshacer restaura el inventario anterior y su fecha de corte; importar no elimina observaciones.

## Reglas de ubicaciones

Salen de las notas del proyecto de consolidación y pueden cambiar. Están juntas en la función `classify` dentro de `index.html`; ahí se editan los pasillos y rangos.

- Racks válidos: MA y MB (posiciones 01 a 31), MC1 y MC2 (01 a 31), MD a MP (01 a 33), MRS (01 a 19), CL (01 a 14) y MQS (secciones 01 a 33, con esquema A/B o numerado); lado A o B; niveles 1 a 7.
- Especiales: nombres sin números (ACLARACIONES, PATIO…).
- Pasillo no documentado: pasillo fuera de esas reglas.
- Dudosas: pasillo documentado con formato o rango que no cumple.

## Almacenamiento local

Cierra otras pestañas del visor antes de importar o borrar para evitar que sobrescriban datos. Las claves usan el prefijo `visorinv.` para no chocar con otras páginas del mismo `usuario.github.io`. Los datos son por navegador y por dispositivo: no se comparten entre equipos.
