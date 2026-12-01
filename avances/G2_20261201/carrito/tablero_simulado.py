"""Genera un tablero HTML autocontenido para reproducir resultados simulados."""
import json
from pathlib import Path


def generar_tablero(c,t,sensores,carpeta):
    datos = dict(fin=t,estado=c.estado,vueltas=c.vueltas,pits=c.pits,
                 muestras=[list(s) for s in sensores[::5]] + ([list(sensores[-1])] if (len(sensores)-1)%5 else []))
    html = '''<!doctype html><html lang="es"><meta charset="utf-8"><title>GranPrix | simulación</title>
<style>body{font:16px system-ui;background:#101820;color:#e6eef5;max-width:1000px;margin:32px auto;padding:16px}h1{margin-bottom:4px}p{color:#a6bbca}button,input{font:inherit;margin:5px;padding:8px}button{background:#253d50;color:white;border:1px solid #52738a;border-radius:5px}#stop{background:#a6242e}svg{width:min(100%,430px);background:#182a38;border:1px solid #567086}table{border-collapse:collapse;width:100%}td,th{padding:8px;border-bottom:1px solid #496174;text-align:left}.grid{display:flex;gap:24px;flex-wrap:wrap}.metric{font-size:22px;font-weight:bold}.warn{color:#f6bf65}</style>
<h1>GranPrix · reproducción simulada</h1><p class="warn">No controla el robot, no es el tablero oficial ni evidencia de carrera real.</p>
<button id="play">Reproducir</button><button id="stop">Detener reproducción</button><button id="reset">Reiniciar reproducción</button><input id="seek" type="range" min="0" value="0" step="1">
<div class="grid"><svg viewBox="0 0 300 300"><rect x="10" y="10" width="280" height="280" fill="none" stroke="#7892a4" stroke-dasharray="5 5"/><rect x="50" y="50" width="200" height="200" fill="none" stroke="#7892a4"/><g fill="#d4e3ec" font-size="12"><text x="35" y="270">E1</text><text x="245" y="270">E2</text><text x="245" y="42">E3</text><text x="35" y="42">E4</text></g><circle id="robot" cx="50" cy="250" r="7" fill="#7bd7bb"/></svg>
<section><div class="metric" id="clock"></div><p id="state"></p><p id="scales"></p><p id="piece"></p><p id="motion"></p><p id="laps"></p></section></div>
<h2>Pits completados en reproducción</h2><table><thead><tr><th>Vuelta</th><th>Estación</th><th>Tiempo (s)</th><th>Reintentos</th><th>Error antes/después (cm)</th></tr></thead><tbody id="pits"></tbody></table>
<script>const data=__DATA__;const $=s=>document.getElementById(s);let i=0,timer=null;const muestras=data.muestras;$("seek").max=muestras.length-1;
function stop(){if(timer!==null){clearInterval(timer);timer=null}}
function render(){const s=muestras[i],t=s[0];$("seek").value=i;$("robot").setAttribute("cx",10+100*s[4]);$("robot").setAttribute("cy",290-100*s[5]);$("clock").textContent=t.toFixed(1)+" s simulados";$("state").textContent="Estado: "+s[9];const ps=data.pits.filter(p=>p.llegada+p.tiempo<=t),p=ps.at(-1);$("scales").textContent="cd / ca: "+(p?p.cd.toFixed(4)+" / "+p.ca.toFixed(4):"1 / 1");$("piece").textContent="Pieza: "+(p?.pieza??"vacío");$("motion").textContent="v: "+s[7].toFixed(2)+" m/s · ω: "+s[8].toFixed(2)+" rad/s";$("laps").textContent="Pits: "+ps.length+"/16";$("pits").innerHTML=ps.map(p=>`<tr><td>${p.vuelta}</td><td>E${p.estacion}</td><td>${p.tiempo.toFixed(2)}</td><td>${p.reintentos}</td><td>${(100*Math.hypot(...p.antes.slice(0,2))).toFixed(2)} / ${(100*Math.hypot(...p.despues.slice(0,2))).toFixed(2)}</td></tr>`).join("");}
$("play").onclick=()=>{stop();timer=setInterval(()=>{if(i>=muestras.length-1){stop();return}i++;render()},80)};$("stop").onclick=stop;$("reset").onclick=()=>{stop();i=0;render()};$("seek").oninput=e=>{stop();i=+e.target.value;render()};render();</script></html>'''
    Path(carpeta,'tablero_simulado.html').write_text(html.replace('__DATA__',json.dumps(datos)),encoding='utf-8')
