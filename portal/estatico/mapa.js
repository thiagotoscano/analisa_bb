/* ANALISA Pareceres: mapas e prancha A4 (bloco 1.4).
   O servidor manda as figuras já em metros, num plano local com o norte para
   cima (portal/mapas.py). Aqui só se desenha: a prancha é um SVG em
   milímetros do A4 deitado, que serve para a tela, para imprimir e para
   virar PNG e entrar no parecer como figura. Sem foreignObject: com ele o
   navegador recusa transformar o desenho em imagem. */

const A4 = {w: 297, h: 210};
const QUADRO = {x: 8, y: 22, w: 200, h: 172};       // o mapa
const LADO = {x: 213, w: 76};                       // legenda, medidas e texto
const FONTE_SVG = "'Segoe UI', Arial, sans-serif";

// Cor por papel. Inline no SVG: a imagem gerada não vê o CSS da página.
const ESTILO = {
  gleba: {fill: '#FCFC30', 'fill-opacity': '.6', stroke: '#1a1a1a', 'stroke-width': '.5'},
  car_contratacao: {fill: '#465EFF', 'fill-opacity': '.10', stroke: '#465EFF', 'stroke-width': '.7'},
  car_hoje: {fill: '#D92D20', 'fill-opacity': '.07', stroke: '#D92D20', 'stroke-width': '.7', 'stroke-dasharray': '2.2 1.2'},
  car_atual: {fill: '#7B3FE4', 'fill-opacity': '.07', stroke: '#7B3FE4', 'stroke-width': '.6', 'stroke-dasharray': '1 1'},
  car_novo: {fill: '#00875A', 'fill-opacity': '.10', stroke: '#00875A', 'stroke-width': '.7'},
};
const ORDEM = ['car_contratacao', 'car_hoje', 'car_atual', 'car_novo', 'gleba'];  // gleba por cima; o da contratação, de fundo

const M = {fig: 'contratacao', ferramenta: 'nenhuma', arrasto: null};
const DISTANCIAS = 'distancias';  // em "ocultas", como uma camada: esconde as linhas de distância

const attrs = o => Object.entries(o).map(([k, v]) => `${k}="${esc(v)}"`).join(' ');
const num = x => Number(x).toLocaleString('pt-BR', {maximumFractionDigits: 0});

async function carregarMapa() {
  try { P.mapa = await api(`/api/analises/${P.id}/mapa`); } catch (e) { toast(e.message); P.mapa = null; }
  desenharMapa();
}

function figuraAtual() { return P.mapa?.figuras.find(f => f.id === M.fig); }

function prancha() {
  const p = P.mapa.pranchas[M.fig] || {};
  return {titulo: p.titulo || '', texto: p.texto || '', marcacoes: p.marcacoes || [], ocultas: p.ocultas || []};
}

function gravarPrancha(mudanca, imediato = false) {
  const atual = {...prancha(), ...mudanca};
  P.mapa.pranchas[M.fig] = atual;   // a tela já mostra; o servidor confirma
  const envio = async () => {
    salvo('Salvando…');
    try {
      const novo = await api(`/api/analises/${P.id}/gravar_prancha`, {
        metodo: 'POST', tipo: 'application/json', corpo: JSON.stringify({figura: M.fig, ...atual})});
      if (!timers['prancha']) P.mapa.pranchas = novo.pranchas;  // não desfaz o que foi digitado depois
      salvo('Salvo');
    } catch (e) { salvo('Não salvou', true); toast(e.message); }
  };
  if (imediato) { clearTimeout(timers['prancha']); delete timers['prancha']; return envio(); }
  digitando('prancha', envio);
}

