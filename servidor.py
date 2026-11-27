"""Servidor del control virtual de Xbox 360 (celu -> PC con Windows)."""
import argparse
import asyncio
import json
import math
import secrets
import socket
import sys
import time
from pathlib import Path

from aiohttp import web, WSMsgType

AQUI = Path(__file__).resolve().parent
MAX_BOTONES_MSG = 20
TIEMPO_WATCHDOG = 0.5

# Nombre del boton en el protocolo -> nombre en vgamepad.XUSB_BUTTON
BOTONES = {
    "A": "A", "B": "B", "X": "X", "Y": "Y",
    "LB": "LEFT_SHOULDER", "RB": "RIGHT_SHOULDER",
    "BACK": "BACK", "START": "START", "GUIDE": "GUIDE",
    "LS": "LEFT_THUMB", "RS": "RIGHT_THUMB",
    "UP": "DPAD_UP", "DOWN": "DPAD_DOWN",
    "LEFT": "DPAD_LEFT", "RIGHT": "DPAD_RIGHT",
}

vg = None  # se importa solo si no es modo prueba


class ControlFalso:
    """Imita la interfaz de VX360Gamepad e imprime el estado."""

    def __init__(self, nombre="?"):
        self.nombre = nombre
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
        control = crear_control(prueba, f"Jugador {jugador}")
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
    ultimo = {"t": time.monotonic(), "sucio": False}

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
            ultimo["t"] = time.monotonic()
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
        del control
        usados.discard(jugador)
        print(f"Jugador {jugador} desconectado", flush=True)
    return ws


def crear_app(token, prueba, max_controles):
    app = web.Application()
    app["token"] = token
    app["prueba"] = prueba
    app["max_controles"] = max_controles
    app["jugadores"] = set()
    app.router.add_get("/", pagina)
    app.router.add_get("/ws", websocket)
    return app


def main():
    p = argparse.ArgumentParser(description="Control de Xbox 360 virtual desde el celu")
    p.add_argument("--puerto", type=int, default=8765, help="puerto (por defecto 8765)")
    p.add_argument("--prueba", action="store_true",
                   help="usa un control falso que imprime el estado (sin vgamepad)")
    p.add_argument("--max-controles", type=int, default=4, help="maximo de celus (por defecto 4)")
    p.add_argument("--token", default=None, help=argparse.SUPPRESS)
    args = p.parse_args()

    if not args.prueba:
        try:
            prueba_ctrl = crear_control(False)
            del prueba_ctrl
        except Exception as e:
            print("No se pudo crear el control virtual de Xbox 360.")
            print(f"Detalle: {e}")
            print("Falta el driver ViGEmBus (o vgamepad). Instalalo desde:")
            print("  https://github.com/nefarius/ViGEmBus/releases")
            print("Luego vuelve a abrir este programa.")
            sys.exit(1)

    token = args.token or secrets.token_urlsafe(8)
    print("=" * 60)
    print("Control virtual listo.")
    if args.prueba:
        print("(MODO PRUEBA: control falso, no se crea ningun control real)")
    print("Abre UNO de estos enlaces en Chrome del celu.")
    print("Con Anclaje USB normalmente es el que empieza con 192.168.")
    for ip in ips_locales():
        print(f"  http://{ip}:{args.puerto}/?t={token}")
    print("Para cerrar: Ctrl+C")
    print("=" * 60, flush=True)

    app = crear_app(token, args.prueba, args.max_controles)
    web.run_app(app, host="0.0.0.0", port=args.puerto, print=None)


if __name__ == "__main__":
    main()
