import os, json, time, socket, secrets, threading, webbrowser, unicodedata, ipaddress, re, subprocess
import qrcode
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse
POOL=[('Letras ocultas','S _ N _ D _ D','Dios restaura distintas áreas de nuestra vida.','SANIDAD','Éxodo 15:26','Yo soy Jehová tu sanador.'),
 ('Anagrama','V O P R I S Ó I N','Ordená las letras: Dios conoce nuestras necesidades.','PROVISIÓN','Génesis 22:8','Dios se proveerá de cordero para el holocausto, hijo mío.'),
 ('Adivinanza','¿Qué regalo no puede dar el mundo?','Jesús nos lo dejó en la mente y el corazón.','PAZ','Juan 14:27','La paz os dejo, mi paz os doy; yo no os la doy como el mundo la da.'),
 ('Palabra secreta','P R _ S _ N C _ A','El Señor está allí.','PRESENCIA','Ezequiel 48:35','Y el nombre de la ciudad desde aquel día será Jehová-sama.'),
 ('Completá la frase','Tú eres el Dios que me…','Agar reconoció que no era invisible.','VE','Génesis 16:13','Tú eres Dios que ve; porque dijo: ¿No he visto también aquí al que me ve?'),
 ('Letras ocultas','P _ S T _ R','Nada me faltará.','PASTOR','Salmos 23:1','Jehová es mi pastor; nada me faltará.'),
 ('Adivinanza','Firme, no se mueve y sobre ella se construye.','Castillo mío y mi libertador.','ROCA','Salmos 18:2','Jehová, roca mía y castillo mío, y mi libertador.'),
 ('Completá la frase','Dios es…','El que no lo vive, no conoce a Dios.','AMOR','1 Juan 4:8','El que no ama, no ha conocido a Dios; porque Dios es amor.'),
 ('Anagrama','D N A E R B A','Ordená las letras: Moisés levantó un altar y lo llamó «el Señor es mi…».','BANDERA','Éxodo 17:15','Y Moisés edificó un altar, y llamó su nombre Jehová-nisi.'),
 ('Palabra secreta','J _ S T _ C _ A','Así lo llamarán: «Jehová, … nuestra».','JUSTICIA','Jeremías 23:6','Y este será su nombre con el cual le llamarán: Jehová, justicia nuestra.'),
 ('Adivinanza','Cuando llega, la oscuridad se va.','Jehová es mi … y mi salvación.','LUZ','Salmos 27:1','Jehová es mi luz y mi salvación; ¿de quién temeré?'),
 ('Letras ocultas','R _ F _ G _ O','Nuestro amparo y fortaleza en la tormenta.','REFUGIO','Salmos 46:1','Dios es nuestro amparo y fortaleza, nuestro pronto auxilio en las tribulaciones.'),
 ('Anagrama','L E I F','Ordená las letras: Dios siempre cumple lo que promete.','FIEL','1 Corintios 1:9','Fiel es Dios, por el cual fuisteis llamados a la comunión con su Hijo Jesucristo nuestro Señor.'),
 ('Completá la frase','Yo Jehová que os…','Dios aparta a su pueblo para Él.','SANTIFICO','Levítico 20:8','Guardad mis estatutos, y ponedlos por obra. Yo Jehová que os santifico.'),
 ('Palabra secreta','E T _ R N _','No tiene principio ni fin.','ETERNO','Isaías 40:28','¿No has sabido, no has oído que el Dios eterno es Jehová, el cual creó los confines de la tierra?')]
FINAL=('Ronda doble','M _ S _ R _ C _ R D _ A','Para siempre es su…','MISERICORDIA','Salmos 100:5','Porque Jehová es bueno; para siempre es su misericordia, y su verdad por todas las generaciones.')
OPCIONES={n:-(-n*(25+10)//60) for n in (6,12,16)}  # preguntas: minutos máximos (25 s para responder + 10 s de resultados por ronda)
def armar(n):return POOL[:n-1]+[FINAL]
R=armar(6)
urls=[]
try:
 with open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'logo.png'),'rb') as f:LOGO=f.read()
except OSError:LOGO=b''
PAUSA=10  # segundos mostrando respuesta y puntajes antes de pasar sola a la ronda siguiente
lock=threading.RLock(); players={}; stage=-1; started=0; revealed=False; revealed_at=0; key=os.environ.get('HOST_KEY') or secrets.token_urlsafe(16)
PORT=int(os.environ.get('PORT','8765'))
PUBLIC_URL=(os.environ.get('PUBLIC_URL') or ('https://'+os.environ['RAILWAY_PUBLIC_DOMAIN'] if os.environ.get('RAILWAY_PUBLIC_DOMAIN') else '')).rstrip('/')
def norm(s): return ''.join(c for c in unicodedata.normalize('NFD',s.upper()) if c.isalnum() and not unicodedata.combining(c))
def tick():
 global revealed,revealed_at,stage,started
 with lock:
  now=time.monotonic()
  if 0<=stage<len(R) and not revealed:
   el=now-started
   todos=players and all(stage in p['texts'] for p in players.values())
   if el>=25 or (todos and el-max(p['texts'][stage][1] for p in players.values())>=3):revealed=True;revealed_at=now
  elif 0<=stage<len(R) and revealed and now-revealed_at>=PAUSA:
   stage+=1;started=now;revealed=False
