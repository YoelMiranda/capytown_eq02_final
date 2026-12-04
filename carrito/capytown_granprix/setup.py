from glob import glob

from setuptools import find_packages, setup

paquete = 'capytown_granprix'
nodos = ['piloto', 'vision_tag', 'vigilante', 'puente', 'grabador', 'carrito_simulado', 'odom_corrector', 'cuadrado_tag']

setup(
    name=paquete,
    version='1.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + paquete]),
        ('share/' + paquete, ['package.xml']),
        ('share/' + paquete + '/launch', glob('launch/*.py')),
        ('share/' + paquete + '/config', glob('config/*.yaml')),
        ('share/' + paquete + '/web', glob(paquete + '/web/*.html')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Yoel Miranda',
    description='Carrito del equipo 02 para el GranPrix Delivery Semiautónomo',
    license='MIT',
    tests_require=['pytest'],
    entry_points={'console_scripts': [f'{n} = {paquete}.nodos.{n}:main' for n in nodos]},
)
