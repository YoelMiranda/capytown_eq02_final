#!/usr/bin/env python3
"""Broker MQTT 3.1.1 propio del equipo 02, para probar sin la red del curso. Solo libreria estandar.

Corre en el carro (Pi5) y los demas se conectan a su IP, puerto 1883.
Soporta lo que usa el proyecto: CONNECT con Last Will, PUBLISH QoS 0/1, retenidos,
SUBSCRIBE con + y #, UNSUBSCRIBE, PINGREQ y DISCONNECT. No pide usuario ni clave.

    python3 broker_eq02.py [puerto]
"""
import asyncio
import struct
import sys

retenidos = {}   # topico -> payload
clientes = {}    # id -> Conexion


def coincide(filtro, topico):
    f, t = filtro.split('/'), topico.split('/')
    for i, p in enumerate(f):
        if p == '#':
            return True
        if i >= len(t) or (p != '+' and p != t[i]):
            return False
    return len(f) == len(t)


def armar(cabecera, cuerpo):
    n, largo = len(cuerpo), bytearray()
    while True:
        b, n = n % 128, n // 128
        largo.append(b | (0x80 if n else 0))
        if not n:
            return bytes([cabecera]) + bytes(largo) + cuerpo


def leer_texto(b, i):
    n = struct.unpack('>H', b[i:i + 2])[0]
    return b[i + 2:i + 2 + n], i + 2 + n


class Conexion:
    def __init__(self, w):
        self.w, self.filtros, self.will, self.id = w, set(), None, ''

    def enviar(self, topico, payload, retain=False):
        t = topico.encode()
        self.w.write(armar(0x30 | int(retain), struct.pack('>H', len(t)) + t + payload))


def repartir(topico, payload, retain):
    if retain:
        if payload:
            retenidos[topico] = payload
        else:
            retenidos.pop(topico, None)
    for c in list(clientes.values()):
        if any(coincide(f, topico) for f in c.filtros):
            try:
                c.enviar(topico, payload)
            except OSError:
                pass


async def paquete(r):
    b1 = (await r.readexactly(1))[0]
    mult, largo = 1, 0
    while True:
        d = (await r.readexactly(1))[0]
        largo += (d & 0x7F) * mult
        mult *= 128
        if not d & 0x80:
            break
    return b1, await r.readexactly(largo)


async def atender(r, w):
    c, keep, limpio = Conexion(w), 60, False
    try:
        while True:
            b1, cu = await asyncio.wait_for(paquete(r), timeout=keep * 1.5 + 1)
            tipo = b1 >> 4
            if tipo == 1:                                   # CONNECT
                _, i = leer_texto(cu, 0)
                flags, keep = cu[i + 1], (struct.unpack('>H', cu[i + 2:i + 4])[0] or 60)
                ident, i = leer_texto(cu, i + 4)
                c.id = ident.decode() or f'anon{id(c)}'
                if flags & 0x04:
                    wt, i = leer_texto(cu, i)
                    wm, i = leer_texto(cu, i)
                    c.will = (wt.decode(), wm, bool(flags & 0x20))
                if c.id in clientes:
                    clientes[c.id].w.close()
                clientes[c.id] = c
                w.write(b'\x20\x02\x00\x00')
                print('conectado', c.id, flush=True)
            elif tipo == 3:                                 # PUBLISH
                qos, retain = (b1 >> 1) & 3, bool(b1 & 1)
                topico, i = leer_texto(cu, 0)
                if qos:
                    w.write(b'\x40\x02' + cu[i:i + 2])
                    i += 2
                repartir(topico.decode(), cu[i:], retain)
            elif tipo == 8:                                 # SUBSCRIBE
                pid, i, ok = cu[:2], 2, bytearray()
                while i < len(cu):
                    f, i = leer_texto(cu, i)
                    i += 1
                    c.filtros.add(f.decode())
                    ok.append(0)
                    for t, p in list(retenidos.items()):
                        if coincide(f.decode(), t):
                            c.enviar(t, p, retain=True)
                w.write(armar(0x90, pid + bytes(ok)))
            elif tipo == 10:                                # UNSUBSCRIBE
                pid, i = cu[:2], 2
                while i < len(cu):
                    f, i = leer_texto(cu, i)
                    c.filtros.discard(f.decode())
                w.write(b'\xb0\x02' + pid)
            elif tipo == 12:                                # PINGREQ
                w.write(b'\xd0\x00')
            elif tipo == 14:                                # DISCONNECT
                limpio = True
                break
            await w.drain()
    except (asyncio.IncompleteReadError, asyncio.TimeoutError, ConnectionError, OSError):
        pass
    finally:
        if clientes.get(c.id) is c:
            del clientes[c.id]
        if c.will and not limpio:
            repartir(*c.will)
        print('desconectado', c.id, '' if limpio else '(sin aviso)', flush=True)
        w.close()


async def main(puerto):
    srv = await asyncio.start_server(atender, '0.0.0.0', puerto)
    print(f'broker eq02 en 0.0.0.0:{puerto}', flush=True)
    async with srv:
        await srv.serve_forever()


if __name__ == '__main__':
    asyncio.run(main(int(sys.argv[1]) if len(sys.argv) > 1 else 1883))
