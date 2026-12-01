DOCKS = {1:(.4,.4),2:(2.4,.4),3:(2.4,2.4),4:(.4,2.4)}


def siguiente_estacion(actual):
    if actual not in DOCKS:
        raise ValueError('Estacion invalida')
    return actual % 4 + 1
