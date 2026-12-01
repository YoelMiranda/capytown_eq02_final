import math
from .reset_pose import componer, inversa, validar


class OdomCompensada:

    def iniciar(self, pose_map, odom, cd=1., ca=1.):
        validar(pose_map)
        validar(odom)

        if not all(
            math.isfinite(x) and .7 <= x <= 1.3
            for x in (cd, ca)
        ):
            raise ValueError("Escalas invalidas")

        self.pose = tuple(pose_map)
        self.anterior = tuple(odom)
        self.cd = cd
        self.ca = ca

    def actualizar(self, odom):
        validar(odom)

        dx, dy, dth = componer(
            inversa(self.anterior), odom
        )

        incremento = (
            dx * self.cd,
            dy * self.cd,
            dth * self.ca
        )

        self.pose = componer(
            self.pose, incremento
        )

        self.anterior = tuple(odom)

        return self.pose
