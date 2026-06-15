// Twelve Months: vertical soap front-end. Talks to /api/catalog, /api/start, /api/choose.
const $ = s => document.querySelector(s);
const api = async (path, body) => (await fetch(path, {method:"POST", headers:{"Content-Type":"application/json"},
  body: JSON.stringify(body||{})})).json();
const get = async (path) => (await fetch(path)).json();

let SID=null, STATE=null, CURBEAT=null, FIRSTBEAT=null, CURTRACE=null, cur=null, typing=false, skip=null, EMO="neutral";
let CHOSENSHOW=null, pendingDecision=false, CHOOSING=false;
// onboarding profile from the questionnaire (who/want/secret/tone). Sent to /api/catalog and /api/start.
let PROFILE={who:"", want:"", secret:"", tone:""};
// choices unlocked this beat by examining consequential props; choicesShown tracks if the menu is live.
let UNLOCKED=[], choicesShown=false;

const ROLE_LABEL = {love_interest:"Love interest", rival:"Rival", ally:"Ally", enemy:"Enemy", wildcard:"Wildcard"};
const ROLE_HOOK = {love_interest:"Trouble, and you already want them.", rival:"Always a step ahead of you.",
  enemy:"Wants you gone for good.", ally:"On your side, for now.", wildcard:"Nobody reads them. Not even you."};
const roleLabel = r => ROLE_LABEL[r] || (r||"").replace(/_/g," ") || "In the cast";
const roleHook = r => ROLE_HOOK[r] || "everyone has a secret";

// ---------- PixiJS vertical scene ----------
let app, bgLayer, portraitLayer, dustLayer, bgSprite=null, vgSprite=null, portraitSprite=null, portraitMask=null;
let curBgUrl=null, _maskTex=null, _gradTex=null;
function gradTexture(stops){
  const c=document.createElement("canvas"); c.width=16; c.height=256; const x=c.getContext("2d");
  const g=x.createLinearGradient(0,0,0,256); stops.forEach(([o,col])=>g.addColorStop(o,col));
  x.fillStyle=g; x.fillRect(0,0,16,256); return PIXI.Texture.from(c);
}
// radial alpha mask: opaque center fading to transparent edges (feathers the portrait's square edges)
function maskTexture(){
  if(_maskTex) return _maskTex;
  const c=document.createElement("canvas"); c.width=c.height=512; const x=c.getContext("2d");
  const g=x.createRadialGradient(256,232,40,256,256,250);
  g.addColorStop(0,"rgba(255,255,255,1)"); g.addColorStop(.62,"rgba(255,255,255,1)");
  g.addColorStop(1,"rgba(255,255,255,0)");
  x.fillStyle=g; x.fillRect(0,0,512,512); _maskTex=PIXI.Texture.from(c); return _maskTex;
}
function vignetteTexture(){
  const c=document.createElement("canvas"); c.width=c.height=512; const x=c.getContext("2d");
  const g=x.createRadialGradient(256,210,70,256,300,420);
  g.addColorStop(0,"rgba(0,0,0,0)"); g.addColorStop(1,"rgba(0,0,0,.7)");
  x.fillStyle=g; x.fillRect(0,0,512,512); return PIXI.Texture.from(c);
}
const BG=[[0,"#2a1030"],[.5,"#5a1f3a"],[.85,"#a83f55"],[1,"#d96a72"]];
function fitScene(){ const w=$("#stage").clientWidth, h=$("#stage").clientHeight;
  if(bgSprite){bgSprite.width=w; bgSprite.height=h;} if(vgSprite){vgSprite.width=w; vgSprite.height=h;}
  if(portraitSprite) placePortrait(); }
