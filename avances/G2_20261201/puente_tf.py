import math
from geometry_msgs.msg import TransformStamped
from tf2_ros import TransformBroadcaster


class PuenteTF:

    def __init__(self, nodo):
        self.nodo = nodo
        self.broadcaster = TransformBroadcaster(nodo)
        self.map_odom = None

    def resetear(self, transformacion):
        if len(transformacion) != 3:
            return False

        if not all(math.isfinite(x) for x in transformacion):
            return False

        self.map_odom = tuple(transformacion)
        self.publicar()
        return True

    def publicar(self):
        if self.map_odom is None:
            return

        x, y, theta = self.map_odom

        tf = TransformStamped()
        tf.header.stamp = self.nodo.get_clock().now().to_msg()
        tf.header.frame_id = "map"
        tf.child_frame_id = "odom_frame"

        tf.transform.translation.x = float(x)
        tf.transform.translation.y = float(y)
        tf.transform.translation.z = 0.0

        tf.transform.rotation.x = 0.0
        tf.transform.rotation.y = 0.0
        tf.transform.rotation.z = math.sin(theta / 2)
        tf.transform.rotation.w = math.cos(theta / 2)

        self.broadcaster.sendTransform(tf)
