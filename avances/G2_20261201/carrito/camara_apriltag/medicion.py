from estacion.herramientas.herramienta_apriltag import detectar_en


def medir_tag(detector, imagen, parametros, id_esperado):
    detecciones = detectar_en(detector, imagen, parametros, 0.06)
    for tag in detecciones:
        if tag['id'] == id_esperado and tag['pose'] is not None:
            return tag['pose']
    return None


def medir_pose_dock(detector, imagen, parametros, id_esperado, *, camara_x, camara_y, z_objetivo):
    """Adaptador de imagen a pose plana. Requiere calibración real de cámara/dock."""
    from .pose_dock import pose_dock
    p = medir_tag(detector, imagen, parametros, id_esperado)
    if p is None:
        return None
    return pose_dock(p, camara_x, camara_y, z_objetivo)