/* ---------- geometria da prancha ---------- */
function transformacao(fig, pr) {
  const visiveis = fig.camadas.filter(c => !pr.ocultas.includes(c.id));
  const pts = visiveis.flatMap(c => c.aneis.flat());
  pr.marcacoes.forEach(m => pts.push([m.x, m.y]));
  if (!pts.length) return null;
  let [x0, y0, x1, y1] = [Infinity, Infinity, -Infinity, -Infinity];
  pts.forEach(([x, y]) => { x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y); });
  const dx = Math.max(x1 - x0, 50), dy = Math.max(y1 - y0, 50);   // ao menos 50 m de janela
  const s = Math.min(QUADRO.w / (dx * 1.16), QUADRO.h / (dy * 1.16));  // mm por metro, com folga
  const cx = (x0 + x1) / 2, cy = (y0 + y1) / 2;
  return {
    s, cx, cy,
    X: x => QUADRO.x + QUADRO.w / 2 + (x - cx) * s,
    Y: y => QUADRO.y + QUADRO.h / 2 - (y - cy) * s,
    de: (X, Y) => [cx + (X - QUADRO.x - QUADRO.w / 2) / s, cy - (Y - QUADRO.y - QUADRO.h / 2) / s],
  };
}

function caminho(c, t) {
  return c.aneis.map(anel => 'M' + anel.map(([x, y]) => `${t.X(x).toFixed(2)} ${t.Y(y).toFixed(2)}`).join('L') + 'Z').join('');
}

function escalaRedonda(metros) {
  const p = Math.pow(10, Math.floor(Math.log10(metros)));
  return [1, 2, 5, 10].map(k => k * p).filter(v => v <= metros).pop() || p;
}

function quebrar(texto, porLinha) {
  const linhas = [];
  String(texto || '').split('\n').forEach(par => {
    let atual = '';
    // palavra maior que a linha (o código do CAR) é partida, para não sair da folha
    par.split(/\s+/).flatMap(p => p.length > porLinha ? p.match(new RegExp(`.{1,${porLinha}}`, 'g')) : [p]).forEach(palavra => {
      if ((atual + ' ' + palavra).trim().length > porLinha && atual) { linhas.push(atual); atual = palavra; }
      else atual = (atual + ' ' + palavra).trim();
    });
    linhas.push(atual);
  });
  return linhas;
}

function textoSvg(x, y, linhas, tam, extra = '') {
  return `<text x="${x}" y="${y}" font-size="${tam}" font-family="${FONTE_SVG}" ${extra}>` +
    linhas.map((l, i) => `<tspan x="${x}" dy="${i ? tam * 1.3 : 0}">${esc(l)}</tspan>`).join('') + '</text>';
}

