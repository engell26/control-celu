"""Servidor del control virtual de Xbox 360 (celu -> PC con Windows).

Rutas:
  GET /                      pagina del control (static/index.html)
  GET /ws?t=CLAVE            WebSocket del control (403 si la clave es mala)
  GET /manifest.webmanifest  manifiesto de la PWA
  GET /sw.js                 service worker (sin cache)
  GET /icono-192.png, /icono-512.png

Opciones:
  --puerto N          puerto (8765)
  --prueba            control falso que imprime el estado
  --max-controles N   maximo de celus (4)
  --adb RUTA          ruta de adb (si no, herramientas/platform-tools o PATH)
  --sin-adb           no usar adb
  --nueva-clave       regenera la clave guardada
  --archivo-clave R   (oculta) archivo donde se guarda la clave (clave.txt)
  --token T           (oculta) clave fija, no se guarda
"""
import argparse
import asyncio
import json
import math
import re
import secrets
import shutil
import socket
import sys
import time
from pathlib import Path

from aiohttp import web, WSMsgType

AQUI = Path(__file__).resolve().parent
MAX_BOTONES_MSG = 20
TIEMPO_WATCHDOG = 1.5
UMBRAL_PAUSA = 0.3  # si entre dos mensajes pasa mas, se registra

# Nombre del boton en el protocolo -> nombre en vgamepad.XUSB_BUTTON
BOTONES = {
    "A": "A", "B": "B", "X": "X", "Y": "Y",
    "LB": "LEFT_SHOULDER", "RB": "RIGHT_SHOULDER",
    "BACK": "BACK", "START": "START", "GUIDE": "GUIDE",
    "LS": "LEFT_THUMB", "RS": "RIGHT_THUMB",
    "UP": "DPAD_UP", "DOWN": "DPAD_DOWN",
    "LEFT": "DPAD_LEFT", "RIGHT": "DPAD_RIGHT",
}

RUTAS_ESTATICAS = {
    "/manifest.webmanifest": ("manifest.webmanifest", "application/manifest+json"),
    "/sw.js": ("sw.js", "application/javascript"),
    "/icono-192.png": ("icono-192.png", "image/png"),
    "/icono-512.png": ("icono-512.png", "image/png"),
}
RE_CLAVE = re.compile(r"[A-Za-z0-9_-]{8,64}")

vg = None  # se importa solo si no es modo prueba


class ControlFalso:
    """Imita la interfaz de VX360Gamepad e imprime el estado."""

    def __init__(self, nombre="?"):
        self.nombre = nombre
        print(f"Control virtual de {nombre} creado", flush=True)
        self.botones = set()
        self.lj = (0.0, 0.0)
        self.rj = (0.0, 0.0)
        self.lt = 0.0
        self.rt = 0.0

    def press_button(self, boton):
        self.botones.add(boton)

    def release_button(self, boton):
        self.botones.discard(boton)

    def left_joystick_float(self, x_value_float, y_value_float):
        self.lj = (x_value_float, y_value_float)

    def right_joystick_float(self, x_value_float, y_value_float):
        self.rj = (x_value_float, y_value_float)

    def left_trigger_float(self, value_float):
        self.lt = value_float

    def right_trigger_float(self, value_float):
        self.rt = value_float

    def update(self):
        print(
            f"[{self.nombre}] botones={','.join(sorted(self.botones)) or '-'} "
            f"lx={self.lj[0]:.2f} ly={self.lj[1]:.2f} "
            f"rx={self.rj[0]:.2f} ry={self.rj[1]:.2f} "
            f"lt={self.lt:.2f} rt={self.rt:.2f}",
            flush=True,
        )

    def reset(self):
        self.botones.clear()
        self.lj = (0.0, 0.0)
        self.rj = (0.0, 0.0)
        self.lt = 0.0
        self.rt = 0.0


def crear_control(prueba: bool, nombre="?"):
    """Devuelve un control falso (prueba) o un VX360Gamepad real."""
    global vg
    if prueba:
        return ControlFalso(nombre)
    if vg is None:
        import vgamepad as _vg
        vg = _vg
    return vg.VX360Gamepad()


def boton_real(nombre, prueba):
    """Convierte el nombre del protocolo al valor que espera el control."""
    if prueba:
        return nombre
    return getattr(vg.XUSB_BUTTON, "XUSB_GAMEPAD_" + BOTONES[nombre])