async function initScene(){
  app=new PIXI.Application();
  await app.init({resizeTo:$("#stage"), backgroundColor:0x0b0a0e, antialias:true});
  $("#stage").appendChild(app.canvas);
  bgLayer=new PIXI.Container(); portraitLayer=new PIXI.Container(); dustLayer=new PIXI.Container();
  vgSprite=new PIXI.Sprite(vignetteTexture());
  app.stage.addChild(bgLayer, portraitLayer, dustLayer, vgSprite);
  bgSprite=new PIXI.Sprite(gradTexture(BG)); bgLayer.addChild(bgSprite);
  for(let i=0;i<32;i++){const d=new PIXI.Graphics().circle(0,0,Math.random()*1.5+.4).fill({color:0xffcf6e,alpha:.5});
    d.x=Math.random()*innerWidth; d.y=Math.random()*innerHeight; d.vy=-(Math.random()*.22+.05); d.ph=Math.random()*6;
    dustLayer.addChild(d);}
  app.ticker.add(()=>{ const w=$("#stage").clientWidth, h=$("#stage").clientHeight;
    for(const d of dustLayer.children){ d.y+=d.vy; d.x+=Math.sin(performance.now()/1000+d.ph)*.12;
      if(d.y<-4){d.y=h+4; d.x=Math.random()*w;} d.alpha=.3+.3*Math.sin(performance.now()/700+d.ph);}
    if(portraitSprite) portraitSprite.scale.set(portraitSprite._base*(1+Math.sin(performance.now()/1500)*.012));
  });
  addEventListener("resize", fitScene); fitScene();
}
function placePortrait(){ if(!portraitSprite) return; const w=$("#stage").clientWidth, h=$("#stage").clientHeight;
  // bottom-anchored, lower and larger so the character sits inside the scene
  const size=Math.min(h*.60, w*.96); portraitSprite._base=size/portraitSprite.texture.width;
  portraitSprite.scale.set(portraitSprite._base); portraitSprite.x=w*.5; portraitSprite.y=h*.50;
  if(portraitMask){
    const dw=portraitSprite.texture.width*portraitSprite._base;
    const dh=portraitSprite.texture.height*portraitSprite._base;
    portraitMask.width=dw*1.04; portraitMask.height=dh*1.04;
    portraitMask.x=portraitSprite.x; portraitMask.y=portraitSprite.y;
  }
}
async function showPortrait(url){
  portraitLayer.removeChildren(); portraitSprite=null; portraitMask=null; if(!url) return;
  try{ const tex=await PIXI.Assets.load(url); const sp=new PIXI.Sprite(tex); sp.anchor.set(.5,.5);
    portraitLayer.addChild(sp); portraitSprite=sp;
    const m=new PIXI.Sprite(maskTexture()); m.anchor.set(.5,.5); portraitLayer.addChild(m);
    portraitMask=m; sp.mask=m;
    placePortrait(); }catch(e){}
}
// swap the stage background to a place image (cover); fall back to the gradient when null. Only reloads on change.
// Location art is generated in the background and may 404 for a few seconds, so retry a few times before falling back.
function probeImg(url){ return new Promise((res,rej)=>{ const im=new Image(); im.onload=()=>res(); im.onerror=()=>rej(); im.src=url; }); }
function loadBgWithRetry(url, tries){
  probeImg(url).then(()=>{
    if(curBgUrl!==url) return;
    return PIXI.Assets.load(url).then(tex=>{ if(curBgUrl===url){ bgSprite.texture=tex; fitScene(); } });
  }).catch(()=>{
    if(curBgUrl!==url) return;
    if(tries>1) setTimeout(()=>{ if(curBgUrl===url) loadBgWithRetry(url, tries-1); }, 1500);
    // else: leave the gradient already showing
  });
}
async function setSceneBg(url){
  if(url===curBgUrl) return; curBgUrl=url;
  if(!bgSprite) return;
  if(!_gradTex) _gradTex=gradTexture(BG);
  bgSprite.texture=_gradTex; fitScene();        // show the gradient meanwhile
  if(!url) return;
  loadBgWithRetry(url, 20);                      // ~20 tries every ~1.5s (covers first-time gen), then keep the gradient
}

// ---------- screens ----------
function show2(id){ if(loadTimer&&id!=="loading"){clearInterval(loadTimer);loadTimer=null;}
  document.querySelectorAll(".screen").forEach(s=>s.classList.remove("on")); $("#"+id).classList.add("on"); }

