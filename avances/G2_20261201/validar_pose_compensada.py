import vision_real
import validar_pose_real

original = vision_real.medir_imagen
FACTOR = 0.81

def medir_compensada(*args, **kwargs):
    tags = original(*args, **kwargs)
    for tag in tags:
        pose = tag.get("pose")
        if pose is not None:
            for eje in ("x", "y", "z"):
                pose[eje] *= FACTOR
    return tags

vision_real.medir_imagen = medir_compensada
print("COMPENSACION EXPERIMENTAL:", FACTOR)
validar_pose_real.main()
