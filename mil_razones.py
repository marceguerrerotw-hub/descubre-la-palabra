import json, time, socket, secrets, threading, webbrowser, unicodedata, ipaddress, re, subprocess
import qrcode
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse
R=[('Letras ocultas','S _ N _ D _ D','Dios restaura distintas áreas de nuestra vida.','SANIDAD','Dios nos sana'),('Anagrama','V O P R I S Ó I N','Ordená las letras: Dios conoce nuestras necesidades.','PROVISIÓN','Génesis 22:7-8'),('Adivinanza','¿Qué regalo no puede dar el mundo?','Jesús nos lo dejó en la mente y el corazón.','PAZ','Juan 14:27'),('Palabra secreta','P R _ S _ N C _ A','El Señor está allí.','PRESENCIA','Ezequiel 48:35'),('Completá la frase','Tú eres el Dios que me ___','Agar reconoció que no era invisible.','VE','Génesis 16:13'),('Ronda doble','M _ S _ R _ C _ R D _ A','Para siempre es su…','MISERICORDIA','Salmos 100:5')]
urls=[]
lock=threading.RLock(); players={}; stage=-1; started=0; revealed=False; key=secrets.token_urlsafe(16)
def norm(s): return ''.join(c for c in unicodedata.normalize('NFD',s.upper()) if c.isalnum() and not unicodedata.combining(c))
def state(pid):
 with lock:
  rem=max(0,25-(time.monotonic()-started)) if 0<=stage<len(R) else 0
  q=R[stage] if 0<=stage<len(R) else None
  return dict(urls=urls,stage=stage,total=len(R),remaining=round(rem,1),revealed=revealed,question=q[:3] if q else None,answer=q[3:] if q and revealed else None,players=sorted([dict(name=p['name'],score=p['score']) for p in players.values()],key=lambda x:-x['score']),submitted=stage in players.get(pid,{}).get('answers',{}),feedback=players.get(pid,{}).get('answers',{}).get(stage),count=sum(stage in p['answers'] for p in players.values()))