// ---------- questionnaire (who are you this season) ----------
const QUIZ=[
  {key:"who",    q:"Who are you?",        opts:["Ruthless mogul","Hidden heir","Scrappy outsider","Charming liar"]},
  {key:"want",   q:"What do you want?",   opts:["Power","Love","Revenge","The truth"]},
  {key:"secret", q:"Your secret?",        opts:["A hidden identity","A past you buried","A forbidden love","A debt you can't pay"]},
  {key:"tone",   q:"What do you crave?",  opts:["Steamy romance","Ruthless power games","A twisty mystery","Soapy chaos"]},
];
function showQuestionnaire(){
  const wrap=$("#qforms"); wrap.innerHTML="";
  QUIZ.forEach(item=>{
    const grp=document.createElement("div"); grp.className="qgroup";
    const lab=document.createElement("div"); lab.className="qlabel"; lab.textContent=item.q; grp.appendChild(lab);
    const opts=document.createElement("div"); opts.className="qopts";
    item.opts.forEach(o=>{
      const b=document.createElement("button"); b.className="qopt"; b.textContent=o;
      if(PROFILE[item.key]===o) b.classList.add("sel");
      b.onclick=()=>{ PROFILE[item.key]=o;
        opts.querySelectorAll(".qopt").forEach(x=>x.classList.remove("sel")); b.classList.add("sel"); };
      opts.appendChild(b);
    });
    grp.appendChild(opts); wrap.appendChild(grp);
  });
  show2("questionnaire");
}
// compose a vibe string from the picked answers (used when the catalog textarea is empty)
function profileVibe(){
  const p=PROFILE, parts=[];
  if(p.who) parts.push(p.who.toLowerCase());
  if(p.want) parts.push("wants "+p.want.toLowerCase());
  if(p.secret) parts.push("hiding "+p.secret.toLowerCase());
  if(p.tone) parts.push(p.tone.toLowerCase());
  return parts.join(", ");
}
$("#qgo").onclick=()=>{ show2("catalog"); makeShows(); };

// ---------- catalog ----------
async function makeShows(){
  const typed=$("#vibe").value.trim();
  const vibe=typed || profileVibe();
  $("#shows").innerHTML='<div class="show" style="opacity:.5">imagining your catalog...</div>';
  const r=await api("/api/catalog",{vibe, profile:PROFILE});
  $("#shows").innerHTML="";
  if(r.blocked){ $("#shows").innerHTML=`<div class="show" style="opacity:.75">${r.blocked}. Try a different vibe.</div>`; return; }
  (r.shows||[]).forEach(s=>{
    const el=document.createElement("div"); el.className="show";
    const tags=(s.tropes||[]).map(t=>`<span class="tag">${t}</span>`).join("");
    const hue=[...String(s.title||"")].reduce((a,c)=>a+c.charCodeAt(0),0)%360;
    const bg=`linear-gradient(150deg,hsl(${hue} 45% 24%),hsl(${(hue+40)%360} 55% 12%))`;
    // text-poster: gradient block + title (the show poster image now lives on the intro/finale screens, not here)
    el.innerHTML=`<div class="poster" style="background:${bg}"><span class="ptitle">${s.title||""}</span></div>`+
      `<div class="body"><h3>${s.title||"Untitled"}</h3><div class="log">${s.logline||""}</div>`+
      `<div class="tropes">${tags}</div></div>`;
    el.onclick=()=>begin(s); $("#shows").appendChild(el);
  });
}
// Catalog posters generate in the background and may 404 for a few seconds; probe-and-retry like the
// scene backgrounds, then fade the image in over the gradient/placeholder once it lands.
function loadPosterWithRetry(slot, url, tries){
  if(!slot) return;
  probeImg(url).then(()=>{
    const img=new Image(); img.src=url; img.alt="";
    img.onload=()=>{ slot.appendChild(img);
      // the real poster carries its own title; drop the placeholder title + sheen so it doesn't double up
      slot.querySelectorAll(".sheen,.ptitle").forEach(el=>el.remove());
      if(slot.id==="loadposter"){ const b=document.querySelector("#loading .brand"); if(b) b.style.opacity="0"; }
      requestAnimationFrame(()=>img.classList.add("in")); };
  }).catch(()=>{
    if(tries>1) setTimeout(()=>loadPosterWithRetry(slot, url, tries-1), 1500);
  });
}
$("#make").onclick=makeShows;

