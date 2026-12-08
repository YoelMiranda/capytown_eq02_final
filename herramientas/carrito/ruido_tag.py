import json, math, time, statistics as st, rclpy
from geometry_msgs.msg import PoseStamped
rclpy.init(); n = rclpy.create_node('claude_ruido'); v = []
def cb(m):
    q = m.pose.orientation
    v.append((m.header.frame_id, m.pose.position.x, m.pose.position.y, math.degrees(2 * math.atan2(q.z, q.w))))
n.create_subscription(PoseStamped, '/pit/medicion', cb, 50)
t0 = time.time()
while time.time() - t0 < 6: rclpy.spin_once(n, timeout_sec=0.1)
for k in sorted(set(a[0] for a in v)):
    w = [a for a in v if a[0] == k]
    for i, nom in ((1, 'dx cm'), (2, 'dy cm'), (3, 'th deg')):
        xs = [a[i] * (100 if i < 3 else 1) for a in w]
        print(k, len(w), nom, f'mediana {st.median(xs):+.2f}  desv {st.pstdev(xs):.2f}  rango {min(xs):+.2f}..{max(xs):+.2f}')
