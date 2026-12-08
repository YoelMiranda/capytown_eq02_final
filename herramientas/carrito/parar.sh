#!/bin/bash
# detiene TODO el stack del carrito (launch y nodos)
pkill -INT -f "[r]os2 launch capytown"; sleep 4
pkill -f "[c]apytown_granprix/lib/capytown_granprix"; pkill -f "[r]os2 launch capytown"; sleep 2
pkill -9 -f "[c]apytown_granprix/lib/capytown_granprix"; pkill -9 -f "[r]os2 launch capytown"; sleep 1
pgrep -af "[c]apytown_granprix" | wc -l