let loadTimer=null;
function cycleLoad(){ const m=["Crafting your show...","Casting the leads...","Building the secrets...","Lighting the set...","Episode one..."];
  let i=0; $("#loadmsg").textContent=m[0]; loadTimer=setInterval(()=>{i=(i+1)%m.length;$("#loadmsg").textContent=m[i];},2200); }
// show the chosen show's poster while the cast generates (placeholder + sheen, real image fades in)
function showLoadPoster(show){
  const slot=$("#loadposter"); if(!slot||!show) return;
  const b=document.querySelector("#loading .brand"); if(b) b.style.opacity="";  // restore for the placeholder state
  const hue=[...String(show.title||"")].reduce((a,c)=>a+c.charCodeAt(0),0)%360;
  slot.style.background=`linear-gradient(150deg,hsl(${hue} 45% 24%),hsl(${(hue+40)%360} 55% 12%))`;
  slot.innerHTML=`<span class="ptitle">${show.title||""}</span><span class="sheen"></span>`;
  if(show.poster) loadPosterWithRetry(slot, show.poster, 25);
}

// art styles for the picker: plain label + sample image under /web/samples/<id>.png
const STYLES=[
  {id:"webtoon", label:"Glossy Webtoon", sample:"/web/samples/webtoon.png"},
  {id:"painted", label:"Cinematic Painted", sample:"/web/samples/painted.png"},
  {id:"watercolor", label:"Soft Watercolor", sample:"/web/samples/watercolor.png"},
  {id:"ink", label:"Bold Ink Comic", sample:"/web/samples/ink.png"},
];
// tap a show -> remember it and let the player pick an art style before we cast it
function begin(show){ CHOSENSHOW=show; showStylePicker(); }
function showStylePicker(){
  const g=$("#stylegrid"); g.innerHTML="";
  STYLES.forEach(s=>{ const card=document.createElement("div"); card.className="stylecard";
    card.innerHTML=`<img src="${s.sample}" alt="${s.label}"><div class="lbl">${s.label}</div>`;
    card.onclick=()=>startWithStyle(s.id); g.appendChild(card); });
  show2("stylepick");
}
async function startWithStyle(style){
  show2("loading"); cycleLoad(); showLoadPoster(CHOSENSHOW);
  const r=await api("/api/start",{show:CHOSENSHOW, style, profile:PROFILE});
  SID=r.session_id; STATE=r.state; FIRSTBEAT=null;   // opening episode generates in the background now
  try{ localStorage.setItem('tm_sid', SID); }catch(e){}
  if(!app) await initScene();
  showIntro();
}

// ---------- portraits / avatars ----------
// best available portrait: preferred emotion -> neutral -> any expression -> .portrait -> null
function bestPortrait(c, emo){
  if(!c) return null; const e=c.expressions||{};
  return (emo&&e[emo]) || e.neutral || Object.values(e)[0] || c.portrait || null;
}
function castPortrait(c){ return bestPortrait(c, "neutral"); }
function initialOf(c){ return (String((c&&c.name)||"?").trim()[0]||"?").toUpperCase(); }
function avatarHue(name){ let h=0; for(const ch of String(name||"")) h=(h*31+ch.charCodeAt(0))%360; return h; }
function avatarBg(name){ const h=avatarHue(name); return `linear-gradient(150deg,hsl(${h},55%,32%),hsl(${(h+40)%360},45%,20%))`; }
// never an empty box: an <img> that falls back to an initial avatar if the portrait is missing or 404s
function figureHTML(c){
  const u=castPortrait(c), init=initialOf(c), bg=avatarBg(c&&c.name);
  if(!u) return `<span class="av" style="background:${bg}">${init}</span>`;
  return `<img src="${u}" data-init="${init}" data-bg="${bg}" onerror="imgToAvatar(this)">`;
}
function imgToAvatar(img){
  const span=document.createElement("span"); span.className="av "+(img.className||"");
  span.textContent=img.getAttribute("data-init")||"?"; span.style.background=img.getAttribute("data-bg")||"";
  img.replaceWith(span);
}

