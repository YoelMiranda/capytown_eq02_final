import sys, time, json
sys.path.insert(0, '/root/eq02_libs_paho')
import paho.mqtt.client as mqtt
seg = float(sys.argv[1]) if len(sys.argv) > 1 else 3
c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id='claude_monitor')
c.on_message = lambda cl, u, m: print(time.strftime('%H:%M:%S'), m.topic, m.payload.decode()[:300], '(retain)' if m.retain else '', flush=True)
c.connect('172.32.1.130', 1883, 10)
c.subscribe('granprix/#')
c.loop_start(); time.sleep(seg); c.loop_stop()
