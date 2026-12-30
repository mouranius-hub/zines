// Galeria em profundidade: uma fila infinita de planos que anda com scroll, arraste ou setas.
const $ = s => document.querySelector(s);
const dados = JSON.parse($('#fila').textContent);
const fio = $('#fio'), cena = $('#cena'), nome = $('#nome'), lista = $('#lista'), modo = $('#modo');
const calmo = matchMedia('(prefers-reduced-motion: reduce)');
const VAO = 190, ATRAS = 2700;           // distância entre planos e até onde a fila recua
let planos = [], total = 0, pos = 0, vel = 0, foco = null, mouse = null, toque = null, ativo = false, ultimo = 0, abrindo = false;

function montar() {
  cena.replaceChildren(); planos = [];
  const base = Math.min(innerHeight * .6, innerWidth * .92, 620);
  const n = Math.max(1, Math.ceil(18 / dados.length)) * dados.length;   // repete até fechar o ciclo
  for (let i = 0; i < n; i++) {
    const d = dados[i % dados.length], el = document.createElement('div'), img = new Image();
    const h = base * Math.max(.75, Math.min(1.25, d.k)), w = h * d.r;
    el.className = 'plano';
    el.style.cssText = `width:${w}px;height:${h}px;margin:${-h / 2}px 0 0 ${-w / 2}px`;
    img.src = d.i; img.alt = ''; img.draggable = false;
    el.append(img); el.d = d; el.i = i; cena.append(el); planos.push(el);
  }
  total = n * VAO;
}
function desenhar() {
  const frente = total - Math.min(ATRAS, total * .75);
  for (const p of planos) {
    const z = (((p.i * -VAO + pos) % total) + total) % total - total + frente;   // de -ATRAS até a frente
    const fundo = z + (total - frente);
    p.style.transform = `translateZ(${z}px)`;
    p.style.opacity = Math.min(1, fundo / 500, Math.max(0, (1000 - z) / 160));
    p.style.visibility = z > 1000 ? 'hidden' : '';
  }
}
function focar(p) {
  if (p === foco) return;
  foco?.classList.remove('foco'); foco = p; p?.classList.add('foco');
  if (p) { nome.firstChild.textContent = p.d.t; nome.lastChild.textContent = p.d.d; }
}
const sob = (x, y) => document.elementFromPoint(x, y)?.closest('.plano') || null;
function quadro(t) {
  if (!ativo) return;
  const dt = Math.min(50, t - ultimo); ultimo = t;
  if (!abrindo) {
    const deriva = calmo.matches || toque || foco ? 0 : .035;
    pos += vel * dt + deriva * dt;
    vel *= Math.exp(-dt / 320);
    desenhar();
    if (mouse && !toque) focar(sob(mouse.x, mouse.y));
  }
  requestAnimationFrame(quadro);
}
function abrir(p) {
  if (abrindo) return;
  abrindo = true;
  const ir = () => location.href = p.d.u;
  if (calmo.matches) return ir();
  const de = p.getBoundingClientRect(), img = new Image();
  img.id = 'abrindo'; img.src = p.d.c; img.alt = '';
  const h = Math.min((innerHeight - 110) * .82, innerWidth * .8 / p.d.r), w = h * p.d.r;
  const x = (innerWidth - w) / 2, y = 52 + (innerHeight - 110 - h) / 2;
  img.style.cssText = `width:${w}px;height:${h}px;left:${x}px;top:${y}px`;
  document.body.append(img); document.body.classList.add('saindo');
  img.animate([
    { transform: `translate(${de.x - x}px,${de.y - y}px) scale(${de.width / w},${de.height / h})`, opacity: 0 },
    { opacity: 1, offset: .35 }, { transform: 'none' }
  ], { duration: 800, easing: 'cubic-bezier(.3,.7,.1,1)' }).finished.then(ir, ir);
}

fio.addEventListener('wheel', e => {
  e.preventDefault();
  const d = (Math.abs(e.deltaY) > Math.abs(e.deltaX) ? e.deltaY : e.deltaX) * (e.deltaMode ? 30 : 1);
  vel = Math.max(-4, Math.min(4, vel + d * .0035));
}, { passive: false });
fio.addEventListener('pointerdown', e => {
  if (e.button) return;
  fio.setPointerCapture(e.pointerId); vel = 0;
  toque = { x: e.clientX, y: e.clientY, t: e.timeStamp, longe: 0, alvo: sob(e.clientX, e.clientY) };
});
fio.addEventListener('pointermove', e => {
  if (e.pointerType === 'mouse') mouse = { x: e.clientX, y: e.clientY };
  if (!toque) return;
  const d = ((e.clientY - toque.y) - (e.clientX - toque.x)) * 1.6, dt = Math.max(1, e.timeStamp - toque.t);
  toque.longe += Math.hypot(e.clientX - toque.x, e.clientY - toque.y);
  if (toque.longe > 6) { fio.classList.add('puxando'); pos += d; vel = vel * .6 + d / dt * .4; }
  Object.assign(toque, { x: e.clientX, y: e.clientY, t: e.timeStamp });
});
const soltar = e => {
  if (!toque) return;
  const { longe, alvo, t } = toque; toque = null; fio.classList.remove('puxando');
  if (e.type === 'pointerup' && longe <= 6 && alvo) return abrir(alvo);
  if (e.timeStamp - t > 80) vel = 0;
};
fio.addEventListener('pointerup', soltar);
fio.addEventListener('pointercancel', soltar);
fio.addEventListener('pointerleave', () => { mouse = null; focar(null); });
addEventListener('keydown', e => {
  if (!ativo || abrindo) return;
  if (e.key === 'ArrowUp' || e.key === 'ArrowRight') vel = -.75;
  else if (e.key === 'ArrowDown' || e.key === 'ArrowLeft') vel = .75;
});
let espera; addEventListener('resize', () => { clearTimeout(espera); espera = setTimeout(() => ativo && montar(), 150); });
// voltar do leitor pelo botão do navegador
addEventListener('pageshow', e => { if (e.persisted) { abrindo = false; document.body.classList.remove('saindo'); $('#abrindo')?.remove(); } });

function trocar(m) {
  const g = m === 'fio';
  fio.hidden = nome.hidden = !g; lista.hidden = g;
  modo.querySelectorAll('button').forEach(b => b.setAttribute('aria-pressed', b.dataset.modo === m));
  if (g && !ativo) { ativo = true; montar(); ultimo = performance.now(); requestAnimationFrame(quadro); }
  if (!g) ativo = false;
  try { sessionStorage.modo = m; } catch {}
}
if (dados.length) {
  modo.hidden = false;
  nome.firstChild.textContent = dados[0].t; nome.lastChild.textContent = dados[0].d;
  modo.addEventListener('click', e => e.target.dataset.modo && trocar(e.target.dataset.modo));
  let m; try { m = sessionStorage.modo; } catch {}
  trocar(m === 'lista' ? 'lista' : 'fio');
}