// ---------- meet the cast ----------
function showIntro(){
  // show the cast-accurate show poster while the opening episode is crafted in the background.
  // the image is generated server-side and may 404 for ~15-25s, so probe-and-retry over the gradient placeholder.
  const slot=$("#introposter");
  if(slot){
    const show=(STATE&&STATE.show)||{};
    const hue=[...String(show.title||"")].reduce((a,c)=>a+c.charCodeAt(0),0)%360;
    slot.style.background=`linear-gradient(150deg,hsl(${hue} 45% 24%),hsl(${(hue+40)%360} 55% 12%))`;
    slot.innerHTML=`<span class="ptitle">${show.title||""}</span>`;
    if(show.poster) loadPosterWithRetry(slot, show.poster, 20);   // ~20 tries every ~1.5s; placeholder stays if it never lands
  }
  const g=$("#castgrid"); g.innerHTML="";
  (STATE.characters||[]).forEach(c=>{
    const el=document.createElement("div"); el.className="castcard";
    el.innerHTML=`${figureHTML(c)}<div><div class="nm">${c.name}</div><div class="role">${roleLabel(c.role)}</div>
      <div class="hook">${roleHook(c.role)}</div></div>`;
    g.appendChild(el);
  });
  show2("intro");
}
// fetch the opening episode (generated in the background during the cast intro); await if not ready yet
$("#startseason").onclick=async ()=>{
  const btn=$("#startseason"), label=btn.textContent;
  btn.disabled=true; btn.textContent="Raising the curtain...";
  try{
    const r=await api("/api/first-beat",{session_id:SID});
    if(r.state) STATE=r.state;
    FIRSTBEAT=r.beat;
    show2("player"); renderBeat(FIRSTBEAT);
  }catch(e){ btn.disabled=false; btn.textContent=label; }
};

// ---------- HUD / portraits ----------
function updateHud(beat){ $("#hud").textContent=`${beat.date_label} · Ep ${beat.episode_no} / 36`; }
// resolve a scene speaker to a character: exact id, else exact name, else first-name (case-insensitive)
function firstName(s){ return String(s||"").trim().toLowerCase().split(/\s+/)[0]; }
function resolveChar(speaker){
  if(!speaker || speaker==="you") return null;
  const cs=STATE.characters||[];
  return cs.find(x=>x.id===speaker)
      || cs.find(x=>x.name===speaker)
      || cs.find(x=>firstName(x.name)===firstName(speaker)) || null;
}
function portraitFor(id){ return bestPortrait(resolveChar(id), EMO); }