/* ---------- o SVG da prancha ---------- */
function svgPrancha() {
  const fig = figuraAtual(), pr = prancha(), t = transformacao(fig, pr);
  const titulo = pr.titulo || `${fig.titulo}: gleba e CAR`;
  const hoje = new Date().toLocaleDateString('pt-BR');
  const partes = [];

  partes.push(`<rect width="${A4.w}" height="${A4.h}" fill="#fff"/>`);
  // cabeçalho
  partes.push(`<svg x="8" y="6" width="11" height="11" ${LOGO.slice(4, LOGO.indexOf('>'))}>${LOGO.slice(LOGO.indexOf('>') + 1, -6)}</svg>`);
  partes.push(textoSvg(22, 11.5, [titulo], 5, 'font-weight="700" fill="#002060"'));
  const ident = [`Número único ${P.mapa.operacao}`, P.mapa.operacao_sisbb && `Operação ${P.mapa.operacao_sisbb}`,
    P.mapa.dependencia && `Dependência ${P.mapa.dependencia}`, fig.titulo].filter(Boolean).join(' · ');
  partes.push(textoSvg(22, 17, [ident], 3, 'fill="#555"'));
  partes.push(`<line x1="8" y1="19.5" x2="${A4.w - 8}" y2="19.5" stroke="#002060" stroke-width=".5"/>`);

  // mapa
  partes.push(`<defs><marker id="seta" viewBox="0 0 6 6" refX="5" refY="3" markerWidth="5" markerHeight="5" orient="auto"><path d="M0 0L6 3L0 6Z" fill="#002060"/></marker><clipPath id="corte"><rect x="${QUADRO.x}" y="${QUADRO.y}" width="${QUADRO.w}" height="${QUADRO.h}"/></clipPath></defs>`);
  partes.push(`<rect x="${QUADRO.x}" y="${QUADRO.y}" width="${QUADRO.w}" height="${QUADRO.h}" fill="#F4F6F8" stroke="#888" stroke-width=".3"/>`);
  if (t) {
    const camadas = fig.camadas.filter(c => !pr.ocultas.includes(c.id))
      .sort((a, b) => ORDEM.indexOf(a.papel) - ORDEM.indexOf(b.papel));
    partes.push(`<g clip-path="url(#corte)">`);
    camadas.forEach(c => partes.push(`<path d="${caminho(c, t)}" fill-rule="evenodd" ${attrs(ESTILO[c.papel])}/>`));
    pr.marcacoes.forEach((m, i) => {
      const X = t.X(m.x), Y = t.Y(m.y);
      const halo = 'stroke="#fff" stroke-width=".9" paint-order="stroke" fill="#1a1a1a"';
      if (m.tipo === 'ponto') partes.push(`<circle data-marca="${i}" cx="${X}" cy="${Y}" r="1.5" fill="#D92D20" stroke="#fff" stroke-width=".5"/>`);
      partes.push(`<text data-marca="${i}" x="${X + (m.tipo === 'ponto' ? 2.2 : 0)}" y="${Y + 1}" font-size="3" font-family="${FONTE_SVG}" font-weight="600" ${halo}>${esc(m.rotulo || (m.tipo === 'ponto' ? `Ponto ${i + 1}` : 'Texto'))}</text>`);
    });
    // distâncias: pontos mais próximos (tracejado) e centro a centro (seta)
    if (!pr.ocultas.includes(DISTANCIAS)) {
      const vis = new Set(camadas.map(c => c.id));
      (fig.ligacoes || []).filter(l => vis.has(l.de) && vis.has(l.para)).forEach(l => {
        const [x1, y1, x2, y2] = [t.X(l.p[0]), t.Y(l.p[1]), t.X(l.q[0]), t.Y(l.q[1])];
        const centro = l.tipo === 'centro', cor = centro ? '#002060' : '#B3261E';
        partes.push(`<line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" stroke="${cor}" stroke-width=".6"${centro ? ' marker-end="url(#seta)"' : ' stroke-dasharray="1.6 .9"'}/>`);
        if (!centro) [[x1, y1], [x2, y2]].forEach(([x, y]) => partes.push(`<circle cx="${x}" cy="${y}" r=".8" fill="${cor}"/>`));
        partes.push(`<text x="${(x1 + x2) / 2}" y="${(y1 + y2) / 2 - 1.2}" font-size="2.8" text-anchor="middle" font-family="${FONTE_SVG}" font-weight="700" stroke="#fff" stroke-width=".9" paint-order="stroke" fill="${cor}">${esc(l.valor)}</text>`);
      });
    }
    partes.push('</g>');

    // norte
    const nx = QUADRO.x + QUADRO.w - 9, ny = QUADRO.y + 4;
    partes.push(`<g><rect x="${nx - 4}" y="${ny - 1}" width="8" height="12" fill="#fff" fill-opacity=".85"/>
      <path d="M${nx} ${ny} L${nx + 2.6} ${ny + 8} L${nx} ${ny + 6.4} L${nx - 2.6} ${ny + 8} Z" fill="#1a1a1a"/>
      <text x="${nx}" y="${ny + 10.6}" font-size="2.6" text-anchor="middle" font-family="${FONTE_SVG}" font-weight="700">N</text></g>`);

    // escala gráfica e numérica (vale com a impressão em A4, sem ajuste à página)
    const metros = escalaRedonda((QUADRO.w / 4) / t.s), largura = metros * t.s;
    const ex = QUADRO.x + 4, ey = QUADRO.y + QUADRO.h - 6;
    const rotuloEsc = metros >= 1000 ? `${num(metros / 1000)} km` : `${num(metros)} m`;
    partes.push(`<g><rect x="${ex - 2}" y="${ey - 5.5}" width="${largura + 30}" height="9" fill="#fff" fill-opacity=".85"/>
      <rect x="${ex}" y="${ey}" width="${largura / 2}" height="1.4" fill="#1a1a1a"/>
      <rect x="${ex + largura / 2}" y="${ey}" width="${largura / 2}" height="1.4" fill="#fff" stroke="#1a1a1a" stroke-width=".3"/>
      <text x="${ex}" y="${ey - 1.2}" font-size="2.4" font-family="${FONTE_SVG}">0</text>
      <text x="${ex + largura}" y="${ey - 1.2}" font-size="2.4" text-anchor="middle" font-family="${FONTE_SVG}">${rotuloEsc}</text>
      <text x="${ex + largura + 3}" y="${ey + 1.4}" font-size="2.4" font-family="${FONTE_SVG}">1:${num(Math.round(1000 / t.s / 50) * 50)}</text></g>`);
  } else {
    partes.push(textoSvg(QUADRO.x + 10, QUADRO.y + 20, ['Sem geometria para desenhar nesta figura.'], 4, 'fill="#B3261E"'));
  }

  // coluna da direita: legenda, medidas, texto do analista
  let y = QUADRO.y + 3;
  partes.push(textoSvg(LADO.x, y, ['Legenda'], 3.6, 'font-weight="700" fill="#002060"')); y += 5.5;
  fig.camadas.filter(c => !pr.ocultas.includes(c.id)).sort((a, b) => ORDEM.indexOf(b.papel) - ORDEM.indexOf(a.papel)).forEach(c => {
    partes.push(`<rect x="${LADO.x}" y="${y - 2.6}" width="6" height="3.6" ${attrs({...ESTILO[c.papel], 'fill-opacity': Math.max(+ESTILO[c.papel]['fill-opacity'], .3)})}/>`);
    const linhas = [c.legenda, ...quebrar(c.rotulo.replace(/^CAR /, '').replace(/^Gleba /, 'Utilização '), 30)];
    partes.push(textoSvg(LADO.x + 8, y, linhas, 2.8));
    y += linhas.length * 3.64 + 2;
  });
  if (!pr.ocultas.includes(DISTANCIAS) && (fig.ligacoes || []).length) {
    if (fig.ligacoes.some(l => l.tipo === 'proximos')) {
      partes.push(`<line x1="${LADO.x}" y1="${y - 1}" x2="${LADO.x + 6}" y2="${y - 1}" stroke="#B3261E" stroke-width=".6" stroke-dasharray="1.6 .9"/>`);
      partes.push(textoSvg(LADO.x + 8, y, ['Distância, pontos mais próximos *'], 2.8)); y += 4.6;
    }
    if (fig.ligacoes.some(l => l.tipo === 'centro')) {
      partes.push(`<line x1="${LADO.x}" y1="${y - 1}" x2="${LADO.x + 6}" y2="${y - 1}" stroke="#002060" stroke-width=".6" marker-end="url(#seta)"/>`);
      partes.push(textoSvg(LADO.x + 8, y, ['Deslocamento, centro a centro *'], 2.8)); y += 4.6;
    }
  }
  if (pr.marcacoes.some(m => m.tipo === 'ponto')) {
    partes.push(`<circle cx="${LADO.x + 3}" cy="${y - 1}" r="1.3" fill="#D92D20"/>`);
    partes.push(textoSvg(LADO.x + 8, y, ['Marcação do analista'], 2.8)); y += 5.5;
  }

  y += 2;
  partes.push(textoSvg(LADO.x, y, ['Medidas'], 3.6, 'font-weight="700" fill="#002060"')); y += 5.5;
  fig.medidas.forEach(m => {
    const linhas = quebrar(`${m.rotulo}: ${m.valor}${m.origem.startsWith('aprox') ? '*' : ''}`, 40);
    partes.push(textoSvg(LADO.x, y, linhas, 2.8)); y += linhas.length * 3.64 + 1.4;
  });
  if (!fig.medidas.length) { partes.push(textoSvg(LADO.x, y, ['Sem medida nesta figura.'], 2.8, 'fill="#777"')); y += 4.5; }

  if (pr.texto.trim()) {
    y += 2;
    partes.push(textoSvg(LADO.x, y, ['Observação'], 3.6, 'font-weight="700" fill="#002060"')); y += 5.5;
    const linhas = quebrar(pr.texto, 40).slice(0, Math.max(0, Math.floor((QUADRO.y + QUADRO.h - y) / 3.64)));
    partes.push(textoSvg(LADO.x, y, linhas, 2.8));
  }

  // rodapé com as fontes
  const rodape = [
    `Fonte: ${P.mapa.fonte}. Áreas e percentuais calculados no Oracle; * distância por aproximação plana no portal.`,
    `Coordenadas SIRGAS 2000${P.mapa.origem ? ` (centro aprox. ${P.mapa.origem.lat.toFixed(5)}, ${P.mapa.origem.lon.toFixed(5)})` : ''}. Escala numérica válida com a impressão em A4 sem ajuste. Gerado em ${hoje} no ANALISA Pareceres.`,
  ];
  partes.push(textoSvg(8, QUADRO.y + QUADRO.h + 5.5, rodape, 2.5, 'fill="#555"'));

  return `<svg xmlns="http://www.w3.org/2000/svg" id="prancha" viewBox="0 0 ${A4.w} ${A4.h}" width="${A4.w}mm" height="${A4.h}mm" role="img" aria-label="${esc(titulo)}">${partes.join('')}</svg>`;
}

