import time
from pymycobot.mycobot import MyCobot
mc = MyCobot('/dev/ttyUSB0', 1000000); time.sleep(1)
input('SOSTEN EL BRAZO y presiona Enter para liberarlo...')
mc.release_all_servos()
input('Pinza hacia abajo rodeando el cubo en la cuna, quieto, y Enter...')
time.sleep(0.3); print('CUNA', mc.get_coords())
input('Sigue sosteniendo y presiona Enter para dar fuerza...')
mc.power_on()
