"""Genera static/icono-192.png y static/icono-512.png (solo biblioteca estandar)."""
import struct
import zlib
from pathlib import Path

DESTINO = Path(__file__).resolve().parent.parent / "static"
FONDO = (0x10, 0x12, 0x16, 255)
GRIS = (0x5B, 0x62, 0x72, 255)
BOTONES = [((0x2E, 0x9E, 0x44, 255), 0.0, 0.1),   # A abajo
           ((0xC9, 0x3A, 0x3A, 255), 0.1, 0.0),   # B derecha
           ((0x2F, 0x6F, 0xD0, 255), -0.1, 0.0),  # X izquierda
           ((0xD6, 0xB2, 0x23, 255), 0.0, -0.1)]  # Y arriba


def dentro_rect_redondeado(x, y, cx, cy, mx, my, r):
    dx = max(abs(x - cx) - (mx - r), 0)
    dy = max(abs(y - cy) - (my - r), 0)
    return dx * dx + dy * dy <= r * r


def pixel(u, v):
    """u, v en [0,1]. Todo el dibujo cabe en el 60% central."""
    if dentro_rect_redondeado(u, v, 0.5, 0.5, 0.30, 0.20, 0.12):
        for color, dx, dy in BOTONES:
            # diamante a la derecha del cuerpo
            cx, cy = 0.63 + dx, 0.5 + dy
            if (u - cx) ** 2 + (v - cy) ** 2 <= 0.045 ** 2:
                return color
        # cruceta simple a la izquierda
        if dentro_rect_redondeado(u, v, 0.34, 0.5, 0.075, 0.025, 0.01) or \
           dentro_rect_redondeado(u, v, 0.34, 0.5, 0.025, 0.075, 0.01):
            return FONDO
        return GRIS
    return FONDO


def crear_png(n):
    filas = []
    for y in range(n):
        fila = bytearray([0])
        for x in range(n):
            # 2x2 de suavizado
            acum = [0, 0, 0, 0]
            for sy in (0.25, 0.75):
                for sx in (0.25, 0.75):
                    c = pixel((x + sx) / n, (y + sy) / n)
                    for i in range(4):
                        acum[i] += c[i]
            fila += bytes(a // 4 for a in acum)
        filas.append(bytes(fila))
    def trozo(tipo, datos):
        t = tipo + datos
        return struct.pack(">I", len(datos)) + t + struct.pack(">I", zlib.crc32(t) & 0xFFFFFFFF)
    return (b"\x89PNG\r\n\x1a\n" + trozo(b"IHDR", struct.pack(">IIBBBBB", n, n, 8, 6, 0, 0, 0))
            + trozo(b"IDAT", zlib.compress(b"".join(filas), 9)) + trozo(b"IEND", b""))


if __name__ == "__main__":
    for n in (192, 512):
        (DESTINO / f"icono-{n}.png").write_bytes(crear_png(n))
        print(f"icono-{n}.png listo")
