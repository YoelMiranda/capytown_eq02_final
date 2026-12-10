import json, sys, time, rclpy
from std_msgs.msg import String
rclpy.init(); n = rclpy.create_node('claude_vigia_vuelta')
pub = n.create_publisher(String, '/granprix/orden', 10)
t_max = float(sys.argv[1]) if len(sys.argv) > 1 else 420
st = {'ult': None, 'd': {}}
def cb(m):
    d = json.loads(m.data); k = (d.get('estado'), d.get('detalle'))
    if k != st['ult']:
        st['ult'] = k; print(time.strftime('%H:%M:%S'), *k, flush=True)
    st['d'] = d
n.create_subscription(String, '/granprix/estado_carrito', cb, 10)
t0 = time.time()
while time.time() - t0 < 5: rclpy.spin_once(n, timeout_sec=0.1)
pub.publish(String(data='iniciar')); print('iniciar enviado', flush=True)
salidas_e2, previo, fin = 0, '', None
while time.time() - t0 < t_max:
    rclpy.spin_once(n, timeout_sec=0.1)
    d = st['d']; det = d.get('detalle', '') or ''
    if det != previo and 'E2' in det and ('→' in det or '->' in det) and d.get('estado') == 'SALIENDO':
        salidas_e2 += 1
        if salidas_e2 == 2:
            pub.publish(String(data='estop')); fin = 'estop: vuelta completa, salía otra vez hacia E2'; break
    previo = det
    if d.get('estado') in ('FALLA', 'FIN') and time.time() - t0 > 9:
        pub.publish(String(data='estop')); fin = f"{d.get('estado')} {det}"; break
else:
    pub.publish(String(data='estop')); fin = 'estop por tiempo'
for _ in range(10): rclpy.spin_once(n, timeout_sec=0.1)
print('FIN:', fin, f'({time.time() - t0:.0f} s)', flush=True)