// ---------- episode play ----------
let curLoc=null;
function nameFor(id){ const c=resolveChar(id); return c?c.name:id; }
function renderBeat(beat){
  CURBEAT=beat; CURTRACE=beat.trace||null; EMO=beat.emotion||"neutral"; updateHud(beat);
  if(CURTRACE && $("#hood").classList.contains("on")) fillHood(CURTRACE);
  // place: swap background + flash the location name on change
  const loc=beat.location||{};
  setSceneBg(loc.background||null);
  if(loc.name && (loc.id||loc.name)!==curLoc){ curLoc=loc.id||loc.name; showLocLabel(loc.name); }
  // props chips for this beat
  renderProps(beat.props);
  // build the segment list from the ordered scene
  const segs=[];
  if(beat.previously) segs.push({text:"Previously… "+beat.previously, cls:"recap"});
  if(beat.bridge) segs.push({text:"❧ "+beat.bridge});
  (beat.scene||[]).forEach(el=>{
    if(el.type==="narration"){ if(el.text) segs.push({text:el.text}); }
    else if(el.type==="line"){
      const you=el.speaker==="you";
      segs.push({sp:{id: you?"you":el.speaker, name: you?"You":nameFor(el.speaker)}, emotion:el.emotion, text:el.text});
    }
    else if(el.type==="decision"){ segs.push({decision:el}); }
  });
  if(beat.hook) segs.push({text:beat.hook, cls:"hook"});
  pendingDecision=false; CHOOSING=false; UNLOCKED=[]; choicesShown=false;
  cur={segs, i:-1, onDone:()=>showChoices(beat.options)};
  $("#choices").innerHTML=""; $("#free").style.display="none";
  advance();
}
function advance(){
  if(CHOOSING) return;                       // ignore taps while awaiting the server
  if(typing){ skip&&skip(); return; }
  if(pendingDecision) return;                // don't skip past an unanswered in-scene decision
  cur.i++;
  if(cur.i>=cur.segs.length){ cur.onDone&&cur.onDone(); return; }
  const s=cur.segs[cur.i];
  if(s.decision){ renderDecision(s.decision); return; }
  if(s.sp){ $("#speaker").style.display="inline-block"; $("#speaker").textContent=s.sp.name;
    // a player ("you") line keeps the last character on screen; a character line shows their OWN expression
    if(s.sp.id!=="you"){ EMO=s.emotion||"neutral"; const u=portraitFor(s.sp.id); if(u) showPortrait(u); } }
  else $("#speaker").style.display="none";
  typeText(s.text, s.cls);
}
// inline, client-side decision: show the prompt, then its choices as buttons; on pick type the outcome and continue
function renderDecision(d){
  pendingDecision=true;
  $("#speaker").style.display="none"; $("#free").style.display="none"; $("#choices").innerHTML="";
  typeText(d.prompt||"What do you do?", "decision", ()=>{
    const cw=$("#choices"); cw.innerHTML="";
    (d.choices||[]).forEach((c,idx)=>{ const b=document.createElement("button"); b.className="ch"; b.textContent=c.label;
      b.onclick=(e)=>{ e.stopPropagation(); pickDecision(c); }; cw.appendChild(b);
      setTimeout(()=>b.classList.add("in"),110*idx+80); });
    $("#tap").style.opacity=0;
  });
}
function pickDecision(c){
  pendingDecision=false; $("#choices").innerHTML=""; $("#speaker").style.display="none";
  typeText(c.outcome||"…");                  // outcome becomes the current line; next tap continues the scene
}
function typeText(t, cls, after){ typing=true; const el=$("#vtext"); el.className=cls||""; el.innerHTML="";
  $("#tap").style.opacity=0; let k=0; t=t||"";
  const id=setInterval(()=>{ if(k>=t.length){done();return;} el.innerHTML=t.slice(0,++k)+'<span class="c">▍</span>'; },16);
  function done(){clearInterval(id); typing=false; el.innerHTML=t+'<span class="c">▍</span>'; $("#tap").style.opacity=.7; after&&after();}
  skip=done;
}
// build one choice button; discovered ones (unlocked via a prop) get a tag and a warmer style
function makeChoiceBtn(o, discovered){
  const b=document.createElement("button"); b.className="ch"+(discovered?" found":""); b.textContent=o;
  if(discovered){ const t=document.createElement("span"); t.className="ftag"; t.textContent="discovered"; b.appendChild(t); }
  b.onclick=(e)=>{e.stopPropagation(); choose(o);}; $("#choices").appendChild(b); return b;
}
function showChoices(options){
  choicesShown=false; $("#tap").style.opacity=0;
  if(CURBEAT && CURBEAT.focus_id){ EMO=CURBEAT.emotion||"neutral"; const u=portraitFor(CURBEAT.focus_id); if(u) showPortrait(u); }
  $("#choices").innerHTML=""; let idx=0;
  (options||[]).forEach(o=>{ const b=makeChoiceBtn(o,false); setTimeout(()=>b.classList.add("in"),110*idx+100); idx++; });
  UNLOCKED.forEach(o=>{ const b=makeChoiceBtn(o,true); setTimeout(()=>b.classList.add("in"),110*idx+100); idx++; });
  $("#free").style.display="flex"; choicesShown=true;
}
// record a prop-unlocked option; if the choices menu is already live, add the button now
function addUnlocked(opt){
  if(!opt || UNLOCKED.includes(opt)) return;
  UNLOCKED.push(opt);
  if(choicesShown){ const b=makeChoiceBtn(opt,true); requestAnimationFrame(()=>b.classList.add("in")); }
}
async function choose(text){
  choicesShown=false;
  $("#choices").innerHTML=""; $("#free").style.display="none"; $("#speaker").style.display="none";
  renderProps([]);
  // clear loading state while the server resolves the choice: spinner + line, tap hidden, panel taps ignored
  CHOOSING=true; typing=false; skip=null;
  $("#vtext").className="moving"; $("#vtext").innerHTML='<span class="spin"></span>the story moves…';
  $("#tap").style.opacity=0;
  const r=await api("/api/choose",{session_id:SID, choice:text});
  CHOOSING=false;
  if(r.blocked){ typeText(r.blocked); showChoices(CURBEAT.options); return; }   // soft refusal, re-offer the choice
  STATE=r.state;
  const teaser=(CURBEAT&&CURBEAT.teaser)||"";
  const segs=[{text:r.consequence}];
  if(r.cross_reaction) segs.push({text:r.cross_reaction});
  cur={segs,i:-1,onDone:()=>{ if(r.ended) showEnd(r.chronicle); else showCliff(teaser, r.beat); }};
  advance();
}
$("#vn").onclick=advance;
$("#freego").onclick=(e)=>{e.stopPropagation(); const v=$("#freein").value.trim(); if(v){$("#freein").value="";choose(v);} };
$("#freein").onclick=e=>e.stopPropagation();

