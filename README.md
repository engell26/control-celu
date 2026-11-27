# Control de Xbox para el PC usando tu celu

Con esto tu celular Android se convierte en un control de Xbox 360 para un PC con Windows.
El celu se conecta con un cable USB y no necesita internet.

![Así se ve el control en el celu](docs/captura.png)

**Cómo funciona:** en el PC corre un programa en Python (`servidor.py`) que crea un control de Xbox 360 virtual con [vgamepad](https://github.com/yannbouteiller/vgamepad) y el driver ViGEmBus. El celu abre una página web con el control táctil y le manda los botones al PC por el cable (depuración USB o Anclaje USB). Los juegos lo ven como un control de Xbox normal.

**Controles especiales:**
- Toca **dos veces** un joystick y mantenlo para apretarlo (L3 / R3). Sirve, por ejemplo, para correr en God of War.
- También están los botones pequeños **LS** y **RS**.

## Descargar

Botón verde **Code → Download ZIP** arriba en esta página, y descomprímelo en el PC.

## Lo que necesitas

- Un PC con Windows.
- Un celular Android con Chrome.
- Un cable USB (que pase datos, no uno solo de carga).

## Preparar el PC (solo la primera vez)

1. **Instala Python** desde https://www.python.org/downloads/
   Al instalar, marca la casilla **"Add Python to PATH"** (agregar a PATH). Es importante.
2. **Instala ViGEmBus** (el driver que crea el control falso) desde:
   https://github.com/nefarius/ViGEmBus/releases
   Descarga el instalador `.exe` y ábrelo. Nota: a veces se instala solo, pero si el juego no ve el control, instálalo tú.

## Modo recomendado: cable con depuración USB (giroscopio + app)

Este modo permite usar el **giroscopio** para apuntar e **instalar el control como app**.

**Activar la depuración USB en el celu (solo la primera vez):**
1. Ajustes → Mi teléfono (o "Acerca del teléfono") → toca **7 veces** "Número de compilación". En Infinix suele estar ahí.
2. Ajustes → Sistema → **Opciones de desarrollador** → activa **Depuración USB**.

**Cada vez que juegues:**
1. Haz doble clic en `INICIAR.bat`. La primera vez descarga cosas (incluido adb, una herramienta de Google); tarda un poco. Déjalo abierto mientras juegas. **Abre `INICIAR.bat` ANTES de abrir el juego**: así el control ya existe cuando el juego busca controles.
2. Conecta el celu al PC con el cable. En el celu aparece **"Permitir depuración USB"**: acepta y marca **"Permitir siempre desde esta computadora"**.
3. En la ventana negra aparece una línea como:
   `Celu conectado por USB (adb). Abre en Chrome del celu: http://localhost:8765/?t=abc123`
4. Abre ese enlace en Chrome del celu, con el celu en **horizontal**. Ya puedes jugar.

Solo funciona si entras por **localhost**; no uses los enlaces 192.168 para esto.

### Instalar como app

En Chrome del celu (entrando por localhost): ⋮ → **Instalar app** (o **Agregar a pantalla principal**). Se crea un ícono "Control Celu" que abre el control a pantalla completa. Si el celu no está conectado por cable, la app muestra "El PC no responde".

### Gatillos físicos del Infinix (XArena)

1. Abre **XArena / Modo juego** y agrega la app **Control Celu**. Si no aparece, agrega **Chrome**.
2. Dentro, abre el panel lateral del modo juego → **gatillos de hombro** (puede llamarse "Shoulder Triggers" o "Gatillos").
3. Arrastra el punto del gatillo izquierdo sobre **LT** y el del derecho sobre **RT** (o sobre los botones que prefieras).

### Giroscopio

El botón **GIRO** de la pantalla cambia entre tres modos:
- **APAGADO**: no se usa el giroscopio.
- **SOLO CON LT**: el giro mueve el stick derecho solo mientras mantienes LT apretado. Es lo recomendado para **TLOU**: apuntas con LT y afinas moviendo el celu.
- **SIEMPRE**: el giro mueve la cámara en todo momento.

El botón **⚙** abre los ajustes: **sensibilidad**, **antizona muerta** (para juegos que ignoran los movimientos pequeños del stick) e invertir horizontal o vertical. Si el apuntado se mueve al revés, activa la inversión correspondiente. Los ajustes quedan guardados.

### Acomodar los botones

En ⚙ toca **Acomodar botones**. Cada botón, joystick y la cruceta tienen borde punteado:
- **Arrastra** un elemento con un dedo para moverlo.
- Tócalo para seleccionarlo y usa la barra de arriba para cambiar su **tamaño** (o pellizca con dos dedos), **ocultarlo** o **restablecer todo**. La barra también se puede arrastrar si tapa algo.
- Toca **Listo** para guardar. La distribución queda guardada en el celu.

Tip para el Infinix: pon **LT** y **RT** justo donde caen los puntos de tus gatillos en XArena (o al revés, mueve los puntos de XArena encima de LT y RT).

![Modo para acomodar botones](docs/captura-editar.png)

Mientras el giro está activo, arriba aparece "Conectado – Jugador 1 · giro".

## Modo alternativo: Anclaje USB (sin giroscopio ni instalar app)

Funciona sin depuración USB, pero Chrome no deja usar el giroscopio ni instalar la app por esta vía.

1. Haz doble clic en `INICIAR.bat`. Mostrará enlaces como `http://192.168.42.100:8765/?t=abc123`.
2. Conecta el celu con el cable y activa el **Anclaje USB**: Ajustes → Conexiones → Zona Wi-Fi y anclaje → Anclaje USB.
3. Si Windows pregunta por el **Firewall**, pulsa **Permitir** y marca **redes privadas Y públicas** (la red del anclaje suele quedar como pública).
4. Abre en Chrome del celu el enlace que empieza con **192.168...** (completo, con la parte `?t=...`).
5. Pon el celu en **horizontal** y toca **"Pantalla completa"**.

## Cómo probar que funciona

- En Windows, abre `joy.cpl` (tecla Windows + R, escribe `joy.cpl`, Enter) y entra a las propiedades del control.
- O abre en el PC: https://hardwaretester.com/gamepad

Si al tocar los botones del celu se mueven en pantalla, todo está bien.

## Varios celus

Puedes conectar hasta **4 celus** a la vez. Cada uno será un jugador distinto (Jugador 1, 2, 3 y 4).

## Problemas comunes

**No aparece el link de localhost en la ventana negra**
- Puede ser un cable de solo carga: prueba con otro que pase datos.
- Falta aceptar "Permitir depuración USB" en el celu (revisa la pantalla del celu).
- No se descargó adb (sin internet la primera vez): vuelve a abrir `INICIAR.bat` con internet.
- Revisa que la Depuración USB esté activada en Opciones de desarrollador.

**La página no carga en el celu (modo anclaje)**
- Revisa que el Anclaje USB esté encendido.
- Puede que hayas usado otra IP: prueba con los otros enlaces que muestra la ventana negra. Con anclaje USB normalmente es el que empieza con 192.168.
- Puede ser el Firewall de Windows: permite Python en redes privadas y públicas.
- Revisa que copiaste el enlace completo, con el `?t=...` del final.

**El juego no detecta el control**
- Instala ViGEmBus (ver "Preparar el PC") y reinicia el PC.
- Revisa en `joy.cpl` si aparece el control. Si aparece ahí, abre el juego después de conectar el celu.

**Se desconecta solo**
- Lo más común es que la pantalla del celu se apagó. Ve a Ajustes y sube el tiempo de pantalla encendida, o no dejes de tocar la pantalla.
- Revisa que el cable esté bien conectado.
- Si se desconecta, el celu intenta reconectarse solo cada segundo. Los botones se sueltan solos para que no se quede nada "pegado".

**Dice "Ya hay demasiados controles conectados"**
- Ya hay 4 celus conectados. Desconecta uno.

Para cerrar el programa, cierra la ventana negra.

## Para desarrolladores

- Probar sin Windows (control falso que imprime el estado): `python servidor.py --prueba`
- Pruebas del servidor: `pip install aiohttp && python prueba_cliente.py` (arranca el servidor con `--prueba --sin-adb`)
- Pruebas del giroscopio (función `giroAStick`): `node prueba_giro.js`
- Pruebas de la distribución y la duración mínima de pulsación: `node prueba_logica.js`
- Para probar el editor: abre `/?t=CLAVE#editar`; `#layout=<json codificado>` aplica una distribución de ejemplo (no se guarda).
- Cada jugador tiene un control virtual que se crea una vez y sigue conectado hasta cerrar el servidor (así el juego no ve "control desconectado" al reconectar).
- Los íconos de la app se regeneran con `python herramientas/crear_iconos.py`
- La clave se guarda en `clave.txt` para que la app instalada siga funcionando; `--nueva-clave` la cambia.
