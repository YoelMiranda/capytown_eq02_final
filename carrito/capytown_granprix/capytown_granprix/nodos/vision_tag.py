#!/usr/bin/env python3
"""Visión de tag: AprilTag 36h11 (pupil-apriltags, igual que la herramienta del curso) y pose
del carrito en el marco del dock. También graba un video por vuelta y sirve el video en vivo.

Publica /pit/medicion (PoseStamped): frame_id = 'dockN', position.x = dx, position.y = dy,
orientación = dth (yaw). Lee /granprix/estado_carrito para saber vuelta y cronómetro.
Video en vivo (MJPEG): http://IP:8081/video
"""

import json
import math
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace

import cv2
import numpy as np
import rclpy
from geometry_msgs.msg import PoseStamped
from rclpy.node import Node
from std_msgs.msg import String

from ..nucleo.geometria import pose_en_dock


class DetectorOpenCV:
    """Respaldo sin pupil-apriltags: AprilTag 36h11 con cv2.aruco y pose con solvePnP.

    Misma interfaz que se usa de pupil_apriltags.Detector (tag_id, corners, pose_R, pose_t, pose_err).
    """

    def __init__(self):
        a = cv2.aruco
        dic = a.getPredefinedDictionary(a.DICT_APRILTAG_36h11)
        par = a.DetectorParameters() if hasattr(a, 'ArucoDetector') else a.DetectorParameters_create()
        par.cornerRefinementMethod = a.CORNER_REFINE_SUBPIX
        if hasattr(a, 'ArucoDetector'):                      # OpenCV >= 4.7
            self._detectar = a.ArucoDetector(dic, par).detectMarkers
        else:
            self._detectar = lambda g: a.detectMarkers(g, dic, parameters=par)

    def detect(self, gris, estimate_tag_pose=True, camera_params=None, tag_size=0.06):
        esquinas, ids, _ = self._detectar(gris)
        if ids is None:
            # tag lejano (< ~25 px): se busca en la imagen ampliada x2 y se vuelve a la escala real
            grande = cv2.resize(gris, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
            esquinas, ids, _ = self._detectar(grande)
            if ids is None:
                return []
            esquinas = [np.asarray(c, dtype=np.float32) / 2.0 for c in esquinas]
        fx, fy, cx, cy = camera_params
        K = np.array([[fx, 0, cx], [0, fy, cy], [0, 0, 1]], dtype=float)
        h = tag_size / 2
        # x a la derecha, y abajo, z hacia dentro del tag (igual que pupil-apriltags)
        obj = np.array([[-h, -h, 0], [h, -h, 0], [h, h, 0], [-h, h, 0]], dtype=float)
        salida = []
        for c, i in zip(esquinas, np.asarray(ids).reshape(-1)):
            pts = c.reshape(4, 2).astype(float)
            ok, rvec, tvec = cv2.solvePnP(obj, pts, K, None, flags=cv2.SOLVEPNP_IPPE)
            if ok:
                rvec, tvec = cv2.solvePnPRefineLM(obj, pts, K, None, rvec, tvec)   # afina el ángulo
                salida.append(SimpleNamespace(tag_id=int(i), corners=pts, pose_err=0.0,
                                              pose_R=cv2.Rodrigues(rvec)[0], pose_t=tvec.reshape(3, 1)))
        return salida


class VisionTag(Node):
    def __init__(self):
        super().__init__('vision_tag')
        P = self.declare_parameter
        P('camara', '0')                 # índice o pipeline de GStreamer
        P('ancho', 640)
        P('alto', 480)
        P('fps', 15)
        P('tamano_tag', 0.06)            # lado del cuadrado negro del tag, m
        P('fx', 0.0)                     # 0 = se calcula con fov_h (aproximado)
        P('fy', 0.0)
        P('cx', 0.0)
        P('cy', 0.0)
        P('fov_h', 70.0)
        P('distorsion', [0.0])           # k1 k2 p1 p2 k3 de la calibración; [0.0] = sin corregir
        P('dist_tag_dock', 0.40)
        P('cam_x', 0.12)
        P('cam_y', 0.0)
        P('signo_yaw', 1.0)
        P('ids', [1, 2, 3, 4])
        P('max_error_pose', 1e-4)
        P('evidencia_dir', os.path.expanduser('~/granprix_evidencia/actual'))
        P('puerto_video', 8081)
        P('grabar', True)
        g = lambda n: self.get_parameter(n).value
        self.ancho, self.alto, self.fps = int(g('ancho')), int(g('alto')), int(g('fps'))
        self.tam = float(g('tamano_tag'))
        fx = float(g('fx')) or (self.ancho / 2) / math.tan(math.radians(float(g('fov_h'))) / 2)
        self.K = (fx, float(g('fy')) or fx, float(g('cx')) or self.ancho / 2, float(g('cy')) or self.alto / 2)
        dist = [float(v) for v in g('distorsion')]
        self.mapas = None
        if any(abs(v) > 0 for v in dist):
            Km = np.array([[self.K[0], 0, self.K[2]], [0, self.K[1], self.K[3]], [0, 0, 1]])
            self.mapas = cv2.initUndistortRectifyMap(Km, np.array(dist), None, Km,
                                                     (self.ancho, self.alto), cv2.CV_16SC2)
        self.geo = dict(dist_tag_dock=float(g('dist_tag_dock')), cam_x=float(g('cam_x')),
                        cam_y=float(g('cam_y')), signo_yaw=float(g('signo_yaw')))
        self.ids = set(int(i) for i in g('ids'))
        self.max_err = float(g('max_error_pose'))
        self.dir_video = os.path.join(g('evidencia_dir'), 'videos')
        self.grabar = bool(g('grabar'))

        try:
            from pupil_apriltags import Detector
            self.detector = Detector(families='tag36h11', nthreads=2, quad_decimate=1.0)
        except ImportError:
            self.detector = DetectorOpenCV()
            self.get_logger().warn(f'sin pupil_apriltags: uso OpenCV {cv2.__version__} (cv2.aruco)')
        cam = str(g('camara'))
        self.cap = cv2.VideoCapture(int(cam) if cam.isdigit() else cam,
                                    cv2.CAP_GSTREAMER if '!' in cam else cv2.CAP_ANY)
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.ancho)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.alto)
        self.cap.set(cv2.CAP_PROP_FPS, self.fps)
        if not self.cap.isOpened():
            self.get_logger().error(f'no se pudo abrir la cámara {cam}')

        self.pub = self.create_publisher(PoseStamped, '/pit/medicion', 20)
        self.create_subscription(String, '/granprix/estado_carrito', self._cb_estado, 5)
        self.estado = {}
        self.jpeg = None
        self.jpeg_cond = threading.Condition()
        self.escritor, self.vuelta_video = None, 0
        threading.Thread(target=self._bucle, daemon=True).start()
        self._servidor_video(int(g('puerto_video')))

    def _cb_estado(self, m):
        try:
            self.estado = json.loads(m.data)
        except ValueError:
            pass

    def _publicar(self, est, pose):
        msg = PoseStamped()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.header.frame_id = f'dock{est}'
        msg.pose.position.x, msg.pose.position.y = pose.x, pose.y
        msg.pose.orientation.z, msg.pose.orientation.w = math.sin(pose.th / 2), math.cos(pose.th / 2)
        self.pub.publish(msg)

    def _bucle(self):
        while rclpy.ok():
            ok, img = self.cap.read()
            if not ok:
                time.sleep(0.1)
                continue
            if self.mapas is not None:
                img = cv2.remap(img, self.mapas[0], self.mapas[1], cv2.INTER_LINEAR)
            gris = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            for d in self.detector.detect(gris, estimate_tag_pose=True, camera_params=self.K, tag_size=self.tam):
                if d.tag_id not in self.ids or d.pose_t is None or d.pose_err > self.max_err:
                    continue
                r, t = np.asarray(d.pose_R), np.asarray(d.pose_t).reshape(3)
                yaw_tag = math.atan2(r[0, 2], r[2, 2])
                pose = pose_en_dock(float(t[0]), float(t[2]), yaw_tag, **self.geo)
                self._publicar(int(d.tag_id), pose)
                pts = d.corners.astype(int)
                cv2.polylines(img, [pts], True, (0, 200, 0), 2)
                cv2.putText(img, f'E{d.tag_id} dx {pose.x * 100:+.1f} dy {pose.y * 100:+.1f} cm '
                                 f'{math.degrees(pose.th):+.1f} deg', (10, self.alto - 15),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 200, 0), 2)
            self._superponer_y_grabar(img)
            ok, buf = cv2.imencode('.jpg', img, [cv2.IMWRITE_JPEG_QUALITY, 70])
            if ok:
                with self.jpeg_cond:
                    self.jpeg = buf.tobytes()
                    self.jpeg_cond.notify_all()

    def _superponer_y_grabar(self, img):
        e = self.estado
        crono = e.get('crono') or {}
        vuelta = int(crono.get('vuelta') or 0)
        t = float(crono.get('cronometro') or 0.0)
        cv2.putText(img, f'eq{e.get("equipo", 0):02d}  vuelta {vuelta}  {int(t // 60):02d}:{t % 60:04.1f}  '
                         f'{e.get("estado", "")}', (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        if not (self.grabar and e.get('en_carrera') and vuelta >= 1):
            if self.escritor is not None:
                self.escritor.release()
                self.escritor = None
            return
        if vuelta != self.vuelta_video or self.escritor is None:
            if self.escritor is not None:
                self.escritor.release()
            os.makedirs(self.dir_video, exist_ok=True)
            ruta = os.path.join(self.dir_video, f'lap{vuelta:02d}.mp4')
            self.escritor = cv2.VideoWriter(ruta, cv2.VideoWriter_fourcc(*'mp4v'), self.fps,
                                            (img.shape[1], img.shape[0]))
            self.vuelta_video = vuelta
        self.escritor.write(img)

    def _servidor_video(self, puerto):
        nodo = self

        class Manejador(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                if not self.path.startswith('/video'):
                    self.send_error(404)
                    return
                self.send_response(200)
                self.send_header('Content-Type', 'multipart/x-mixed-replace; boundary=frame')
                self.send_header('Access-Control-Allow-Origin', '*')
                self.end_headers()
                try:
                    while True:
                        with nodo.jpeg_cond:
                            nodo.jpeg_cond.wait(timeout=1.0)
                            jpg = nodo.jpeg
                        if jpg is None:
                            continue
                        self.wfile.write(b'--frame\r\nContent-Type: image/jpeg\r\n\r\n' + jpg + b'\r\n')
                except (BrokenPipeError, ConnectionResetError):
                    pass

        srv = ThreadingHTTPServer(('0.0.0.0', puerto), Manejador)
        threading.Thread(target=srv.serve_forever, daemon=True).start()


def main():
    rclpy.init()
    nodo = VisionTag()
    try:
        rclpy.spin(nodo)
    except KeyboardInterrupt:
        pass
    finally:
        if nodo.escritor is not None:
            nodo.escritor.release()
        nodo.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