HTML='''<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Mil Razones</title><style>*{box-sizing:border-box}body{font:20px system-ui;background:#15142b;color:#fff;margin:0;text-align:center}main{max-width:1000px;margin:auto;padding:24px}h1{font-size:clamp(36px,8vw,80px);margin:10px;color:#ffd36e}h2{color:#a9e9dc}button,input{font:inherit;border:0;border-radius:14px;padding:14px;margin:6px;max-width:94%}button{background:#ffd36e;color:#15142b;font-weight:bold;cursor:pointer}button:disabled{opacity:.4}input{color:#15142b;width:340px}#prompt{font-size:clamp(29px,6vw,65px);font-weight:800;margin:24px 0;overflow-wrap:anywhere}#clock{font-size:42px;color:#ffd36e}#rank{margin:16px auto;max-width:500px;text-align:left}li{padding:8px 12px;margin:5px;background:#292744;border-radius:10px}small{color:#c4c0df}#feedback{color:#a9e9dc;font-weight:bold}#bar{height:8px;background:#ffd36e;transition:width .3s}a{color:#a9e9dc}</style><main><small>YOUTH UP • DESAFÍO EN VIVO</small><h1>MIL RAZONES</h1><div id="join" hidden><input id="name" maxlength="25" placeholder="Tu nombre o apodo"><button onclick="join()">Entrar al juego</button></div><div id="game" hidden><h2 id="title"></h2><div id="clock"></div><div id="bar"></div><div id="prompt"></div><p id="hint"></p><form id="form" hidden><input id="answer" autocomplete="off" placeholder="Escribí tu respuesta"><button>Enviar</button></form><p id="feedback"></p><p id="info"></p><div id="access" hidden><h2>Escaneá para jugar</h2><select id="network" style="font:inherit;max-width:95%;padding:8px" onchange="showQR()"></select><p><img id="qr" width="250" height="250" alt="QR para ingresar"></p><p id="link"></p><button onclick="copyLink()">Copiar enlace</button><small style="display:block">Todos en la misma red Wi-Fi. Si no conecta, probá otra dirección del selector.</small></div><div id="controls" hidden><button onclick="action('next')" id="next">Iniciar ronda</button><button onclick="action('reveal')" id="reveal">Mostrar respuesta</button></div><ol id="rank"></ol></div></main><script>const host=new URLSearchParams(location.search).get('host');let pid=sessionStorage.getItem('milpid')||'',last=-99,s;const $=x=>document.getElementById(x);async function api(path,data){let r=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});return r.json()}async function join(){let n=$('name').value.trim();if(!n)return;let r=await api('/join',{name:n});if(r.error){alert(r.error);return}pid=r.pid;sessionStorage.setItem('milpid',pid);refresh()}async function action(a){await api('/host',{key:host,action:a});refresh()}$('form').onsubmit=async e=>{e.preventDefault();let a=$('answer').value.trim();if(a){await api('/answer',{pid,answer:a});refresh()}};function showQR(){let u=$("network").value;$("qr").src="/qr?url="+encodeURIComponent(u);$("link").textContent=u}function copyLink(){let t=document.createElement("textarea");t.value=$("network").value;document.body.append(t);t.select();document.execCommand("copy");t.remove()}async function refresh(){try{s=await (await fetch('/state?pid='+encodeURIComponent(pid))).json();if(!host&&!pid){$('join').hidden=false;return}$('join').hidden=true;$('game').hidden=false;$('controls').hidden=!host;$('access').hidden=!host||s.stage>=0;if(host&&s.stage<0&&!$('network').options.length){for(let u of s.urls){let o=document.createElement('option');o.value=u;o.textContent=u;$('network').append(o)}if(s.urls.length)showQR()}let active=s.stage>=0&&s.stage<s.total;let changed=last!==s.stage;if(changed){$('answer').value='';last=s.stage}$('title').textContent=active?'RONDA '+(s.stage+1)+' / '+s.total+' · '+s.question[0]:s.stage<0?'¡Preparados para jugar!':'🏆 RESULTADOS FINALES';$('prompt').textContent=active?s.question[1]:s.stage<0?'Esperando participantes':s.players.length?'Ganador: '+s.players.filter(p=>p.score===s.players[0].score).map(p=>p.name).join(' y '):'Fin del juego';$('hint').textContent=active?s.question[2]:'';$('clock').textContent=active&&!s.revealed?Math.ceil(s.remaining)+' s':'';$('bar').style.width=active&&!s.revealed?(s.remaining*4)+'%':'0%';$('form').hidden=!!host||!active||s.revealed||s.remaining<=0||s.submitted;$('feedback').textContent=active&&s.revealed?'Respuesta: '+s.answer[0]+' · '+s.answer[1]:active&&s.submitted?'Respuesta recibida':active&&s.remaining<=0?'Tiempo terminado':'';$('info').textContent=s.stage<0?s.players.length+' participantes · '+(host?'Escaneen el código QR':'Esperá que el anfitrión inicie'):active?s.count+' respuestas de '+s.players.length:'';$('next').disabled=active&&!s.revealed;$('next').hidden=s.stage>=s.total;$('next').textContent=s.stage<0?'Iniciar juego':s.stage===s.total-1?'Ver ganador':'Siguiente ronda';$('reveal').disabled=!active||s.revealed;$('rank').replaceChildren();if(!active||s.revealed){for(let p of s.players){let li=document.createElement('li');li.textContent=p.name+' — '+p.score+' pts';$('rank').append(li)}}}catch(e){$('info').textContent='Reconectando…'}}setInterval(refresh,500);refresh();</script>'''
class H(BaseHTTPRequestHandler):
 def log_message(self,*a): pass
 def send(self,obj,html=False):
  b=(obj if html else json.dumps(obj,ensure_ascii=False)).encode();self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8' if html else 'application/json; charset=utf-8');self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(b)
 def do_GET(self):
  from urllib.parse import parse_qs
  u=urlparse(self.path)
  if u.path=='/qr':
   target=parse_qs(u.query).get('url',[''])[0]
   if target not in urls: self.send_error(404);return
   qr=qrcode.QRCode(border=4);qr.add_data(target);qr.make(fit=True);m=qr.get_matrix();n=len(m)
   path=''.join(f'M{x} {y}h1v1h-1z' for y,row in enumerate(m) for x,v in enumerate(row) if v)
   b=f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {n} {n}" shape-rendering="crispEdges"><rect width="100%" height="100%" fill="white"/><path d="{path}" fill="black"/></svg>'.encode()
   self.send_response(200);self.send_header('Content-Type','image/svg+xml');self.end_headers();self.wfile.write(b);return
  if u.path=='/state':self.send(state(parse_qs(u.query).get('pid',[''])[0]))
  else:self.send(HTML,True)
 def do_POST(self):
  global stage,started,revealed
  try:d=json.loads(self.rfile.read(min(int(self.headers.get('Content-Length',0)),8192)))
  except Exception:return self.send({'error':'Datos inválidos'})
  with lock:
   if self.path=='/join':
    if stage>=0:return self.send({'error':'La partida ya empezó'})
    n=str(d.get('name','')).strip()[:25]
    if not n or any(p['name'].casefold()==n.casefold() for p in players.values()):return self.send({'error':'Elegí otro nombre'})
    pid=secrets.token_urlsafe(16);players[pid]=dict(name=n,score=0,answers={});return self.send({'pid':pid})
   if self.path=='/host' and d.get('key')==key:
    if d.get('action')=='next' and (stage==-1 or revealed) and stage<len(R):stage+=1;started=time.monotonic();revealed=False
    elif d.get('action')=='reveal' and 0<=stage<len(R):revealed=True
   if self.path=='/answer' and d.get('pid') in players and 0<=stage<len(R) and not revealed:
    p=players[d['pid']];elapsed=time.monotonic()-started
    if stage not in p['answers'] and elapsed<25:
     correct=norm(str(d.get('answer','')))==norm(R[stage][3]);pts=round(100+100*(1-elapsed/25))*(2 if stage==5 else 1) if correct else 0;p['score']+=pts;p['answers'][stage]=pts
   self.send({'ok':True})
if __name__=='__main__':
 ips=[]
 def add(ip):
  try:
   a=ipaddress.ip_address(ip)
   if a.version==4 and not (a.is_loopback or a.is_link_local or a.is_unspecified) and ip not in ips:ips.append(ip)
  except ValueError:pass
 try:
  with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as s:s.connect(('192.0.2.1',80));add(s.getsockname()[0])
 except OSError:pass
 try:
  for i in socket.gethostbyname_ex(socket.gethostname())[2]:add(i)
 except OSError:pass
 try:
  out=subprocess.check_output(['ipconfig'],errors='replace')
  for line in out.splitlines():
   if 'IPv4' in line:
    for i in re.findall(r'\b(?:\d{1,3}\.){3}\d{1,3}\b',line):add(i)
 except OSError:pass
 urls=[f'http://{i}:8765' for i in ips]
 server=ThreadingHTTPServer(('0.0.0.0',8765),H)
 print('MIL RAZONES\nCelulares (misma red Wi-Fi):\n'+'\n'.join(urls)+'\nNo cierres esta ventana durante el juego.',flush=True)
 webbrowser.open('http://127.0.0.1:8765/?host='+key);server.serve_forever()
