"""Kısa ömürlü imza istekleri ve sınırlı boyutta çizim."""
import hashlib
import secrets
import struct
import time
import zlib
from dataclasses import dataclass


@dataclass(frozen=True)
class Invitation:
    digest: bytes
    user_id: str
    version: int
    expires: float
    started: float


def issue(tunnel, task, user_id):
    # Bu tabloya yalnızca db.tx yazma kilidi altında erişilir.
    now = time.monotonic()
    key = secrets.token_urlsafe(32)
    tunnel.invites = {k: v for k, v in tunnel.invites.items() if v.expires > now}
    tunnel.invites[task["id"]] = Invitation(hashlib.sha256(key.encode()).digest(), user_id,
                                             task["version"], now + 600, tunnel.started_at)
    return key


def render(strokes):
    """Yalnızca sınırlı sayıda koordinat kabul et. PNG'yi sunucuda oluştur."""
    w, h = 800, 240
    if not isinstance(strokes, list) or not 1 <= len(strokes) <= 100:
        raise ValueError
    pixels = bytearray(b'\xff') * (w * h)
    budget = 30000
    for line in strokes:
        if not isinstance(line, list) or not line or len(line) > 4000:
            raise ValueError
        last = None
        for point in line:
            if not isinstance(point, list) or len(point) != 2 or any(type(n) is not int for n in point):
                raise ValueError
            x, y = point
            if not (0 <= x < w and 0 <= y < h):
                raise ValueError
            if last:
                a, b = last
                steps = max(abs(x-a), abs(y-b), 1)
                budget -= steps
                if budget < 0:
                    raise ValueError
                for i in range(steps + 1):
                    u, v = a + (x-a)*i//steps, b + (y-b)*i//steps
                    for row in range(max(0, v-1), min(h, v+2)):
                        for col in range(max(0, u-1), min(w, u+2)):
                            pixels[row*w + col] = 18
            last = point
    if pixels.count(18) < 40:
        raise ValueError

    def chunk(tag, data):
        return struct.pack('>I', len(data)) + tag + data + struct.pack('>I', zlib.crc32(tag + data))

    raw = b''.join(b'\0' + pixels[i:i+w] for i in range(0, len(pixels), w))
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 0, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b''))
