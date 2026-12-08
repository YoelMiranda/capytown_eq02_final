import sys, math, cv2, numpy as np
sys.path.insert(0, '/root/eq02_ws/src/capytown_granprix')
from capytown_granprix.nodos.vision_tag import DetectorOpenCV
from capytown_granprix.nucleo.geometria import pose_en_dock
K = (352.0, 471.0, 320.0, 240.0)
c = cv2.VideoCapture(0); c.set(3, 640); c.set(4, 480)
det = DetectorOpenCV()
res = {}
for i in range(25):
    ok, img = c.read()
    if not ok: continue
    for d in det.detect(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), camera_params=K, tag_size=0.06):
        r, t = d.pose_R, d.pose_t.reshape(3)
        yaw = math.atan2(r[0, 2], r[2, 2])
        p = pose_en_dock(float(t[0]), float(t[2]), yaw, 0.40, 0.12, 0.0, 1.0)
        res.setdefault(d.tag_id, []).append((t[0], t[2], math.degrees(yaw), p.x, p.y, math.degrees(p.th)))
for k, v in sorted(res.items()):
    a = np.median(np.array(v), axis=0)
    print(f'tag {k}: n={len(v)} tx={a[0]:+.3f} tz={a[1]:.3f} yaw={a[2]:+.1f}  -> dock dx={a[3]*100:+.1f}cm dy={a[4]*100:+.1f}cm th={a[5]:+.1f}')