/* ---------- a tela ---------- */
function semCar(f) {
  if (f.id === 'novo') return f.camadas.some(c => c.papel === 'car_novo') ? '' : ' <span class="mut">(não informado)</span>';
  return f.camadas.some(c => c.papel !== 'gleba') ? '' : ' <span class="mut">(sem CAR)</span>';
}

function desenharMapa() {
  if (!P.mapa) { $('#mapaBox').innerHTML = '<p class="vazio">Carregando o mapa…</p>'; return; }
  const fig = figuraAtual(), pr = prancha();
  $('#abasMapa').innerHTML = P.mapa.figuras.map(f =>
    `<button role="tab" aria-selected="${f.id === M.fig}" data-fig="${f.id}">${esc(f.titulo)}${semCar(f)}</button>`).join('');
  $('#mapaBox').innerHTML = svgPrancha();
  $('#prancha').classList.toggle('mirando', M.ferramenta !== 'nenhuma');

  const ferr = [['nenhuma', 'Mover marcações'], ['ponto', 'Marcar ponto'], ['texto', 'Escrever no mapa']];
  $('#mapaLado').innerHTML = `
    <div class="painel">
      <label class="c" for="prTitulo">Título da prancha</label>
      <input type="text" id="prTitulo" data-chave="pr:titulo:${M.fig}" maxlength="200" value="${esc(pr.titulo)}" placeholder="${esc(fig.titulo)}: gleba e CAR">
      <label class="c" for="prTexto">Observação na prancha</label>
      <textarea id="prTexto" data-chave="pr:texto:${M.fig}" maxlength="3000" placeholder="O que a figura mostra, em poucas linhas">${esc(pr.texto)}</textarea>
      <p class="c">Ferramenta</p>
      <div class="linha" role="radiogroup">${ferr.map(([id, nome]) =>
        `<label class="linha peq"><input type="radio" name="ferr" value="${id}"${M.ferramenta === id ? ' checked' : ''}> ${nome}</label>`).join('')}</div>
      <p class="peq mut">${M.ferramenta === 'nenhuma' ? 'Arraste uma marcação para movê-la.' : 'Clique no mapa para incluir. O nome se edita abaixo.'}</p>
      ${pr.marcacoes.length ? `<ul class="lista marcas">${pr.marcacoes.map((m, i) => `<li class="linha">
        <span class="ch ${m.tipo === 'ponto' ? 'nao' : 'neu'}">${m.tipo === 'ponto' ? 'Ponto' : 'Texto'}</span>
        <input type="text" class="flex1" data-chave="pr:marca:${M.fig}:${i}" data-marca-rot="${i}" maxlength="120" value="${esc(m.rotulo)}" placeholder="${m.tipo === 'ponto' ? `Ponto ${i + 1}` : 'Texto'}" aria-label="Nome da marcação ${i + 1}">
        <button class="btn s x" data-marca-rem="${i}" aria-label="Tirar a marcação ${i + 1}">Tirar</button></li>`).join('')}</ul>` : ''}
    </div>
    <div class="painel"><h2>Camadas</h2>
      <ul class="lista camadas">${fig.camadas.map(c => `<li><label class="camada"><input type="checkbox" data-camada="${esc(c.id)}"${pr.ocultas.includes(c.id) ? '' : ' checked'}>
        <span class="amostra ${c.papel}"></span><span class="flex1"><b>${esc(c.legenda)}</b><small>${esc(c.rotulo)}${c.detalhe ? ` · ${esc(c.detalhe)}` : ''}</small></span></label></li>`).join('') || '<li class="mut">Nenhuma geometria nesta figura.</li>'}
        ${(fig.ligacoes || []).length ? `<li><label class="camada"><input type="checkbox" data-camada="${DISTANCIAS}"${pr.ocultas.includes(DISTANCIAS) ? '' : ' checked'}>
          <span class="amostra linha-dist"></span><span class="flex1"><b>Distâncias no mapa</b><small>${fig.ligacoes.length} ${fig.ligacoes.length === 1 ? 'linha' : 'linhas'}: pontos mais próximos e centro a centro</small></span></label></li>` : ''}
        ${P.mapa.a_combinar.map(n => `<li class="mut"><label class="camada"><input type="checkbox" disabled><span class="amostra vazia"></span><span class="flex1">${esc(n)} <span class="ch neu">a combinar</span></span></label></li>`).join('')}</ul>
      <p class="peq mut">Fonte: ${esc(P.mapa.fonte)}.</p></div>
    <div class="painel"><h2>Medidas</h2>
      <ul class="lista">${fig.medidas.map(m => `<li>${esc(m.rotulo)}: <b>${esc(m.valor)}</b><small>${esc(m.origem)}</small></li>`).join('') || '<li class="mut">Sem medida nesta figura.</li>'}</ul></div>
    ${fig.faltas.length ? `<div class="painel"><h2>O que faltou</h2><ul class="lista faltas">${fig.faltas.map(f => `<li>${esc(f)}</li>`).join('')}</ul></div>` : ''}`;
}