def numero(valor, minimo, maximo):
    if isinstance(valor, bool) or not isinstance(valor, (int, float)):
        return 0.0
    valor = float(valor)
    if math.isnan(valor) or math.isinf(valor):
        return 0.0
    return max(minimo, min(maximo, valor))


def limpiar_estado(datos):
    """Valida un mensaje. Devuelve dict limpio o None si no sirve."""
    if not isinstance(datos, dict):
        return None
    b = datos.get("b", [])
    botones = set()
    if isinstance(b, list):
        for nombre in b[:MAX_BOTONES_MSG]:
            if isinstance(nombre, str) and nombre in BOTONES:
                botones.add(nombre)
    return {
        "b": botones,
        "lx": numero(datos.get("lx"), -1, 1),
        "ly": numero(datos.get("ly"), -1, 1),
        "rx": numero(datos.get("rx"), -1, 1),
        "ry": numero(datos.get("ry"), -1, 1),
        "lt": numero(datos.get("lt"), 0, 1),
        "rt": numero(datos.get("rt"), 0, 1),
    }


def aplicar_estado(control, estado, anteriores, prueba):
    """Aplica el estado al control. Devuelve el nuevo set de botones."""
    nuevos = estado["b"]
    for n in nuevos - anteriores:
        control.press_button(boton_real(n, prueba))
    for n in anteriores - nuevos:
        control.release_button(boton_real(n, prueba))
    # En pantalla y positivo es abajo; en vgamepad positivo es arriba.
    control.left_joystick_float(estado["lx"], 0.0 - estado["ly"])
    control.right_joystick_float(estado["rx"], 0.0 - estado["ry"])
    control.left_trigger_float(estado["lt"])
    control.right_trigger_float(estado["rt"])
    control.update()
    return set(nuevos)


def estado_sucio(estado):
    return bool(
        estado["b"] or estado["lx"] or estado["ly"] or estado["rx"]
        or estado["ry"] or estado["lt"] or estado["rt"]
    )


def ips_locales():
    ips = []
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ips.append(info[4][0])
    except OSError:
        pass
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))  # no envia nada
        ips.append(s.getsockname()[0])
        s.close()
    except OSError:
        pass
    vistas = []
    for ip in ips:
        if not ip.startswith("127.") and ip not in vistas:
            vistas.append(ip)
    return vistas


async def pagina(request):
    return web.FileResponse(AQUI / "static" / "index.html")


def hacer_ruta_estatica(archivo, tipo):
    async def manejador(request):
        cabeceras = {"Cache-Control": "no-cache"} if archivo == "sw.js" else {}
        return web.FileResponse(AQUI / "static" / archivo, headers={"Content-Type": tipo, **cabeceras})
    return manejador


def cargar_clave(ruta, nueva=False):
    """Lee la clave guardada (si es valida) o genera y guarda una nueva."""
    ruta = Path(ruta)
    if not nueva:
        try:
            texto = ruta.read_text(encoding="utf-8").strip()
            if RE_CLAVE.fullmatch(texto):
                return texto
        except OSError:
            pass
    clave = secrets.token_urlsafe(8)
    try:
        ruta.write_text(clave + "\n", encoding="utf-8")
    except OSError as e:
        print(f"No se pudo guardar la clave: {e}", flush=True)
    return clave


def parsear_dispositivos(texto):
    """Parsea la salida de `adb devices` -> {serial: estado}."""
    res = {}
    for linea in texto.splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("List of devices") or linea.startswith("*"):
            continue
        partes = linea.split()
        if len(partes) >= 2:
            res[partes[0]] = partes[1]
    return res


def buscar_adb(ruta_opcion):
    if ruta_opcion:
        return ruta_opcion
    base = AQUI / "herramientas" / "platform-tools"
    for nombre in ("adb.exe", "adb"):
        if (base / nombre).is_file():
            return str(base / nombre)
    return shutil.which("adb")


