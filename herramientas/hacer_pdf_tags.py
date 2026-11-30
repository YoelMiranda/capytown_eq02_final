"""Arma docs/tags/tags_granprix_A4.pdf: AprilTag 36h11 IDs 1-4 con cuadro negro de 60 mm, a tamaño real."""
import sys
import cv2
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

salida = sys.argv[1] if len(sys.argv) > 1 else "docs/tags/tags_granprix_A4.pdf"
dic = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_APRILTAG_36h11)
NOMBRE = {1: 'E1 · Largada', 2: 'E2 · Pit 1', 3: 'E3 · Pit 2', 4: 'E4 · Meta'}
c = canvas.Canvas(salida, pagesize=A4)
W, H = A4
celda = 60 * mm / 8                         # el cuadro negro (8 celdas) mide 60 mm
lado = 12 * celda                           # 90 mm con el borde blanco
pos = [(W / 2 - lado - 8 * mm, H - 40 * mm - lado), (W / 2 + 8 * mm, H - 40 * mm - lado),
       (W / 2 - lado - 8 * mm, H - 75 * mm - 2 * lado), (W / 2 + 8 * mm, H - 75 * mm - 2 * lado)]
c.setFont('Helvetica-Bold', 14)
c.drawCentredString(W / 2, H - 18 * mm, 'GranPrix · AprilTag 36h11 · IDs 1 a 4 · cuadro negro de 60 mm')
c.setFont('Helvetica', 9)
c.drawCentredString(W / 2, H - 25 * mm, 'Imprimir al 100 % (sin «ajustar a la página») y verificar con regla que el cuadro negro mida 60 mm.')
for i, (x0, y0) in zip((1, 2, 3, 4), pos):
    m = cv2.aruco.generateImageMarker(dic, i, 8)          # 8x8 celdas incluyendo el borde negro
    c.setStrokeGray(0.6); c.setLineWidth(0.3); c.setDash(2, 2)
    c.rect(x0, y0, lado, lado)                             # línea de corte (borde blanco de 2 celdas)
    c.setDash()
    c.setFillGray(0)
    for r in range(8):
        for k in range(8):
            if m[r, k] < 128:
                c.rect(x0 + (k + 2) * celda, y0 + lado - (r + 3) * celda, celda, celda, stroke=0, fill=1)
    c.setFont('Helvetica-Bold', 11)
    c.drawCentredString(x0 + lado / 2, y0 - 6 * mm, f'ID {i} · {NOMBRE[i]}')
c.setFont('Helvetica', 8.5)
c.drawCentredString(W / 2, 22 * mm, 'Pegar en el borde de la zona, de frente al carrito al llegar, centrado con la cruz del dock y a la altura de la cámara.')
c.drawCentredString(W / 2, 17 * mm, 'Cortar por la línea punteada: el borde blanco es parte del tag y no se recorta.')
c.save()