/* ---------- levar ao parecer: SVG -> PNG -> figura do caso ---------- */
async function pranchaEmPng() {
  const svg = $('#prancha').outerHTML;
  const url = URL.createObjectURL(new Blob([svg], {type: 'image/svg+xml'}));
  try {
    const img = new Image();
    await new Promise((ok, erro) => { img.onload = ok; img.onerror = () => erro(new Error('o navegador não desenhou a prancha')); img.src = url; });
    const escala = 200 / 25.4;  // 200 dpi
    const canvas = document.createElement('canvas');
    canvas.width = Math.round(A4.w * escala); canvas.height = Math.round(A4.h * escala);
    const ctx = canvas.getContext('2d');
    ctx.fillStyle = '#fff'; ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
    return await new Promise(ok => canvas.toBlob(ok, 'image/png'));
  } finally { URL.revokeObjectURL(url); }
}

async function levarAoParecer() {
  const fig = figuraAtual(), pr = prancha();
  salvo('Gerando a figura…');
  try {
    const antes = new Set(P.est.figuras.map(f => f.arquivo));
    const png = await pranchaEmPng();
    P.est = await api(`/api/analises/${P.id}/figuras`, {metodo: 'POST', tipo: 'image/png', corpo: png});
    const nova = P.est.figuras.find(f => !antes.has(f.arquivo));
    if (nova) {
      await acao('legendar_figura', {arquivo: nova.arquivo, legenda: pr.titulo || `${fig.titulo}: gleba e CAR`});
      toast('Prancha incluída no caso, com legenda. Ela aparece em Imagens e no parecer.');
    } else {
      salvo('Salvo'); toast('Esta prancha, igual, já estava no caso.');
    }
  } catch (e) { salvo('Não salvou', true); toast(e.message); }
}