// ---------- location label ----------
function showLocLabel(name){ const el=$("#loclabel"); if(!el) return;
  el.textContent=name||""; el.classList.add("on");
  clearTimeout(el._t); el._t=setTimeout(()=>el.classList.remove("on"), 2600);
}

// ---------- props (extra agency: tap an object to reveal it) ----------
// pick a simple item glyph from the prop name so each prop reads as an object, not a text badge
// map a prop name to a Phosphor icon (vector icon library, not emoji)
const PROP_GLYPHS=[
  [/phone|cell|text|call|message/,"device-mobile"],[/letter|note|envelope|card/,"envelope"],[/photo|picture|polaroid|image|portrait/,"image"],
  [/ring|engagement|wedding/,"diamond"],[/key|lock/,"key"],[/knife|blade/,"knife"],[/gun|pistol|weapon/,"skull"],
  [/pill|drug|medicine|vial/,"pill"],[/money|cash|cheque|check|bill|envelope of/,"money"],[/wine|glass|drink|bottle|champagne/,"wine"],
  [/book|journal|diary|ledger|file|document|contract|paper/,"book"],[/flower|rose|bouquet/,"flower"],
  [/car|keys?$/,"car"],[/watch|clock|time/,"clock"],[/necklace|jewel|pendant|locket/,"sparkle"],
  [/perfume|scent/,"spray-bottle"],[/laptop|computer|screen/,"laptop"],[/usb|drive|disk/,"floppy-disk"],[/pregnan|test/,"baby"],
  [/dress|coat|scarf|clothes|gown/,"dress"],[/cigarette|smoke|lighter/,"cigarette"]
];
function propIcon(p){ const n=(p.name||"").toLowerCase();
  let g="sparkle"; for(const [re,name] of PROP_GLYPHS){ if(re.test(n)){ g=name; break; } }
  return `<i class="ph ph-${g}"></i>`; }
function renderProps(props){
  const row=$("#props"); if(!row) return; row.innerHTML="";
  const list=props||[];
  list.forEach(p=>{ const chip=document.createElement("button"); chip.className="propchip";
    chip.innerHTML=`<span class="pg">${propIcon(p)}</span><span class="pn">${p.name||"item"}</span>`;
    chip.onclick=(e)=>{ e.stopPropagation(); openProp(p); }; row.appendChild(chip); });
  row.style.display=list.length?"flex":"none";
}
function openProp(p){ $("#propname").textContent=p.name||""; $("#propreveal").textContent=p.reveal||p.desc||"";
  // a consequential prop carries an `option`: examining it unlocks a new choice for this episode's decision
  const note=$("#propunlock");
  if(p.option){ note.innerHTML=`New option unlocked: <b>${p.option}</b>`; note.style.display="block"; addUnlocked(p.option); }
  else { note.textContent=""; note.style.display="none"; }
  $("#propoverlay").classList.add("on"); }
$("#propclose").onclick=()=>$("#propoverlay").classList.remove("on");

