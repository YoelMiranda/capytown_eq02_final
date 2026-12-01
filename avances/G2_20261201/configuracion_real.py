import hashlib,json,math
from pathlib import Path

CAMPOS=('pose_6cm_28cm_y_signos','montaje_y_cuna_medidos','parada_fisica_y_watchdog_del_driver','tramos_y_giros','acople_fisico','jetcobot_y_red','video_y_rosbag')
def huella(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def cargar(ruta,equipo,tamano):
    d=json.loads(Path(ruta).read_text())
    if type(equipo) is not int or not 1<=equipo<=10 or d.get('equipo')!=equipo:raise ValueError('Equipo no verificado')
    if tamano!=.06 or d.get('tamano_tag_m')!=.06:raise ValueError('Tag oficial debe medir 6 cm')
    for k in ('camara_x_m','camara_y_m'):
        x=d.get(k)
        if type(x) not in (float,int) or not math.isfinite(x) or abs(x)>.20:raise ValueError('Montaje de camara no medido: '+k)
    if d.get('calibracion_camara_sha256')!=huella('calibracion_camara.json') or d.get('calibracion_motores_sha256')!=huella('calibracion_roscar5.json'):raise ValueError('Calibraciones no certificadas o cambiadas')
    faltan=[k for k in CAMPOS if d.get('verificaciones',{}).get(k) is not True]
    if faltan:raise ValueError('Pendientes fisicos: '+', '.join(faltan))
    return d