async def ejecutar_adb(adb, *args, tiempo=5):
    """Corre adb sin shell. Devuelve (codigo, salida)."""
    proc = await asyncio.create_subprocess_exec(
        adb, *args, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
    try:
        salida, _ = await asyncio.wait_for(proc.communicate(), tiempo)
    except asyncio.TimeoutError:
        proc.kill()
        await proc.wait()
        raise
    return proc.returncode, salida.decode("utf-8", "replace")


async def vigilar_adb(app):
    adb, puerto, token = app["adb"], app["puerto"], app["token"]
    configurados = set()
    activos = set()  # configurados con exito
    avisados = set()
    regla = [f"tcp:{puerto}", f"tcp:{puerto}"]
    while True:
        try:
            _, texto = await ejecutar_adb(adb, "devices")
            disp = parsear_dispositivos(texto)
            for serial in list(configurados | avisados):
                if disp.get(serial) not in ("device", "unauthorized"):
                    configurados.discard(serial)
                    activos.discard(serial)
                    avisados.discard(serial)
            # Si el servidor de adb se reinicio, la redireccion se pierde aunque
            # el celu siga conectado: se comprueba y se rehace.
            for serial in list(activos):
                _, lista = await ejecutar_adb(adb, "-s", serial, "reverse", "--list")
                if not any(l.split()[-2:] == regla for l in lista.splitlines()):
                    activos.discard(serial)
                    configurados.discard(serial)
            for serial, estado in disp.items():
                if estado == "unauthorized" and serial not in avisados:
                    avisados.add(serial)
                    print("Acepta 'Permitir depuracion USB' en el celu.", flush=True)
                elif estado == "device" and serial not in configurados:
                    codigo, salida = await ejecutar_adb(
                        adb, "-s", serial, "reverse", f"tcp:{puerto}", f"tcp:{puerto}")
                    if codigo == 0:
                        configurados.add(serial)
                        activos.add(serial)
                        avisados.discard(serial)
                        print("Celu conectado por USB (adb). Abre en Chrome del celu: "
                              f"http://localhost:{puerto}/?t={token}", flush=True)
                    else:
                        print(f"adb reverse fallo para {serial}: {salida.strip()}", flush=True)
                        configurados.add(serial)  # no repetir el aviso cada 3 s
        except asyncio.CancelledError:
            raise
        except Exception as e:
            print(f"adb: {e!r}", flush=True)
        await asyncio.sleep(3)


async def ctx_adb(app):
    tarea = None
    if app["adb"]:
        tarea = asyncio.create_task(vigilar_adb(app))
    yield
    if tarea:
        tarea.cancel()
        try:
            await tarea
        except asyncio.CancelledError:
            pass


async def websocket(request):
    app = request.app
    token = request.query.get("t", "")
    if not secrets.compare_digest(token.encode(), app["token"].encode()):
        return web.Response(status=403, text="Token incorrecto")

    ws = web.WebSocketResponse(max_msg_size=4096, heartbeat=5)
    await ws.prepare(request)

    usados = app["jugadores"]
    libres = [n for n in range(1, app["max_controles"] + 1) if n not in usados]
    if not libres:
        await ws.send_json({"error": "lleno"})
        await ws.close()
        return ws
    jugador = libres[0]
    prueba = app["prueba"]

    try:
        control = app["controles"].get(jugador)
        if control is None:
            # Se crea la primera vez y se queda conectado hasta cerrar el servidor.
            control = crear_control(prueba, f"Jugador {jugador}")
            app["controles"][jugador] = control
    except Exception as e:
        print(f"No se pudo crear el control virtual: {e}", flush=True)
        await ws.send_json({"error": "sin_driver"})
        await ws.close()
        return ws

    usados.add(jugador)
    ip = request.remote
    print(f"Jugador {jugador} conectado desde {ip}", flush=True)
    await ws.send_json({"jugador": jugador})

    botones = set()
    ultimo = {"t": time.monotonic(), "sucio": False, "log": 0.0}

    async def watchdog():
        while True:
            await asyncio.sleep(0.1)
            if ultimo["sucio"] and time.monotonic() - ultimo["t"] > TIEMPO_WATCHDOG:
                control.reset()
                control.update()
                botones.clear()
                ultimo["sucio"] = False
                print(f"Jugador {jugador}: sin senal, reset (todo suelto)", flush=True)

    tarea = asyncio.create_task(watchdog())
    try:
        async for msg in ws:
            if msg.type != WSMsgType.TEXT:
                continue
            try:
                estado = limpiar_estado(json.loads(msg.data))
            except (ValueError, RecursionError):
                continue
            if estado is None:
                continue
            ahora = time.monotonic()
            pausa = ahora - ultimo["t"]
            if pausa > UMBRAL_PAUSA and ahora - ultimo["log"] >= 1.0:
                ultimo["log"] = ahora
                print(f"Jugador {jugador}: pausa de {int(pausa * 1000)} ms", flush=True)
            ultimo["t"] = ahora
            try:
                nuevos = aplicar_estado(control, estado, botones, prueba)
            except Exception as e:
                print(f"Jugador {jugador}: error al aplicar estado: {e}", flush=True)
                continue
            botones.clear()
            botones.update(nuevos)
            ultimo["sucio"] = estado_sucio(estado)
    finally:
        tarea.cancel()
        try:
            control.reset()
            control.update()
        except Exception:
            pass
        usados.discard(jugador)  # el control virtual se queda conectado
        print(f"Jugador {jugador} desconectado", flush=True)
    return ws


def crear_app(token, prueba, max_controles, adb=None, puerto=8765):
    app = web.Application()
    app["adb"] = adb
    app["puerto"] = puerto
    app.cleanup_ctx.append(ctx_adb)
    app["token"] = token
    app["prueba"] = prueba
    app["max_controles"] = max_controles
    app["jugadores"] = set()
    app["controles"] = {}  # numero de jugador -> control virtual (perezoso, persistente)
    app.router.add_get("/", pagina)
    app.router.add_get("/ws", websocket)
    for ruta, (archivo, tipo) in RUTAS_ESTATICAS.items():
        app.router.add_get(ruta, hacer_ruta_estatica(archivo, tipo))
    return app


def main():
    p = argparse.ArgumentParser(description="Control de Xbox 360 virtual desde el celu")
    p.add_argument("--puerto", type=int, default=8765, help="puerto (por defecto 8765)")
    p.add_argument("--prueba", action="store_true",
                   help="usa un control falso que imprime el estado (sin vgamepad)")
    p.add_argument("--max-controles", type=int, default=4, help="maximo de celus (por defecto 4)")
    p.add_argument("--token", default=None, help=argparse.SUPPRESS)
    p.add_argument("--archivo-clave", default=str(AQUI / "clave.txt"), help=argparse.SUPPRESS)
    p.add_argument("--nueva-clave", action="store_true", help="genera una clave nueva")
    p.add_argument("--adb", default=None, help="ruta de adb")
    p.add_argument("--sin-adb", action="store_true", help="no usar adb")
    args = p.parse_args()

    app = crear_app(None, args.prueba, args.max_controles, None, args.puerto)
    if not args.prueba:
        try:
            # Crea el control del Jugador 1 ya, asi existe antes de abrir el juego
            # (y comprueba que ViGEmBus esta instalado).
            app["controles"][1] = crear_control(False, "Jugador 1")
        except Exception as e:
            print("No se pudo crear el control virtual de Xbox 360.")
            print(f"Detalle: {e}")
            print("Falta el driver ViGEmBus (o vgamepad). Instalalo desde:")
            print("  https://github.com/nefarius/ViGEmBus/releases")
            print("Luego vuelve a abrir este programa.")
            sys.exit(1)

    token = args.token or cargar_clave(args.archivo_clave, args.nueva_clave)
    adb = None if args.sin_adb else buscar_adb(args.adb)
    print("=" * 60)
    print("Control virtual listo.")
    if args.prueba:
        print("(MODO PRUEBA: control falso, no se crea ningun control real)")
    if adb:
        print("Modo recomendado, con depuracion USB (adb): el link aparece cuando conectes el celu.")
    else:
        print("No se encontro adb, solo modo anclaje.")
    print("Modo anclaje USB (sin giroscopio ni instalar app). Abre UNO de estos enlaces en Chrome del celu.")
    print("Con anclaje USB normalmente es el que empieza con 192.168.")
    for ip in ips_locales():
        print(f"  http://{ip}:{args.puerto}/?t={token}")
    print("Para cerrar: Ctrl+C")
    print("=" * 60, flush=True)

    app["token"] = token
    app["adb"] = adb
    web.run_app(app, host="0.0.0.0", port=args.puerto, print=None)


if __name__ == "__main__":
    main()