// ---------- cast drawer ----------
function renderCast(){
  const list=$("#castlist"); list.innerHTML="";
  (STATE.characters||[]).forEach(c=>{
    const el=document.createElement("div"); el.className="drow";
    el.innerHTML=`${figureHTML(c)}<div><div class="nm">${c.name}</div><div class="role">${roleLabel(c.role)}</div>
      <div class="st">${c.status||""}</div></div>`;
    list.appendChild(el);
  });
}
$("#castbtn").onclick=()=>{ renderCast(); $("#castdrawer").classList.add("on"); };
$("#castclose").onclick=()=>$("#castdrawer").classList.remove("on");

// ---------- under the hood ----------
function fillHood(tr){ if(!tr){ $("#hoodbody").innerHTML="(no trace yet)"; return; }
  const cont=tr.continuity||{}, crit=tr.critic||{}; const c=tr.citation;
  $("#hoodbody").innerHTML=
    `<b>Agents this episode:</b> ${(tr.agents_called||[]).join(", ")}<br>`+
    `<b>Event:</b> ${tr.category} (intensity ${tr.intensity}) · regenerations ${tr.regenerations}<br>`+
    `<b>Continuity:</b> ${cont.ok?"ok":"flagged"}${cont.reason?": "+cont.reason:""}<br>`+
    `<b>Drama Doctor:</b> ${crit.ok?"ok":"flagged"}${crit.reason?": "+crit.reason:""}<br>`+
    `<b>Open threads:</b> ${(tr.open_threads||[]).join(" · ")||"-"}`+
    (c?`<div class="cite"><b style="font-family:Geist">grounded in [${c[0]}]</b><br>${c[1]}…</div>`:"");
}
$("#hoodbtn").onclick=()=>{ fillHood(CURTRACE); $("#hood").classList.add("on"); };
$("#hoodclose").onclick=()=>$("#hood").classList.remove("on");

// ---------- cliffhanger interstitial ----------
function showCliff(teaser, nextBeat){
  $("#cliffteaser").textContent=teaser||"What happens next?";
  $("#cliffepi").textContent=`Episode ${nextBeat.episode_no} of 36`;
  show2("cliff");
  $("#cliff").onclick=()=>{ show2("player"); renderBeat(nextBeat); };
}

// ---------- finale ----------
function showEnd(ch){ ch=ch||{};
  try{ localStorage.removeItem('tm_sid'); }catch(e){}
  const M=["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"];
  const poster=(STATE&&STATE.show&&STATE.show.poster)?`<img class="poster" src="${STATE.show.poster}">`:"";
  const frames=(ch.frames||[]).map((f,i)=>`<div class="fr"><div class="m">${M[i]||""}</div><div class="t">${f}</div></div>`).join("");
  const rels=(ch.relationships||[]).map(r=>`<div class="rel"><b>${r.name}</b>: ${r.status}. <span style="color:var(--dim)">${r.line}</span></div>`).join("");
  const thr=(ch.threads||[]).map(t=>`<div class="thr">• ${t.title}: ${t.outcome}. ${t.line}</div>`).join("");
  $("#card").innerHTML=`<div class="fcard">${poster}<div class="kk">Season finale</div>
    <h2>${ch.title||"Your Season"}</h2>${frames}
    <div style="margin-top:14px" class="kk">Where you left them</div>${rels}
    ${thr?`<div style="margin-top:12px" class="kk">The threads</div>${thr}`:""}
    <button class="cta" style="margin-top:20px" onclick="location.reload()">New show</button></div>`;
  show2("end");
}

// ---------- splash ----------
// branded splash on first load; waits for the player to tap to continue (no auto-advance)
function showSplash(){
  show2("splash"); let done=false;
  const go=()=>{ if(done) return; done=true; showQuestionnaire(); };
  $("#splash").onclick=go;
}

// ---------- startup ----------
// resume an in-progress session if one is stored (skips the splash); otherwise splash -> catalog
async function init(){
  let sid=null; try{ sid=localStorage.getItem('tm_sid'); }catch(e){}
  if(sid){
    try{ const r=await get(`/api/session/${sid}`);
      if(r && r.beat && !r.ended){ SID=r.session_id; STATE=r.state; CURBEAT=r.beat;
        if(!app) await initScene(); show2("player"); renderBeat(r.beat); return; }
    }catch(e){}
    try{ localStorage.removeItem('tm_sid'); }catch(e){}
  }
  showSplash();
}
init();
