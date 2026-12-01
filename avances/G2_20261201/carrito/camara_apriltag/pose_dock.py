import math


def pose_dock(pose, camara_x, camara_y, z_objetivo=0.28):
    """Hipotesis planar: camara horizontal y mirando hacia delante.
    Validar montaje y signos con el robot antes de moverlo.
    """
    x,z,dth = pose['x'],pose['z'],math.radians(pose['dth'])
    if not all(math.isfinite(a) for a in (x,z,dth,camara_x,camara_y,z_objetivo)) or z <= 0 or z_objetivo <= 0:
        raise ValueError('Medicion invalida')
    c,s = math.cos(dth),math.sin(dth)
    a,b = z+camara_x, -x+camara_y
    return z_objetivo+camara_x-(c*a-s*b), camara_y-(s*a+c*b), dth
