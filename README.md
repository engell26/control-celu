# Control de Xbox para el PC usando tu celu

Con esto tu celular Android se convierte en un control de Xbox 360 para un PC con Windows.
El celu se conecta con un cable USB y no necesita internet.

![Así se ve el control en el celu](docs/captura.png)

**Cómo funciona:** en el PC corre un programa en Python (`servidor.py`) que crea un control de Xbox 360 virtual con [vgamepad](https://github.com/yannbouteiller/vgamepad) y el driver ViGEmBus. El celu abre una página web con el control táctil y le manda los botones al PC por el cable (Anclaje USB). Los juegos lo ven como un control de Xbox normal.

**Controles especiales:**
- Toca **dos veces** un joystick y mantenlo para apretarlo (L3 / R3). Sirve, por ejemplo, para correr en God of War.
- También están los botones pequeños **LS** y **RS**.

## Descargar

Botón verde **Code → Download ZIP** arriba en esta página, y descomprímelo en el PC.

## Lo que necesitas

- Un PC con Windows.
- Un celular Android con Chrome.
- Un cable USB.

## Pasos (solo la primera vez, los puntos 1 y 2)

1. **Instala Python** desde https://www.python.org/downloads/
   Al instalar, marca la casilla **"Add Python to PATH"** (agregar a PATH). Es importante.
2. **Instala ViGEmBus** (el driver que crea el control falso) desde:
   https://github.com/nefarius/ViGEmBus/releases
   Descarga el instalador `.exe` y ábrelo. Nota: a veces se instala solo al hacer el paso 3, pero si el juego no ve el control, instálalo tú.
3. **Haz doble clic en `INICIAR.bat`.** La primera vez tarda un poco porque descarga cosas. Se abrirá una ventana negra que muestra unos enlaces como este:
   `http://192.168.42.100:8765/?t=abc123`
   Déjala abierta mientras juegas.
4. **Conecta el celu al PC con el cable USB** y activa el **Anclaje USB**:
   Ajustes → Conexiones → Zona Wi-Fi y anclaje → Anclaje USB.
5. Si Windows pregunta por el **Firewall**, pulsa **Permitir** y marca **redes privadas Y públicas** (la red del anclaje suele quedar como pública).
6. **Abre Chrome en el celu** y escribe el enlace que empieza con **192.168...** que muestra la ventana negra (escríbelo completo, con la parte `?t=...`).
7. Pon el celu en **horizontal** y toca **"Pantalla completa"**. Ya puedes jugar.

La próxima vez solo haz los pasos 3 al 7.

## Cómo probar que funciona

- En Windows, abre `joy.cpl` (tecla Windows + R, escribe `joy.cpl`, Enter) y entra a las propiedades del control.
- O abre en el PC: https://hardwaretester.com/gamepad

Si al tocar los botones del celu se mueven en pantalla, todo está bien.

## Varios celus

Puedes conectar hasta **4 celus** a la vez. Cada uno será un jugador distinto (Jugador 1, 2, 3 y 4).

## Problemas comunes

**La página no carga en el celu**
- Revisa que el Anclaje USB esté encendido.
- Puede que hayas usado otra IP: prueba con los otros enlaces que muestra la ventana negra. Con anclaje USB normalmente es el que empieza con 192.168.
- Puede ser el Firewall de Windows: permite Python en redes privadas y públicas.
- Revisa que copiaste el enlace completo, con el `?t=...` del final.

**El juego no detecta el control**
- Instala ViGEmBus (paso 2) y reinicia el PC.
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
- Pruebas automáticas: `pip install aiohttp && python prueba_cliente.py`
