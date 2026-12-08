import json, sys, time, rclpy
from std_msgs.msg import String
rclpy.init(); n = rclpy.create_node('claude_vigia')
pub = n.create_publisher(String, '/granprix/orden', 10)
parar_en = sys.argv[1] if len(sys.argv) > 1 else 'E3'
t_max = float(sys.argv[2]) if len(sys.argv) > 2 else 360
st = {'ultimo': None, 'bit': 0}
def cb(m):
    d = json.loads(m.data)
    k = (d['estado'], d['detalle'])
    if k != st['ultimo']:
        st['ultimo'] = k
        print(time.strftime('%H:%M:%S'), 'ESTADO', *k, flush=True)
    for b in d.get('bitacora', [])[st['bit'] - len(d.get('bitacora', [])):] if False else []:
        pass
    st['d'] = d
n.create_subscription(String, '/granprix/estado_carrito', cb, 10)
t0 = time.time()
while time.time() - t0 < 3: rclpy.spin_once(n, timeout_sec=0.1)
pub.publish(String(data='reset' if 'RESET' in sys.argv else 'iniciar')) if 'NOINI' not in sys.argv else None; print('iniciar enviado', flush=True)
fin = None
while time.time() - t0 < t_max:
    rclpy.spin_once(n, timeout_sec=0.1)
    d = st.get('d') or {}
    det = d.get('detalle', '')
    if parar_en in det and ('→' in det or '->' in det):
        pub.publish(String(data='estop')); fin = 'estop: iba hacia ' + parar_en; break
    if d.get('estado') in ('FALLA', 'FIN') and time.time() - t0 > 9:
        if 'RESET1' in sys.argv and not st.get('reset_hecho') and 'E1' in det:
            st['reset_hecho'] = True
            pub.publish(String(data='reset')); print('reset enviado (retomar en la estación visible)', flush=True)
            continue
        fin = d.get('estado') + ' ' + det; break
else:
    pub.publish(String(data='estop')); fin = 'estop por tiempo'
for _ in range(10): rclpy.spin_once(n, timeout_sec=0.1)
print('FIN VIGIA:', fin, flush=True)
