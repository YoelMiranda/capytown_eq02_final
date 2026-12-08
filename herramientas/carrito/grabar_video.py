import sys, time, urllib.request
n = int(sys.argv[1]); dt = float(sys.argv[2]); pref = sys.argv[3]
r = urllib.request.urlopen('http://127.0.0.1:8081/video', timeout=5)
buf = b''; k = 0; t = 0
while k < n:
    buf += r.read(4096)
    a = buf.find(b'\xff\xd8'); b = buf.find(b'\xff\xd9', a)
    if a >= 0 and b > a:
        if time.time() - t >= dt:
            open(f'{pref}{k:02d}.jpg', 'wb').write(buf[a:b + 2]); k += 1; t = time.time()
        buf = buf[b + 2:]
