import cv2
from pyapriltags import Detector

detector = Detector(
    families="tag36h11",
    nthreads=2,
    quad_decimate=1.0,
    refine_edges=1
)

cam = cv2.VideoCapture(0)
cam.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
cam.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

try:
    while True:
        ok, frame = cam.read()

        if not ok:
            print("ERROR DE CAPTURA")
            break

        gray = cv2.cvtColor(
            frame, cv2.COLOR_BGR2GRAY
        )

        tags = detector.detect(gray)

        for tag in tags:
            puntos = tag.corners.astype(int)

            cv2.polylines(
                frame, [puntos], True,
                (0,255,0), 2
            )

            x,y = tag.center.astype(int)

            cv2.putText(
                frame, "ID: "+str(tag.tag_id),
                (x,y), cv2.FONT_HERSHEY_SIMPLEX,
                .7, (0,255,0), 2
            )

            print("TAG:",tag.tag_id,
                  "HAMMING:",tag.hamming,
                  flush=True)

        cv2.putText(
            frame, "Tags: "+str(len(tags)),
            (10,25), cv2.FONT_HERSHEY_SIMPLEX,
            .7, (0,255,0), 2
        )

        cv2.imshow("VISION G2",frame)

        if cv2.waitKey(1) & 255 in (27,113):
            break

finally:
    cam.release()
    cv2.destroyAllWindows()
