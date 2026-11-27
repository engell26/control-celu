"""Pruebas del servidor en modo --prueba. Uso: .venv/bin/python prueba_cliente.py"""
import asyncio
import json
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

import aiohttp

AQUI = Path(__file__).resolve().parent
TOKEN = "tokenprueba"


def puerto_libre():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


class Servidor:
    def __init__(self, *extra):
        self.puerto = puerto_libre()
        self.lineas = []
        self.proc = subprocess.Popen(
            [sys.executable, "-u", str(AQUI / "servidor.py"), "--prueba",
             "--puerto", str(self.puerto), "--token", TOKEN, *extra],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        threading.Thread(target=self._leer, daemon=True).start()
        for _ in range(100):
            try:
                socket.create_connection(("127.0.0.1", self.puerto), 0.2).close()
                return
            except OSError:
                time.sleep(0.1)
        raise RuntimeError("el servidor no arranco")

    def _leer(self):
        for linea in self.proc.stdout:
            self.lineas.append(linea.rstrip())

    def salida(self):
        return "\n".join(self.lineas)

    def parar(self):
        self.proc.terminate()
        self.proc.wait(5)


resultados = []


def ok(nombre, cond):
    resultados.append(cond)
    print(("OK   " if cond else "FALLO"), nombre)


async def principal():
    srv = Servidor()
    base = f"http://127.0.0.1:{srv.puerto}"
    try:
        async with aiohttp.ClientSession() as s:
            async with s.get(base + "/") as r:
                cuerpo = await r.text()
                ok("(a) GET / 200 y HTML", r.status == 200 and "<html" in cuerpo)

            try:
                await s.ws_connect(f"{base}/ws?t=malo")
                ok("(b) token malo -> 403", False)
            except aiohttp.WSServerHandshakeError as e:
                ok("(b) token malo -> 403", e.status == 403)

            ws = await s.ws_connect(f"{base}/ws?t={TOKEN}")
            m = await ws.receive_json(timeout=3)
            ok("(c) recibe jugador 1", m == {"jugador": 1})
            await ws.send_json({"b": ["A", "NOEXISTE"], "lx": 0.5, "ly": -1,
                                "rx": "x", "ry": float("nan"), "lt": 5, "rt": 0})
            await asyncio.sleep(0.2)
            sal = srv.salida()
            ok("(c) estado: A presionado, ly invertido (+1), lt clamp 1",
               "botones=A " in sal and "lx=0.50 ly=1.00" in sal and "lt=1.00" in sal
               and "rx=0.00 ry=0.00" in sal)

            await ws.send_str("esto no es json")
            await ws.send_str("[1,2,3]")
            await ws.send_str("x" * 3000)
            await ws.send_json({"b": "A"})
            await asyncio.sleep(0.1)
            await ws.send_json({"b": ["B"], "lx": 0, "ly": 0})
            await asyncio.sleep(0.2)
            ok("(d) basura no cierra la conexion",
               not ws.closed and "botones=B " in srv.salida())

            n = len(srv.lineas)
            await ws.send_json({"b": ["X"], "lx": 1})
            await asyncio.sleep(1.0)
            nuevas = "\n".join(srv.lineas[n:])
            ok("(e) sin mensajes >500ms -> reset", "reset" in nuevas and "botones=-" in nuevas)

            await ws.send_str("x" * 5000)  # excede max_msg_size
            await asyncio.sleep(0.3)
            ok("mensaje enorme cierra solo esa conexion y el servidor sigue vivo",
               srv.proc.poll() is None)
            await ws.close()
    finally:
        srv.parar()

    srv = Servidor("--max-controles", "1")
    base = f"http://127.0.0.1:{srv.puerto}"
    try:
        async with aiohttp.ClientSession() as s:
            ws1 = await s.ws_connect(f"{base}/ws?t={TOKEN}")
            await ws1.receive_json(timeout=3)
            ws2 = await s.ws_connect(f"{base}/ws?t={TOKEN}")
            m = await ws2.receive_json(timeout=3)
            ok("(f) segunda conexion con max 1 -> lleno", m == {"error": "lleno"})
            await ws1.close()
            await asyncio.sleep(0.3)
            ws3 = await s.ws_connect(f"{base}/ws?t={TOKEN}")
            m = await ws3.receive_json(timeout=3)
            ok("numero de jugador se libera al desconectar", m == {"jugador": 1})
            await ws3.close()
    finally:
        srv.parar()


asyncio.run(principal())
print(f"\n{sum(resultados)}/{len(resultados)} pruebas OK")
sys.exit(0 if all(resultados) else 1)