/* ---------- eventos da tela ---------- */
function pontoNoMapa(ev) {
  const svg = $('#prancha'), pt = svg.createSVGPoint();
  pt.x = ev.clientX; pt.y = ev.clientY;
  const mm = pt.matrixTransform(svg.getScreenCTM().inverse());
  return mm;
}

document.addEventListener('click', ev => {
  if (P.tela !== 'mapa' || !P.mapa) return;
  const alvo = ev.target.closest('[data-fig],[data-marca-rem],#prImprimir,#prLevar');
  if (alvo?.dataset.fig) { M.fig = alvo.dataset.fig; history.replaceState(null, '', `#/mapa/${P.id}/${M.fig}`); return desenharMapa(); }
  if (alvo?.dataset.marcaRem) {
    const marcacoes = prancha().marcacoes.filter((_, i) => i !== +alvo.dataset.marcaRem);
    gravarPrancha({marcacoes}, true); return desenharMapa();
  }
  if (alvo?.id === 'prImprimir') { document.body.classList.add('so-prancha'); window.print(); return; }
  if (alvo?.id === 'prLevar') return levarAoParecer();

  if (M.ferramenta !== 'nenhuma' && ev.target.closest('#prancha')) {
    const mm = pontoNoMapa(ev), t = transformacao(figuraAtual(), prancha());
    if (!t || mm.x < QUADRO.x || mm.x > QUADRO.x + QUADRO.w || mm.y < QUADRO.y || mm.y > QUADRO.y + QUADRO.h) return;
    const [x, y] = t.de(mm.x, mm.y);
    const marcacoes = [...prancha().marcacoes, {x, y, tipo: M.ferramenta, rotulo: ''}];
    gravarPrancha({marcacoes}, true); desenharMapa();
    document.querySelector(`[data-marca-rot="${marcacoes.length - 1}"]`)?.focus();
  }
});

