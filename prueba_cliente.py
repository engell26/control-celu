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
    def __init__(self, *extra, token=True):
        self.puerto = puerto_libre()
        self.lineas = []
        self.proc = subprocess.Popen(
            [sys.executable, "-u", str(AQUI / "servidor.py"), "--prueba", "--sin-adb",
             "--puerto", str(self.puerto), *(["--token", TOKEN] if token else []), *extra],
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

            for ruta, tipo in [("/manifest.webmanifest", "application/manifest+json"),
                               ("/sw.js", "application/javascript"),
                               ("/icono-192.png", "image/png"), ("/icono-512.png", "image/png")]:
                async with s.get(base + ruta) as r:
                    cuerpo_b = await r.read()
                    ok(f"{ruta} 200 y {tipo}", r.status == 200 and r.headers["Content-Type"].startswith(tipo)
                       and len(cuerpo_b) > 0)
                    if ruta == "/manifest.webmanifest":
                        man = json.loads(cuerpo_b)
                        ok("manifest tiene los campos", all(k in man for k in (
                            "name", "short_name", "id", "start_url", "scope", "display", "icons"))
                           and any(i.get("purpose") == "maskable" for i in man["icons"]))
                    if ruta == "/sw.js":
                        ok("sw.js con Cache-Control no-cache", r.headers.get("Cache-Control") == "no-cache")
                    if ruta.endswith(".png"):
                        ok(f"{ruta} es PNG", cuerpo_b[:8] == b"\x89PNG\r\n\x1a\n")
            for ruta in ("/servidor.py", "/static/../servidor.py", "/static/index.html", "/clave.txt"):
                async with s.get(base + ruta) as r:
                    ok(f"{ruta} -> 404", r.status == 404)
            async with s.get(base + "/%2e%2e/servidor.py") as r:
                ok("/%2e%2e/servidor.py -> 404", r.status == 404)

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
            ok("watchdog no actua antes de 1.5 s", "reset" not in "\n".join(srv.lineas[n:]))
            await asyncio.sleep(1.0)
            nuevas = "\n".join(srv.lineas[n:])
            ok("(e) sin mensajes >1.5 s -> reset", "reset" in nuevas and "botones=-" in nuevas)
            n = len(srv.lineas)
            await ws.send_json({"b": ["X"]})
            await asyncio.sleep(0.4)
            await ws.send_json({"b": []})
            await asyncio.sleep(0.2)
            ok("registra la pausa (>300 ms)", "Jugador 1: pausa de" in "\n".join(srv.lineas[n:]))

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
            await asyncio.sleep(0.2)
            ws4 = await s.ws_connect(f"{base}/ws?t={TOKEN}")
            await ws4.receive_json(timeout=3)
            await ws4.close()
            await asyncio.sleep(0.2)
            creados = [l for l in srv.lineas if "creado" in l]
            ok("el control del jugador 1 se reutiliza al reconectar (creado 1 vez)", len(creados) == 1)
    finally:
        srv.parar()


def clave_persistente():
    import tempfile
    sys.path.insert(0, str(AQUI))
    import servidor
    with tempfile.TemporaryDirectory() as d:
        arch = str(Path(d) / "clave.txt")
        def arrancar(*extra):
            srv = Servidor("--archivo-clave", arch, *extra, token=False)
            srv.parar()
            return Path(arch).read_text().strip()
        c1 = arrancar()
        ok("clave se guarda y es valida", bool(servidor.RE_CLAVE.fullmatch(c1)))
        ok("reiniciar conserva la clave", arrancar() == c1)
        ok("--nueva-clave la cambia", arrancar("--nueva-clave") != c1)
        Path(arch).write_text("mal!")
        ok("archivo invalido se regenera", bool(servidor.RE_CLAVE.fullmatch(arrancar())))
        Path(arch).unlink()
        Servidor("--archivo-clave", arch, token=True).parar()
        ok("--token no se guarda", not Path(arch).exists())


def adb_parseo():
    sys.path.insert(0, str(AQUI))
    from servidor import parsear_dispositivos as pd
    ok("adb: vacio", pd("") == {})
    ok("adb: solo cabecera", pd("List of devices attached\n\n") == {})
    ok("adb: device", pd("List of devices attached\nABC123\tdevice\n\n") == {"ABC123": "device"})
    ok("adb: unauthorized", pd("List of devices attached\nABC\tunauthorized\n") == {"ABC": "unauthorized"})
    ok("adb: offline y varios", pd("List of devices attached\nA\toffline\nB\tdevice\n") ==
       {"A": "offline", "B": "device"})
    ok("adb: ignora lineas de daemon", pd("* daemon started successfully\nList of devices attached\nX\tdevice\n") == {"X": "device"})


asyncio.run(principal())
clave_persistente()
adb_parseo()
print(f"\n{sum(resultados)}/{len(resultados)} pruebas OK")
sys.exit(0 if all(resultados) else 1)