def state(pid,host=False):
 tick()
 with lock:
  rem=max(0,25-(time.monotonic()-started)) if 0<=stage<len(R) else 0
  q=R[stage] if 0<=stage<len(R) else None
  return dict(urls=urls,stage=stage,total=len(R),options=OPCIONES,remaining=round(rem,1),revealed=revealed,question=q[:3] if q else None,slots=len(norm(q[3])) if q else 0,next_in=max(0,round(PAUSA-(time.monotonic()-revealed_at),1)) if q and revealed else None,answer=q[3:] if q and revealed else None,players=sorted([dict(name=p['name'],score=p['score']) for p in players.values()],key=lambda x:-x['score']),submitted=stage in players.get(pid,{}).get('answers',{}),feedback=players.get(pid,{}).get('answers',{}).get(stage),count=sum(stage in p['answers'] for p in players.values()),me=players.get(pid,{}).get('name'),responses=sorted([dict(name=p['name'],answer=p['texts'][stage][0],ok=p['answers'][stage]>0,pts=p['answers'][stage],t=p['texts'][stage][1]) for p in players.values() if stage in p['texts']],key=lambda r:r['t']) if host and 0<=stage<len(R) else None)
HTML=r'''<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Mil Razones</title>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Lexend:wght@400;600;800&display=swap" media="print" onload="this.media='all'">
<style>
:root{--bg:#1a1442;--panel:#241c55;--dim:#2b2363;--line:#4a3f94;--dash:#6b5fc4;--gold:#ffcf5a;--gold2:#b8892a;--mint:#8ff0d6;--mint2:#3fae94;--coral:#ff8a6b;--soft:#c9c2f0;--text:#e9e5ff}
*{box-sizing:border-box;min-width:0}
[hidden]{display:none!important}
html,body{height:100%;margin:0}
body{background:var(--bg);color:#fff;font-family:Lexend,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
main{height:100vh;height:100dvh;display:flex;flex-direction:column;gap:clamp(8px,2vh,20px);padding:clamp(12px,2.6vh,32px) clamp(14px,3.6vw,48px);overflow-y:auto}
header{display:flex;align-items:center;justify-content:space-between;gap:12px 24px;flex-wrap:wrap}
.brand{display:flex;align-items:center;gap:clamp(10px,1.6vw,18px)}
#logo{height:clamp(26px,6vh,48px);width:auto}
.sep{width:1px;height:clamp(20px,4vh,32px);background:var(--line)}
.name{font-weight:800;font-size:clamp(18px,3.6vh,30px);color:var(--gold);letter-spacing:-.02em;white-space:nowrap}
.tag{font-size:clamp(12px,1.9vh,15px);color:var(--soft);white-space:nowrap}
.rounds{display:flex;align-items:center;gap:6px;max-width:100%;color:var(--soft);font-size:clamp(13px,2vh,16px);white-space:nowrap}
.rounds i{flex:0 1 clamp(14px,2.4vw,34px);min-width:5px;height:8px;border-radius:4px;background:var(--dim)}
.rounds i.done{background:var(--mint)}
.rounds i.now{background:var(--gold)}
.rounds span{margin-left:6px;flex:none}
.stage{flex:1;min-height:0;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:clamp(10px,2.4vh,26px);text-align:center}
.col{display:flex;flex-direction:column;align-items:center;gap:clamp(8px,1.8vh,18px);width:100%}
h2{margin:0;font-size:clamp(24px,5vh,46px);line-height:1.08;letter-spacing:-.02em;font-weight:800;text-wrap:balance}
p{margin:0}
.soft{color:var(--soft);font-size:clamp(15px,2.4vh,19px)}
.gold{color:var(--gold)}
.row{display:flex;align-items:center;justify-content:center;gap:clamp(14px,2.4vw,28px)}
.pill{background:var(--dim);color:var(--mint);font-weight:600;font-size:clamp(14px,2.6vh,30px);padding:.45em 1.1em;border-radius:999px}
.ring{position:relative;width:clamp(54px,13vh,150px);aspect-ratio:1}
.ring svg{position:absolute;inset:0;width:100%;height:100%;transform:rotate(-90deg)}
.ring circle{fill:none;stroke-width:9}
.ring .track{stroke:var(--dim)}
#arc{stroke:var(--gold);stroke-linecap:round;transition:stroke-dashoffset .5s linear}
.ring.low #arc{stroke:var(--coral)}
.ring b{position:absolute;inset:0;display:grid;place-items:center;font-size:clamp(18px,4.4vh,52px);font-weight:800}
.tiles{--t:min(13vh,calc((100vw - 48px) / var(--n,9) - 8px),150px);display:flex;gap:clamp(3px,.9vw,12px);justify-content:center}
.tiles span{width:var(--t);height:calc(var(--t) * 1.16);border-radius:calc(var(--t) * .17);display:flex;align-items:center;justify-content:center;font-weight:800;font-size:calc(var(--t) * .62);background:var(--gold);color:var(--bg);box-shadow:0 calc(var(--t) * .06) 0 var(--gold2)}
.tiles span.gap{background:transparent;border:3px dashed var(--dash);box-shadow:none}
.tiles span.fill{background:var(--mint);box-shadow:0 calc(var(--t) * .06) 0 var(--mint2)}
#ptext{font-size:clamp(24px,6.5vh,90px);font-weight:800;line-height:1.1;max-width:22ch;text-wrap:balance;overflow-wrap:anywhere}
#hint{font-size:clamp(17px,3.6vh,44px);color:var(--text);max-width:40ch;text-wrap:balance}
#ans{display:flex;flex-direction:column;gap:2px}
#ansWord{font-size:clamp(26px,5.4vh,70px);font-weight:800;color:var(--mint)}
#ansVerse{font-size:clamp(17px,3.4vh,40px);color:var(--text);max-width:46ch;margin:0 auto;text-wrap:balance;line-height:1.3}
#ansVerse:not(:empty)::before{content:'«'}
#ansVerse:not(:empty)::after{content:'»'}
body:not(.host) #ansVerse{font-size:clamp(15px,2.3vh,19px)}
[data-view=reveal] #hint{display:none}
body:not(.host)[data-view=reveal] #cat,body:not(.host) #rank li.more{display:none}
#ansRef{font-size:clamp(16px,2.8vh,32px);color:var(--soft)}
form{display:flex;flex-direction:column;gap:12px;width:min(440px,100%)}
label{font-size:15px;color:var(--soft);text-align:left}
input,select{font:inherit;font-size:20px;padding:14px 16px;border-radius:14px;border:2px solid var(--line);background:var(--panel);color:#fff;width:100%}
input:focus,select:focus{outline:none;border-color:var(--gold)}
#answer{text-transform:uppercase}
button{font:inherit;font-size:clamp(16px,2.6vh,20px);font-weight:800;border:0;border-radius:14px;padding:.8em 1.2em;background:var(--gold);color:var(--bg);box-shadow:0 5px 0 var(--gold2);cursor:pointer;min-height:48px}
button:active{transform:translateY(3px);box-shadow:0 2px 0 var(--gold2)}
button:disabled{opacity:.4;cursor:default;transform:none}
button.ghost{background:transparent;color:#fff;border:2px solid var(--line);box-shadow:none;font-weight:600}
.err{color:var(--coral);font-weight:600;min-height:1.2em}
#status{color:var(--mint);font-weight:600;font-size:clamp(16px,2.8vh,22px)}
#result{border-radius:22px;padding:clamp(14px,2.6vh,26px) 24px;background:var(--panel);width:min(440px,100%);display:flex;flex-direction:column;gap:2px}
#result.ok{background:var(--mint);color:var(--bg)}
#resTitle{font-size:clamp(26px,5vh,38px);font-weight:800;letter-spacing:-.02em}
#resPts{font-size:clamp(16px,2.6vh,20px);font-weight:600}
.lobby{display:flex;align-items:center;justify-content:center;gap:clamp(20px,5vw,64px);flex-wrap:wrap;width:100%}
.qr{background:#fff;border-radius:22px;padding:12px;line-height:0}
#qr{width:min(44vh,38vw,340px);height:auto;aspect-ratio:1}
.lobby .col{width:auto;max-width:560px;align-items:flex-start;text-align:left}
#url{font-size:clamp(22px,4.6vh,40px);font-weight:800;color:var(--gold);overflow-wrap:anywhere}
#network{font-size:16px;padding:8px 12px;width:auto;max-width:100%}
.chips{display:flex;flex-wrap:wrap;gap:8px}
.chips span{background:var(--panel);border-radius:999px;padding:6px 14px;font-size:clamp(14px,2.2vh,17px)}
.big{font-size:clamp(40px,10vh,96px);font-weight:800;color:var(--gold);line-height:1;letter-spacing:-.03em}
.split{flex:0 1 auto;min-height:0;overflow:hidden;display:flex;gap:clamp(14px,3vw,40px);align-items:flex-start;justify-content:center;width:100%;flex-wrap:wrap}
.resp{flex:1 1 100%;max-width:none;display:flex;flex-direction:column;gap:clamp(6px,1.2vh,12px);text-align:left}
.resp h3{margin:0;font-size:clamp(14px,2.2vh,22px);font-weight:600;color:var(--soft)}
.resp h3 b{color:#fff}
.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(clamp(165px,12.5vw,250px),1fr));gap:clamp(6px,1vh,10px)}
.card{border-radius:12px;padding:clamp(5px,1vh,10px) 12px;background:var(--dim);border:2px solid transparent;display:flex;flex-direction:column;gap:1px}
.card.ok{background:var(--mint);color:var(--bg)}
.card.bad{background:var(--panel);border-color:var(--coral)}
.card .st{font-size:clamp(12px,1.8vh,18px);font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.card.bad .st{color:var(--coral)}
.card.none .st{color:var(--soft)}
.card .ln{display:flex;justify-content:space-between;gap:8px;font-size:clamp(15px,2.3vh,24px)}
.card .nm{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.card .tot{font-weight:800;white-space:nowrap}
.cards .more{align-self:center;color:var(--soft)}
.chips .ok{background:var(--mint);color:var(--bg);font-weight:600}
.chips .bad{background:transparent;border:2px solid var(--coral)}
.chips .bad s{color:var(--coral);text-decoration-thickness:2px}
.chips .new{animation:pop .35s ease-out}
@keyframes pop{from{transform:scale(.6);opacity:0}}
#answered{width:min(900px,100%);display:flex;flex-direction:column;align-items:center;gap:8px}
#answered .chips{justify-content:center}
.tiles.slots{--t:min(10vh,calc((100vw - 48px) / var(--n,9) - 8px),110px)}
body:not(.host) .tiles{--t:min(8vh,calc((100vw - 48px) / var(--n,9) - 8px),72px)}
body:not(.host) #ptext{font-size:clamp(22px,4vh,34px)}
body:not(.host) #hint{font-size:clamp(16px,2.6vh,22px)}
body:not(.host)[data-view=reveal] #ptext,body:not(.host)[data-view=reveal] #hint{display:none}
.host[data-view=reveal] .tiles{--t:min(10vh,calc((100vw - 48px) / var(--n,9) - 8px),150px)}
#rank{list-style:none;margin:0;padding:0;width:min(max(560px,45vw),100%);display:flex;flex-direction:column;gap:clamp(4px,.8vh,8px)}
#rank li{display:flex;align-items:center;gap:12px;background:var(--panel);border-radius:12px;padding:clamp(6px,1.2vh,12px) 16px;font-size:clamp(15px,2.5vh,28px);text-align:left}
#rank li.me{background:var(--gold);color:var(--bg)}
#rank li.top{background:var(--line)}
#rank .who{flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
#rank .pos{width:2em}
#rank li.more{background:none;color:var(--soft);justify-content:center;padding:0}
footer{display:flex;align-items:flex-end;justify-content:space-between;gap:12px 24px;flex-wrap:wrap}
.meter{display:flex;flex-direction:column;gap:8px;width:min(520px,100%);font-size:clamp(14px,2.4vh,18px)}
.meter div{display:flex;justify-content:space-between;gap:12px}
.bar{height:10px;background:var(--dim);border-radius:5px;overflow:hidden}
#barFill{height:100%;width:0;background:var(--mint);border-radius:5px;transition:width .4s}
.btns{display:flex;gap:12px;flex-wrap:wrap;margin-left:auto}
.confetti{position:fixed;inset:0;width:100%;height:100%;pointer-events:none;z-index:10}
.sign{font-size:clamp(13px,2vh,18px);font-weight:600;color:var(--soft);text-align:left;margin-top:calc(clamp(8px,2vh,20px) * -.5)}
.opts{display:flex;gap:10px;flex-wrap:wrap}
.opts button{background:transparent;color:#fff;border:2px solid var(--line);box-shadow:none;font-weight:600;font-size:clamp(14px,2.2vh,18px);padding:.5em .9em;min-height:44px}
.opts button small{display:block;font-weight:400;color:var(--soft);font-size:.8em}
.opts button.on{background:var(--gold);color:var(--bg);border-color:var(--gold)}
.opts button.on small{color:var(--bg)}
.plabel{font-size:clamp(17px,2.8vh,24px);font-weight:800;margin-top:6px}
#conn{position:fixed;left:50%;bottom:16px;transform:translateX(-50%);background:var(--coral);color:var(--bg);font-weight:600;padding:8px 16px;border-radius:999px}
@media (max-width:700px){.big{font-size:clamp(34px,7vh,56px)}.tag,.sep{display:none}.lobby .col{align-items:center;text-align:center}}
@media (prefers-reduced-motion:reduce){#arc,#barFill{transition:none}.chips .new{animation:none}}
</style>
</head>
<body>
<main>
<header>
 <div class="brand">
  <img id="logo" src="/logo.png" alt="DEL.A International Ministry" onerror="this.remove()">
  <span class="sep"></span>
  <span class="name">MIL RAZONES</span>
  <span class="tag">Youth Up · desafío en vivo</span>
 </div>
 <div class="rounds" id="rounds" hidden></div>
</header>

<div class="stage">
 <div class="col" id="sJoin" hidden>
  <h2 id="joinTitle">6 rondas de palabras</h2>
  <p class="soft"><span class="gold">Cuanto más rápido respondas, más puntos.</span></p>
  <form id="joinForm">
   <label for="name">Tu nombre o apodo</label>
   <input id="name" maxlength="25" autocomplete="off" placeholder="Ej: Pastora Marcela">
   <button>Entrar al juego</button>
   <p class="err" id="joinErr"></p>
  </form>
  <p class="soft" id="late" hidden>La partida ya empezó. Esperá a la próxima.</p>
  <p class="soft" id="joinCount"></p>
 </div>

 <div class="lobby" id="sLobbyHost" hidden>
  <div class="qr"><img id="qr" alt="Código QR para entrar al juego"></div>
  <div class="col">
   <h2>Escaneá para jugar</h2>
   <p class="soft">O entrá desde el navegador en</p>
   <p id="url"></p>
   <select id="network" hidden></select>
   <div class="opts" id="opts"></div>
   <p class="plabel">Jugadores</p>
   <p class="soft" id="lobbyCount" style="margin-top:-8px"></p>
   <div class="chips" id="chips"></div>
  </div>
 </div>

 <div class="col" id="sLobbyPlayer" hidden>
  <p class="soft">¡Ya estás adentro!</p>
  <p class="big" id="meName"></p>
  <p class="soft">Esperá que el anfitrión inicie el juego.</p>
  <p class="soft" id="waitCount"></p>
 </div>

 <div class="col" id="sQ" hidden>
  <div class="row">
   <span class="pill" id="cat"></span>
   <div class="ring" id="ring"><svg viewBox="0 0 96 96" aria-hidden="true"><circle class="track" cx="48" cy="48" r="40"></circle><circle id="arc" cx="48" cy="48" r="40"></circle></svg><b id="secs"></b></div>
  </div>
  <div class="tiles" id="tiles"></div>
  <p id="ptext"></p>
  <p id="hint"></p>
  <div id="ans" hidden><span id="ansWord"></span><span id="ansVerse"></span><span id="ansRef"></span></div>
  <div id="result" hidden><span id="resTitle"></span><span id="resPts"></span></div>
  <form id="form" hidden>
   <label for="answer">Tu respuesta</label>
   <input id="answer" autocomplete="off" autocapitalize="characters" placeholder="Escribí acá">
   <button>Enviar</button>
  </form>
  <p id="status"></p>
  <div id="answered" hidden><h3 class="soft" style="margin:0;font-weight:600">Ya respondieron</h3><div class="chips" id="ansChips"></div></div>
 </div>

 <div class="col" id="sFinal" hidden>
  <span class="pill">Resultados finales</span>
  <p class="soft" id="finLabel"></p>
  <p class="big" id="finBig"></p>
  <p class="soft" id="finSub"></p>
 </div>

 <div class="split">
  <div class="resp" id="respBox" hidden>
   <h3 id="sumTxt"></h3>
   <div class="cards" id="cards"></div>
  </div>
  <ol id="rank" hidden></ol>
 </div>
</div>

<footer id="foot" hidden>
 <div class="meter" id="meter"><div><span id="countTxt"></span><span class="soft" id="footUrl"></span></div><div class="bar"><div id="barFill"></div></div></div>
 <div class="btns">
  <button type="button" class="ghost" id="restart" hidden>Reiniciar</button>
  <button type="button" class="ghost" id="reveal">Mostrar respuesta</button>
  <button type="button" id="next">Iniciar juego</button>
 </div>
</footer>
<div class="sign">DELA San Miguel</div>
</main>
<div id="conn" hidden>Reconectando…</div>
<script>
{
const T=25,C=2*Math.PI*40;
const host=new URLSearchParams(location.search).get('host');
const store={get(k){try{return localStorage.getItem(k)||''}catch(e){return ''}},set(k,v){try{localStorage.setItem(k,v)}catch(e){}}};
let confettiDone=false,pid=store.get('milpid'),s=null,lastStage=-99,qrDone=false,tileKey='',chipKey='',ansKey='',seen=new Set();
const $=id=>document.getElementById(id);
const show=(id,on)=>{$(id).hidden=!on};
const el=(tag,cls,text)=>{const e=document.createElement(tag);if(cls)e.className=cls;if(text!=null)e.textContent=text;return e};
$('arc').style.strokeDasharray=C;
async function api(path,data){const r=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});return r.json()}
async function act(a){await api('/host',{key:host,action:a});refresh()}
$('next').onclick=()=>act('next');
$('reveal').onclick=()=>act('reveal');
let armed=0;
$('restart').onclick=()=>{const done=s&&s.stage>=s.total;if(done||Date.now()-armed<3000){armed=0;act('reset');return}armed=Date.now();$('restart').textContent='¿Seguro? Tocá de nuevo';setTimeout(()=>{if(armed&&Date.now()-armed>=3000){armed=0;render()}},3100)};
let optKey='';
function renderOpts(){const k=s.total+'|'+JSON.stringify(s.options);if(k===optKey)return;optKey=k;$('opts').replaceChildren(...Object.entries(s.options).map(([n,min])=>{const b=el('button',+n===s.total?'on':'',n+' preguntas');b.type='button';b.append(el('small','','hasta '+min+' min'));b.onclick=()=>api('/host',{key:host,action:'size',n:+n}).then(refresh);return b}))}
$('joinForm').onsubmit=async e=>{e.preventDefault();const n=$('name').value.trim();if(!n)return;$('joinErr').textContent='';try{const r=await api('/join',{name:n});if(r.error){$('joinErr').textContent=r.error;return}pid=r.pid;store.set('milpid',pid);refresh()}catch(err){$('joinErr').textContent='No se pudo conectar. Probá de nuevo.'}};
$('form').onsubmit=async e=>{e.preventDefault();const a=$('answer').value.trim();if(!a)return;try{await api('/answer',{pid,answer:a})}catch(err){}refresh()};
function showQR(){const u=$('network').value;$('qr').src='/qr?url='+encodeURIComponent(u);$('url').textContent=u.replace(/^https?:\/\//,'');$('footUrl').textContent='Entrá en '+u.replace(/^https?:\/\//,'')}
$('network').onchange=showQR;
const isTiles=t=>/^(\S )+\S$/.test(t);
const plural=(n,a,b)=>n+' '+(n===1?a:b);
function renderTiles(q,ans){
 const parts=q.split(' '),a=ans?Array.from(ans):null,fill=!!(a&&a.length===parts.length);
 const key=q+'|'+fill;if(key===tileKey)return fill;tileKey=key;
 const box=$('tiles');box.replaceChildren();box.style.setProperty('--n',parts.length);
 parts.forEach((c,i)=>{const gap=c==='_';if(fill)box.append(el('span',gap||c!==a[i]?'fill':'',a[i]));else box.append(el('span',gap?'gap':'',gap?'':c))});
 return fill;
}
function ranked(players){const rows=players.map((p,i)=>({name:p.name,score:p.score,pos:i+1}));rows.forEach((r,i)=>{if(i&&r.score===rows[i-1].score)r.pos=rows[i-1].pos});return rows}
function renderRank(rows,limit,me){
 const ol=$('rank');ol.replaceChildren();
 const shown=rows.slice(0,limit),mine=rows.find(r=>r.name===me);
 if(mine&&!shown.includes(mine))shown.push(mine);
 for(const r of shown){const li=el('li',r.name===me?'me':r.pos===1?'top':'');li.append(el('b','pos',r.pos+'.'),el('span','who',r.name+(r.name===me?' (vos)':'')),el('b','pts',r.score+' pts'));ol.append(li)}
 const rest=rows.length-shown.length;if(rest>0)ol.append(el('li','more','y '+plural(rest,'jugador más','jugadores más')));
}
function fitCards(total){
 const box=$('cards'),lim=box.closest('.split').getBoundingClientRect().bottom+1,cs=[...box.querySelectorAll('.card')];
 let more=box.querySelector('.more'),hid=total-cs.length;
 const out=()=>(cs.length&&cs[cs.length-1].getBoundingClientRect().bottom>lim)||(more&&more.getBoundingClientRect().bottom>lim);
 while(out()&&cs.length>1){cs.pop().remove();hid++;if(!more){more=el('span','more');box.append(more)}more.textContent='+'+hid+' más'}
}
if(document.fonts)document.fonts.ready.then(()=>{ansKey='';if(s)render()});
function capped(list,max,make){const out=list.slice(0,max).map(make);if(list.length>max)out.push(el('span','','+'+(list.length-max)+' más'));return out}
function renderResponses(v,n){
 const r=host&&s.responses||[];
 show('answered',!!host&&v==='play'&&r.length>0);
 show('respBox',!!host&&v==='reveal');
 if(!host)return;
 const k=v+'|'+s.stage+'|'+r.length+'|'+innerHeight;if(k===ansKey)return;ansKey=k;
 const small=innerHeight<850;
 if(v==='play'){$('ansChips').replaceChildren(...capped(r,small?16:30,x=>{const id=s.stage+x.name,c=el('span',seen.has(id)?'':'new',x.name);seen.add(id);return c}))}
 if(v==='reveal'){
  const by=new Map(r.map(x=>[x.name,x])),rows=ranked(s.players);
  const ok=r.filter(x=>x.ok).length,bad=r.length-ok,none=n-r.length;
  $('sumTxt').textContent='Correctas '+ok+' · Incorrectas '+bad+(none?' · Sin responder '+none:'');
  const max=60,list=rows.slice(0,max).map(p=>{
   const x=by.get(p.name),c=el('div','card '+(!x?'none':x.ok?'ok':'bad')),st=el('span','st');
   if(!x)st.textContent='Sin responder';else if(x.ok)st.textContent='+'+x.pts+' pts';else{st.append(el('s','',x.answer),document.createTextNode(' · +0'))}
   const ln=el('div','ln');ln.append(el('span','nm',p.pos+'. '+p.name),el('span','tot',p.score+''));
   c.append(st,ln);return c});
  if(rows.length>max)list.push(el('span','more','+'+(rows.length-max)+' más'));
  $('cards').replaceChildren(...list);
  fitCards(rows.length);
 }
}
function confetti(){
 if(matchMedia('(prefers-reduced-motion: reduce)').matches)return;
 const c=el('canvas','confetti'),x=c.getContext('2d'),d=devicePixelRatio||1;document.body.append(c);
 const W=c.width=innerWidth*d,H=c.height=innerHeight*d,cols=['#ffcf5a','#8ff0d6','#ff8a6b','#ffffff','#b9a8ff'],P=[];
 const burst=n=>{for(let i=0;i<n;i++)P.push({x:W*(.05+.9*Math.random()),y:-Math.random()*H*.4,vx:(Math.random()-.5)*5*d,vy:(1+Math.random()*3)*d,w:(7+Math.random()*8)*d,h:(4+Math.random()*6)*d,r:Math.random()*6.3,vr:(Math.random()-.5)*.25,c:cols[i%cols.length]})};
 burst(220);setTimeout(()=>burst(160),1300);setTimeout(()=>burst(160),2700);
 const t0=performance.now();
 const f=t=>{x.clearRect(0,0,W,H);for(const p of P){p.vy=Math.min(p.vy+.06*d,5*d);p.vx*=.99;p.x+=p.vx+Math.sin(t/400+p.r)*.7*d;p.y+=p.vy;p.r+=p.vr;x.save();x.translate(p.x,p.y);x.rotate(p.r);x.fillStyle=p.c;x.fillRect(-p.w/2,-p.h/2,p.w,p.h*Math.abs(Math.cos(p.r*2)));x.restore()}if(t-t0<9000)requestAnimationFrame(f);else c.remove()};
 requestAnimationFrame(f);
}
function render(){
 const me=s.me,started=s.stage>=0,done=s.stage>=s.total,active=started&&!done;
 const v=!host&&!me?'join':!started?'lobby':done?'final':s.revealed?'reveal':'play';
 const n=s.players.length,rows=ranked(s.players);
 document.body.classList.toggle('host',!!host);document.body.dataset.view=v;
 show('rounds',active);
 if(active){const R=$('rounds');R.replaceChildren();for(let i=0;i<s.total;i++)R.append(el('i',i<s.stage?'done':i===s.stage?'now':''));R.append(el('span','','Ronda '+(s.stage+1)+' de '+s.total))}
 show('sJoin',v==='join');
 if(v==='join'){$('joinForm').hidden=started;show('late',started);$('joinCount').textContent=started?'':(n?plural(n,'persona ya está adentro','personas ya están adentro'):'')}
 show('sLobbyHost',v==='lobby'&&!!host);
 show('sLobbyPlayer',v==='lobby'&&!host);
 if(host&&!qrDone&&s.urls.length){for(const u of s.urls){const o=el('option','',u);o.value=u;$('network').append(o)}$('network').hidden=s.urls.length<2;showQR();qrDone=true}
 if(v==='lobby'){
  if(host)renderOpts();
  $('lobbyCount').textContent=n?plural(n,'participante','participantes'):'Todavía no entró nadie';
  $('waitCount').textContent=plural(n,'participante','participantes');
  $('meName').textContent=me||'';
  const k=s.players.map(p=>p.name).join('\n');if(k!==chipKey){chipKey=k;const MAX=24,list=s.players.slice(-MAX).map(p=>el('span','',p.name));if(n>MAX)list.unshift(el('span','','+'+(n-MAX)+' más'));$('chips').replaceChildren(...list)}
 }
 show('sQ',active);
 if(active){
  const q=s.question,rem=s.remaining,running=!s.revealed;
  if(lastStage!==s.stage){$('answer').value='';lastStage=s.stage;tileKey=''}
  $('cat').textContent=q[0];
  const tiles=isTiles(q[1]),pattern=tiles?q[1]:Array(s.slots).fill('_').join(' ');show('tiles',s.slots>0||tiles);show('ptext',!tiles);
  if(!tiles)$('ptext').textContent=q[1];
  $('tiles').classList.toggle('slots',!tiles);
  const filled=renderTiles(pattern,s.revealed&&s.answer?s.answer[0]:null);
  $('hint').textContent=q[2];
  show('ring',running);$('secs').textContent=Math.ceil(rem);$('arc').style.strokeDashoffset=C*(1-rem/T);$('ring').classList.toggle('low',rem<=5);
  show('ans',s.revealed);
  if(s.revealed){$('ansWord').textContent=s.answer[0];show('ansWord',!filled);$('ansVerse').textContent=s.answer[2]||'';$('ansRef').textContent=s.answer[1]}
  show('form',!host&&running&&rem>0&&!s.submitted);
  const nx=s.next_in!=null?Math.ceil(s.next_in):null,nxt=nx==null?'':(s.stage===s.total-1?'Resultados finales en ':'Siguiente ronda en ')+nx+' s';
  $('status').textContent=host?'':!running?nxt:s.submitted?'Respuesta recibida. Esperá la respuesta correcta.':rem<=0?'Se terminó el tiempo':'';
  show('result',!host&&s.revealed);
  if(!host&&s.revealed){const pts=s.feedback||0,ok=s.submitted&&pts>0;$('result').className=ok?'ok':'';$('resTitle').textContent=ok?'¡Correcto!':s.submitted?'Esta vez no':'No respondiste';$('resPts').textContent=ok?'+'+pts+' puntos':'0 puntos'}
 }
 show('sFinal',v==='final');
 if(v==='final'&&!confettiDone){confettiDone=true;confetti()}
 if(!started){confettiDone=false;seen.clear()}
 $('joinTitle').textContent=s.total+' rondas de palabras';
 if(v==='final'){
  const best=rows.filter(r=>r.pos===1).map(r=>r.name),mine=rows.find(r=>r.name===me);
  if(host||!mine){$('finLabel').textContent=best.length>1?'Ganadores':'Ganador';$('finBig').textContent=!best.length?'Fin del juego':best.length<=3?best.join(' y '):'Empate entre '+best.length;$('finSub').textContent=best.length?rows[0].score+' puntos · ¡Gracias por jugar!':''}
  else{$('finLabel').textContent='Terminaste en el puesto';$('finBig').textContent=mine.pos+'.º de '+n;$('finSub').textContent=mine.score+' puntos · ¡Gracias por jugar!'}
 }
 renderResponses(v,n);
 const showRank=(v==='reveal'&&!host)||v==='final';show('rank',showRank);
 if(showRank)renderRank(rows,host?5:3,host?null:me);
 show('foot',!!host);
 if(host){
  show('meter',active);
  $('countTxt').textContent=active?s.count+' de '+n+' respondieron':plural(n,'participante','participantes');
  $('footUrl').hidden=active;
  $('barFill').style.width=active&&n?(100*s.count/n)+'%':'0%';
  $('next').disabled=active&&!s.revealed;$('next').hidden=done;
  $('next').textContent=(!started?'Iniciar juego':s.stage===s.total-1?'Ver ganador':'Siguiente ronda')+(active&&s.revealed&&s.next_in!=null?' ('+Math.ceil(s.next_in)+')':'');
  $('restart').hidden=!started;$('restart').className=done?'':'ghost';if(!armed)$('restart').textContent=done?'Jugar de nuevo':'Reiniciar';
  $('reveal').hidden=!active;$('reveal').disabled=s.revealed;
 }
}
async function refresh(){
 try{s=await (await fetch('/state?pid='+encodeURIComponent(pid)+(host?'&key='+encodeURIComponent(host):''))).json()}catch(e){show('conn',true);return}
 show('conn',false);render();
}
setInterval(refresh,500);refresh();
}
</script>
</body>
</html>'''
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
  if u.path=='/logo.png' and LOGO:
   self.send_response(200);self.send_header('Content-Type','image/png');self.send_header('Cache-Control','max-age=3600');self.end_headers();self.wfile.write(LOGO);return
  if u.path=='/state':qs=parse_qs(u.query);self.send(state(qs.get('pid',[''])[0],qs.get('key',[''])[0]==key))
  else:self.send(HTML,True)
 def do_POST(self):
  global stage,started,revealed,revealed_at,R
  try:d=json.loads(self.rfile.read(min(int(self.headers.get('Content-Length',0)),8192)))
  except Exception:return self.send({'error':'Datos inválidos'})
  tick()
  with lock:
   if self.path=='/join':
    if stage>=0:return self.send({'error':'La partida ya empezó'})
    n=str(d.get('name','')).strip()[:25]
    if not n or any(p['name'].casefold()==n.casefold() for p in players.values()):return self.send({'error':'Elegí otro nombre'})
    pid=secrets.token_urlsafe(16);players[pid]=dict(name=n,score=0,answers={},texts={});return self.send({'pid':pid})
   if self.path=='/host' and d.get('key')==key:
    if d.get('action')=='next' and (stage==-1 or revealed) and stage<len(R):stage+=1;started=time.monotonic();revealed=False
    elif d.get('action')=='reveal' and 0<=stage<len(R) and not revealed:revealed=True;revealed_at=time.monotonic()
    elif d.get('action')=='size' and stage==-1 and d.get('n') in OPCIONES:R=armar(d['n'])
    elif d.get('action')=='reset':
     stage=-1;revealed=False
     for p in players.values():p['score']=0;p['answers']={};p['texts']={}
   if self.path=='/answer' and d.get('pid') in players and 0<=stage<len(R) and not revealed:
    p=players[d['pid']];elapsed=time.monotonic()-started
    if stage not in p['answers'] and elapsed<25:
     correct=norm(str(d.get('answer','')))==norm(R[stage][3]);pts=round(100+100*(1-elapsed/25))*(2 if stage==len(R)-1 else 1) if correct else 0;p['score']+=pts;p['answers'][stage]=pts;p['texts'][stage]=(str(d.get('answer','')).strip()[:30],round(elapsed,2))
   self.send({'ok':True})
def red_local():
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
 except (OSError,subprocess.SubprocessError):pass
 return [f'http://{i}:{PORT}' for i in ips]
if __name__=='__main__':
 server=ThreadingHTTPServer(('0.0.0.0',PORT),H)
 if PUBLIC_URL:
  urls=[PUBLIC_URL]
  print('MIL RAZONES (en internet)\nJugadores: '+PUBLIC_URL+'\nAnfitrión: '+PUBLIC_URL+'/?host='+key,flush=True)
 else:
  urls=red_local()
  print('MIL RAZONES\nCelulares (misma red Wi-Fi):\n'+'\n'.join(urls)+'\nNo cierres esta ventana durante el juego.',flush=True)
  webbrowser.open(f'http://127.0.0.1:{PORT}/?host='+key)
 server.serve_forever()