document.addEventListener('change', ev => {
  if (P.tela !== 'mapa' || !P.mapa) return;
  if (ev.target.name === 'ferr') { M.ferramenta = ev.target.value; return desenharMapa(); }
  if (ev.target.dataset.camada) {
    const id = ev.target.dataset.camada, ocultas = prancha().ocultas.filter(o => o !== id);
    if (!ev.target.checked) ocultas.push(id);
    gravarPrancha({ocultas}, true); desenharMapa();
  }
});

document.addEventListener('input', ev => {
  if (P.tela !== 'mapa' || !P.mapa) return;
  if (ev.target.id === 'prTitulo') { gravarPrancha({titulo: ev.target.value}); $('#mapaBox').innerHTML = svgPrancha(); }
  if (ev.target.id === 'prTexto') { gravarPrancha({texto: ev.target.value}); $('#mapaBox').innerHTML = svgPrancha(); }
  if (ev.target.dataset.marcaRot) {
    const i = +ev.target.dataset.marcaRot;
    const marcacoes = prancha().marcacoes.map((m, j) => j === i ? {...m, rotulo: ev.target.value} : m);
    gravarPrancha({marcacoes}); $('#mapaBox').innerHTML = svgPrancha();
  }
});

/* arrastar uma marcação */
document.addEventListener('pointerdown', ev => {
  if (P.tela !== 'mapa' || M.ferramenta !== 'nenhuma') return;
  const marca = ev.target.closest?.('#prancha [data-marca]');
  if (!marca) return;
  ev.preventDefault();
  M.arrasto = {i: +marca.dataset.marca, t: transformacao(figuraAtual(), prancha())};
});
document.addEventListener('pointermove', ev => {
  if (!M.arrasto) return;
  const mm = pontoNoMapa(ev), [x, y] = M.arrasto.t.de(mm.x, mm.y);
  // durante o arrasto o enquadramento fica parado: desenha com a transformação do início
  const pr = prancha();
  pr.marcacoes[M.arrasto.i] = {...pr.marcacoes[M.arrasto.i], x, y};
  P.mapa.pranchas[M.fig] = pr;
  const marcas = $$(`#prancha [data-marca="${M.arrasto.i}"]`), t = M.arrasto.t;
  marcas.forEach(el => {
    if (el.tagName === 'circle') { el.setAttribute('cx', t.X(x)); el.setAttribute('cy', t.Y(y)); }
    else { el.setAttribute('x', t.X(x) + (pr.marcacoes[M.arrasto.i].tipo === 'ponto' ? 2.2 : 0)); el.setAttribute('y', t.Y(y) + 1); }
  });
});
document.addEventListener('pointerup', () => {
  if (!M.arrasto) return;
  M.arrasto = null;
  gravarPrancha({marcacoes: prancha().marcacoes}, true); desenharMapa();
});
window.addEventListener('afterprint', () => document.body.classList.remove('so-prancha', 'so-parecer'));
