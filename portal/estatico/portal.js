/* ANALISA Pareceres, telas da etapa 1 (bloco 1.3).
   Só desenha o estado que o servidor devolve (portal/servico.py) e manda as
   ações. Nenhuma regra de negócio mora aqui: travas, sugestões e o parecer
   montado vêm prontos. */
'use strict';

const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
const n2 = x => x == null ? '' : Number(x).toLocaleString('pt-BR', {minimumFractionDigits: 2, maximumFractionDigits: 2});
const LOGO = '<svg viewBox="1511 542 1426 1429" role="img" aria-label="Banco do Brasil"><g fill="#002060" fill-rule="evenodd"><path d="M1517 1020.17 2225.49 542 2937 1020.17 2089.24 1574 1949.96 1480.18 2628.17 1026.22 2210.35 750.821 2013.55 874.903 2155.85 977.801 1810.69 1210.83Z"/><path d="M2349.67 929 1514 1489.38 2225.53 1971 2931 1492.41 2637.31 1298.55 2289.11 1531.78 2434.44 1631.74 2234.61 1761.99 1819.81 1486.35 2495 1025.93Z"/><path d="M1656.01 1677 1798 1770.99 1511 1962 1514.02 1777.05Z"/><path d="M2649 742 2934 548 2930.97 738.969 2791.5 839Z"/></g></svg>';

let tt;
const toast = m => { const t = $('#toast'); t.textContent = m; t.classList.add('on'); clearTimeout(tt); tt = setTimeout(() => t.classList.remove('on'), 4200); };

/* ---------- estado da página ---------- */
const P = {tela: 'lista', id: null, est: null, aba: 'Dados da operação', editando: null, corrigindo: null, filtro: 'todos'};
const rascunho = {};      // chave do campo -> último valor digitado
const timers = {};        // chave -> timer do salvamento automático

/* ---------- conversa com o servidor ---------- */
async function api(caminho, opcoes = {}) {
  const r = await fetch(caminho, {
    method: opcoes.metodo || 'GET',
    headers: {'X-Portal': '1', ...(opcoes.tipo ? {'Content-Type': opcoes.tipo} : {})},
    body: opcoes.corpo,
  });
  const dados = await r.json().catch(() => ({erro: 'resposta inválida do portal'}));
  if (!r.ok) throw new Error(dados.erro || `erro ${r.status}`);
  return dados;
}

function salvo(texto, erro = false) {
  $$('.salvo').forEach(s => { s.textContent = texto; s.classList.toggle('erro', erro); });
}

async function acao(nome, dados = {}) {
  salvo('Salvando…');
  try {
    P.est = await api(`/api/analises/${P.id}/${nome}`, {metodo: 'POST', tipo: 'application/json', corpo: JSON.stringify(dados)});
    salvo('Salvo');
    desenhar();
    return true;
  } catch (e) {
    salvo('Não salvou', true);
    toast(e.message);
    return false;
  }
}

/* salva enquanto digita; a tela redesenha sem perder o que está sendo escrito */
function digitando(chave, envio) {
  clearTimeout(timers[chave]);
  salvo('Digitando…');
  timers[chave] = setTimeout(() => { delete timers[chave]; envio(); }, 700);
}

/* ---------- navegação ---------- */
const TELAS = [['lista', 'Minhas análises'], ['analise', 'Análise individual'], ['mapa', 'Mapas'], ['parecer', 'Parecer']];

function ir(tela) {
  if (tela !== 'lista' && !P.est) tela = 'lista';
  P.tela = tela;
  const endereco = tela === 'lista' ? '#/' : tela === 'mapa' ? `#/mapa/${P.id}/${M.fig}` : `#/${tela}/${P.id}`;
  if (location.hash !== endereco) history.replaceState(null, '', endereco);
  $$('.tela').forEach(t => t.classList.toggle('on', t.id === 't-' + tela));
  desenhar();
  window.scrollTo(0, 0);
  if (tela === 'mapa') carregarMapa();  // mapa.js; relido a cada entrada, porque o caso pode ter mudado
}

function desenharNav() {
  $('#nav').innerHTML = '<p>Analista</p>' + TELAS.map(([id, nome]) =>
    `<button data-ir="${id}"${P.tela === id ? ' aria-current="page"' : ''}${id !== 'lista' && !P.est ? ' disabled' : ''}>${nome}</button>`).join('');
}

function desenhar() {
  const foco = document.activeElement, chave = foco?.dataset?.chave, ini = foco?.selectionStart, fim = foco?.selectionEnd;
  desenharNav();
  if (P.tela === 'lista') desenharLista();
  if (P.tela === 'analise' && P.est) desenharAnalise();
  if (P.tela === 'parecer' && P.est) desenharParecer();
  if (P.tela === 'mapa' && P.est && P.mapa) desenharMapa();
  if (chave) {  // devolve o foco e o que foi digitado depois do último envio
    const novo = document.querySelector(`[data-chave="${CSS.escape(chave)}"]`);
    if (novo) {
      if (chave in rascunho && timers[chave] && novo.value !== rascunho[chave]) novo.value = rascunho[chave];
      novo.focus();
      try { novo.setSelectionRange(ini, fim); } catch (_) { /* select */ }
    }
  }
}

/* ---------- minhas análises ---------- */
let lista = [];

async function carregarLista() {
  try { lista = await api('/api/analises'); } catch (e) { toast(e.message); }
  desenharLista();
}

function desenharLista() {
  $('#linhasLista').innerHTML = lista.length ? lista.map(a => `<tr class="clic" data-abrir="${a.id}">
      <td><b>${esc(a.operacao)}</b></td><td>${a.dependencia ? esc(a.dependencia) : '<span class="mut">não veio</span>'}</td>
      <td>${esc(a.operacao_sisbb)}</td><td>${esc(a.modelo)} <span class="mut peq">v${esc(a.versao)}</span></td>
      <td>${a.entendimento ? esc(a.entendimento) : '<span class="mut">a escolher</span>'}</td>
      <td class="n">${a.avaliados} de ${a.itens}</td>
      <td>${a.pode_enviar ? '<span class="ch ok">Pronta</span>' : '<span class="ch esp">Em andamento</span>'}</td>
      <td class="peq">${esc(a.atualizada_em.replace('T', ' '))}</td></tr>`).join('')
    : '<tr><td colspan="8" class="vazio">Nenhuma análise ainda. As telas Análise individual, Mapas e Parecer abrem depois que um caso entra aqui: pela captura acima, com o número único, a proposta ou a operação, ou pelo arquivo do caso gerado no ANALISA.</td></tr>';
}

async function abrirArquivo(arquivo) {
  if (!arquivo) return;
  try {
    const texto = await arquivo.text();
    const r = await api('/api/analises', {metodo: 'POST', tipo: 'application/json', corpo: texto});
    if (r.mesma_operacao.length) toast(`Já havia ${r.mesma_operacao.length} análise(s) desta operação. Esta é uma nova.`);
    await abrir(r.id);
  } catch (e) { toast(e.message); }
}

/* ---------- captura pelo portal (bloco 1.8) ---------- */
/* A senha sai do campo direto para o POST e o campo é limpo: não fica em P,
   nem no endereço, nem no armazenamento do navegador. */
const CAP = {id: null, timer: null, estado: null};
const SITUACAO_CAP = {rodando: 'Capturando', pronta: 'Pronta', falhou: 'Não terminou'};
const tempo = s => s >= 60 ? `${Math.floor(s / 60)} min ${String(Math.round(s % 60)).padStart(2, '0')} s` : `${Math.round(s)} s`;

/* buscar por número único, proposta ou operação (1.8.9): o portal acha o número único */
const BUSCA_CAP = {
  unico: ['Número único da operação', '17 dígitos'],
  proposta: ['Número da proposta', 'só os números'],
  cop: ['Operação COP', 'só os números'],
  xer: ['Operação XER', 'só os números'],
};

function tipoDaBusca() {
  const tipo = $('#capTipo').value, [rotulo, dica] = BUSCA_CAP[tipo] || BUSCA_CAP.unico;
  $('#capNumeroRot').textContent = rotulo;
  $('#capNumero').placeholder = dica;
  const xer = tipo === 'xer';
  $('#capAgenciaCx').classList.toggle('oculto', !xer);
  $('#capAgencia').required = xer;
}

async function iniciarCaptura(ev) {
  ev.preventDefault();
  const senha = $('#capSenha');
  const tipo = $('#capTipo').value;
  const corpo = JSON.stringify({numero: $('#capNumero').value, car_novo: $('#capCar').value,
    tipo, agencia: tipo === 'xer' ? $('#capAgencia').value : '',
    usuario: $('#capUsuario').value, senha: senha.value});
  senha.value = '';
  $('#capIniciar').disabled = true;
  try {
    acompanhar(await api('/api/capturas', {metodo: 'POST', tipo: 'application/json', corpo}));
  } catch (e) { toast(e.message); $('#capIniciar').disabled = false; }
}

function acompanhar(cap) {
  const terminou = CAP.estado?.id === cap.id && CAP.estado.situacao === 'rodando';
  CAP.id = cap.id; CAP.estado = cap;
  desenharCaptura();
  clearTimeout(CAP.timer);
  $('#capIniciar').disabled = cap.situacao === 'rodando';
  if (cap.situacao === 'rodando') { CAP.timer = setTimeout(consultarCaptura, 1500); return; }
  if (terminou && cap.situacao === 'pronta' && cap.analise_id) {
    if (cap.mesma_operacao.length) toast(`Já havia ${cap.mesma_operacao.length} análise(s) deste número único. Esta é uma nova.`);
    carregarLista();
    if (P.tela === 'lista') abrir(cap.analise_id);
  }
}

async function consultarCaptura() {
  try { acompanhar(await api(`/api/capturas/${CAP.id}`)); }
  catch (e) { toast(e.message); CAP.timer = setTimeout(consultarCaptura, 4000); }
}

function desenharCaptura() {
  const c = CAP.estado, caixa = $('#capAndamento');
  if (!c) { caixa.innerHTML = ''; return; }
  const ch = c.situacao === 'pronta' ? 'ok' : c.situacao === 'falhou' ? 'nao' : 'esp';
  const quem = c.busca
    ? `${esc(c.busca)}${c.numero_unico ? ` → número único ${esc(c.numero_unico)}` : ''}`
    : `Número único ${esc(c.numero_unico)}`;
  caixa.innerHTML = `<div class="linha"><b class="flex1">${quem}${c.car_novo ? ` · CAR novo ${esc(c.car_novo)}` : ''}</b>
      <span class="ch ${ch}">${SITUACAO_CAP[c.situacao] || esc(c.situacao)}</span><span class="peq mut">${tempo(c.segundos)}</span></div>
    ${c.achado ? `<p class="peq mut">Achado no COP: ${esc(c.achado)}</p>` : ''}
    <ol class="passos">${c.passos.map(p => `<li data-s="${esc(p.situacao)}"><span class="ic" aria-label="${esc(p.situacao)}"></span>
      <span>${esc(p.titulo)}</span><span class="t">${p.situacao === 'ok' || p.situacao === 'falhou' ? tempo(p.segundos) : p.situacao === 'rodando' ? 'rodando' : ''}</span>
      ${p.detalhe ? `<span class="d">${esc(p.detalhe)}</span>` : ''}</li>`).join('')}</ol>
    ${c.erro ? `<p class="cap-fim"><b>${esc(c.erro)}</b></p>` : ''}
    ${c.avisos.map(a => `<p class="cap-fim peq">${esc(a)}</p>`).join('')}
    ${c.analise_id ? `<p class="cap-fim"><button class="btn s" type="button" data-abrir="${esc(c.analise_id)}">Abrir a análise</button></p>` : ''}`;
}

/* ao recarregar a página, mostra a última captura: a que roda, ou como a anterior terminou */
async function retomarCaptura() {
  try {
    const ultima = (await api('/api/capturas'))[0];
    if (ultima) acompanhar(ultima);
  } catch (_) { /* portal antigo, sem captura */ }
}

function recapturar() {
  const car = (P.est?.campos || []).find(c => c.id === 'car_novo')?.valor || '';
  $('#capTipo').value = 'unico'; tipoDaBusca();
  $('#capNumero').value = P.est?.operacao || '';
  $('#capCar').value = /^[A-Z]{2}-\d{7}-/.test(car) ? car : '';
  ir('lista');
  ($('#capUsuario').value ? $('#capCar') : $('#capUsuario')).focus();
  toast('Confira o CAR novo e digite a senha do SAS. A captura abre uma análise nova.');
}

async function abrir(id, tela = 'analise') {
  try {
    P.est = await api(`/api/analises/${id}`);
    P.id = id; P.editando = null; P.corrigindo = null; P.mapa = null;
    salvo('');
    ir(tela);
  } catch (e) { toast(e.message); ir('lista'); }
}

/* ---------- análise individual ---------- */
const CHIP_PREENCH = {automatico: 'auto', parcial: 'parc', analista: 'anal', falta_consulta: 'esp'};
const CHIP_CAMPO = {capturado: 'auto', calculado: 'auto', manual: 'anal', nao_veio: 'nao', corrigido: 'esp'};
const SITUACOES = ['Conforme', 'Não conforme', 'Pendente', 'Não se aplica'];
const abertos = new Set();

function falta(i) { return !i.situacao || (i.pede_explicacao && !i.explicacao.trim()); }

/* Filtros do checklist: [id, rótulo, o item entra?] */
const FILTROS = [
  ['todos', 'Todos', () => true],
  ['falta', 'Falta avaliar ou explicar', falta],
  ['nao_avaliado', 'Não avaliado', i => !i.situacao],
  ...['Conforme', 'Não conforme', 'Pendente', 'Não se aplica'].map(s => [s, s, i => i.situacao === s]),
];

/* O topo: como o analista acha a operação no Sisbb. Copiar ajuda a colar na transação. */
const IDENT = [['dependencia', 'Dependência'], ['numero_unico', 'Número único'], ['operacao', 'Operação'], ['ref_bacen', 'Referência Bacen']];

function desenharIdent() {
  const id = P.est.identificacao || {};
  $('#ident').innerHTML = IDENT.map(([k, rot]) => {
    const c = id[k], v = c?.valor || '';
    const copia = v && k !== 'dependencia' ? (v.match(/\d[\d./-]*/g) || []).sort((a, b) => b.length - a.length)[0] : '';
    return `<div class="id-card${k === 'dependencia' ? ' forte' : ''}"><span class="id-rot">${rot}</span>
      <span class="id-val">${v ? esc(v) : '<span class="falta">não veio</span>'}</span>
      <span class="id-fonte">${c ? esc(c.fonte) + (c.observacao ? ` · ${esc(c.observacao)}` : '') : 'a captura ainda não traz (prova 0.6.4)'}</span>
      ${copia ? `<button class="btn s x id-copiar" data-copiar="${esc(copia)}" aria-label="Copiar ${rot}">Copiar</button>` : ''}</div>`;
  }).join('');
}

function desenharAnalise() {
  const e = P.est;
  const dep = e.identificacao?.dependencia?.valor;
  $('#anTitulo').textContent = `Número único ${e.operacao}`;
  $('#anSub').textContent = `${dep ? `Dependência ${dep}. ` : ''}${e.modelo.nome}, modelo v${e.modelo.versao}. Captura ${e.captura.modelo} v${e.captura.versao}, em ${e.captura.executada_em.replace('T', ' ')}.`;
  desenharIdent();
  const {avaliados, total} = e.progresso;
  $('#progTxt').textContent = `${avaliados} de ${total} itens avaliados`;
  $('#progBar').style.width = (100 * avaliados / total) + '%';

  const filtro = FILTROS.find(f => f[0] === P.filtro) || FILTROS[0];
  $('#filtros').innerHTML = FILTROS.map(([id, rot, entra]) => {
    const n = e.itens.filter(entra).length;
    return `<button class="filtro" data-filtro="${esc(id)}" aria-pressed="${id === filtro[0]}"${n || id === 'todos' ? '' : ' disabled'}>${esc(rot)} <b>${n}</b></button>`;
  }).join('');
  const grupos = [...new Set(e.itens.map(i => i.grupo))];
  $('#checklist').innerHTML = grupos.map(g => {
    const itens = e.itens.filter(i => i.grupo === g && filtro[2](i));
    if (!itens.length) return '';
    return `<div class="painel grupo"><h2>${esc(g)}</h2>${itens.map(item).join('')}</div>`;
  }).join('') || `<div class="painel vazio">Nenhum item em “${esc(filtro[1])}”.</div>`;
  desenharCaso();
}

function item(i) {
  const aberto = abertos.has(i.id) || i.explicacao || i.pede_explicacao || i.preenchimento === 'analista';
  const sug = i.sugestao ? `<div class="sug"><span>Sugestão do sistema: <b>${esc(i.sugestao.situacao)}</b>. ${esc(i.sugestao.motivo)}</span>${!i.situacao ? `<button class="btn s" data-aceita="${i.id}" data-sit="${esc(i.sugestao.situacao)}">Aceitar</button>` : ''}</div>` : '';
  const chave = 'exp:' + i.id;
  return `<div class="item" data-st="${esc(i.situacao)}">
    <div class="tit"><b>${esc(i.nome)}</b><span class="ch ${CHIP_PREENCH[i.preenchimento]}">${esc(i.preenchimento_rotulo)}</span></div>
    <p class="ev">${esc(i.orientacao)}</p>${sug}
    <div class="pe"><span class="mut">Fonte: ${esc(i.fonte)}</span>
      ${aberto ? '' : `<button class="btn s x" data-abre="${i.id}">Escrever explicação</button>`}
      <select data-sit-item="${i.id}" aria-label="Situação de ${esc(i.nome)}">${['', ...SITUACOES].map(o => `<option value="${o}"${o === i.situacao ? ' selected' : ''}>${o || 'Não avaliado'}</option>`).join('')}</select></div>
    ${aberto ? `<div class="nota"><label class="c" for="e-${i.id}">Explicação do analista${i.pede_explicacao ? ', obrigatória neste caso' : ''}</label>
      <textarea class="escreve" id="e-${i.id}" data-chave="${chave}" data-exp="${i.id}" rows="2" placeholder="O que você verificou, em qual documento e em que data">${esc(chave in rascunho && timers[chave] ? rascunho[chave] : i.explicacao)}</textarea>
      ${i.situacao === 'Pendente' ? `<p class="mut peq">Vai para o parecer, em “${esc(i.secao)}”.</p>`
        : `<label class="linha peq"><input type="checkbox" data-levar="${i.id}"${i.levar_ao_parecer ? ' checked' : ''}> Levar ao parecer, em “${esc(i.secao)}”</label>`}</div>` : ''}
  </div>`;
}

const ABAS = ['Dados da operação', 'Mensagens do RCO', 'Glebas e CAR', 'Imagens', 'Avisos e pendências', 'Histórico'];

/* Os seis painéis em cards, todos à vista, cada um com o resumo; o escolhido abre embaixo. */
function resumo(a) {
  const e = P.est, plural = (n, um, varios) => `${n} ${n === 1 ? um : varios}`;
  if (a === 'Dados da operação') {
    const faltam = e.campos.filter(c => !c.valor).length;
    return [plural(e.campos.length, 'dado', 'dados'), faltam ? [`${faltam} sem valor`, 'nao'] : ['todos com valor', 'ok']];
  }
  if (a === 'Mensagens do RCO') {
    const inc = e.mensagens.find(m => m.inclusao);
    return [plural(e.mensagens.length, 'mensagem', 'mensagens'), inc ? [`inclusão ${inc.data_hora.slice(0, 10)}`, 'auto'] : ['sem inclusão', 'nao']];
  }
  if (a === 'Glebas e CAR') return [`${plural(e.glebas.length, 'gleba', 'glebas')} · ${plural(e.cars.length, 'CAR', 'CARs')}`, null];
  if (a === 'Imagens') {
    const sem = e.figuras.filter(f => !f.legenda.trim()).length;
    return [plural(e.figuras.length, 'imagem', 'imagens'), sem ? [`${sem} sem legenda`, 'nao'] : null];
  }
  if (a === 'Avisos e pendências') {
    const n = e.avisos.length + e.pendencias.length;
    return [`${plural(e.avisos.length, 'aviso', 'avisos')} · ${plural(e.pendencias.length, 'pendência', 'pendências')}`, n ? ['ver', 'esp'] : ['nada', 'ok']];
  }
  const ult = e.historico[e.historico.length - 1];
  return [ult ? ult.o_que : 'sem registro', ult ? [ult.quando.slice(11, 16), 'neu'] : null];
}

function desenharCaso() {
  $('#cardsCaso').innerHTML = ABAS.map(a => {
    const [txt, chip] = resumo(a);
    return `<button class="card" data-aba="${a}" aria-pressed="${a === P.aba}"><b>${a}</b><span>${esc(txt)}</span>${chip ? `<span class="ch ${chip[1]}">${esc(chip[0])}</span>` : ''}</button>`;
  }).join('');
  const html = {
    'Dados da operação': abaDados, 'Mensagens do RCO': abaMensagens, 'Glebas e CAR': abaGlebas,
    'Imagens': abaImagens, 'Avisos e pendências': abaAvisos, 'Histórico': abaHistorico,
  }[P.aba]();
  $('#caso').innerHTML = `<h2 class="card-tit">${esc(P.aba)}</h2>${html}`;
}

function abaDados() {
  const linhas = P.est.campos.map(c => {
    const corrigindo = P.corrigindo === c.id;
    const pede = ['capturado', 'calculado', 'corrigido'].includes(c.situacao);
    const botao = corrigindo ? '' : `<button class="btn s x" data-corrigir="${c.id}">${pede ? 'Corrigir' : 'Informar'}</button>`;
    return `<div class="dado">
      <div class="linha"><span class="dado-rot">${esc(c.rotulo)}</span><span class="ch ${CHIP_CAMPO[c.situacao] || 'neu'}">${esc(c.situacao_rotulo)}</span><span class="empurra">${botao}</span></div>
      <div class="dado-val">${c.valor ? esc(c.valor) : '<span class="falta">não veio</span>'}</div>
      <div class="peq mut">${esc(c.fonte)}${c.observacao ? ` · ${esc(c.observacao)}` : ''}</div>
      ${c.situacao === 'corrigido' ? `<div class="peq mut">Original: ${esc(c.original || 'vazio')}. Motivo: ${esc(c.motivo)} <button class="btn s x" data-restaurar="${c.id}">Voltar ao original</button></div>` : ''}
      ${c.situacao === 'manual' && c.motivo ? `<div class="peq mut">${esc(c.motivo)}</div>` : ''}
      ${corrigindo ? `<div class="corr"><input type="text" id="corrValor" value="${esc(c.valor)}" aria-label="Novo valor">
        <input type="text" id="corrMotivo" placeholder="${pede ? 'Motivo, obrigatório' : 'De onde veio (opcional)'}" aria-label="Motivo">
        <span class="linha"><button class="btn s" data-corr-ok="${c.id}">Gravar</button><button class="btn s x" data-corr-nao="1">Cancelar</button></span></div>` : ''}
    </div>`;
  }).join('');
  return `<p class="mut peq">Cada dado mostra de onde veio. Corrigir um dado capturado exige o motivo, e o original fica guardado.</p>
    <div class="dados">${linhas}</div>`;
}

function abaMensagens() {
  const m = P.est.mensagens;
  if (!m.length) return '<p class="vazio">A captura não trouxe mensagens do RCO.</p>';
  return `<p class="mut peq">Da mais antiga para a mais nova. A inclusão traz o CAR e a gleba da contratação. “Respondida” só diz que o Bacen respondeu, não que aceitou.</p>
    <div class="rol"><table class="msgs"><thead><tr><th>Mensagem RCO</th><th>Data e hora</th><th>Gleba utilizada</th><th class="sec">Tipo · estado</th></tr></thead>
    ${m.map(x => `<tbody><tr><td><b class="msg-cod">${esc(x.codigo)}</b>${x.inclusao ? ' <span class="ch auto">inclusão</span>' : ''}</td>
      <td class="nw">${esc(x.data_hora)}</td>
      <td>${x.glebas_utilizadas.map(esc).join(', ') || '<span class="mut">—</span>'}</td>
      <td class="sec">${esc(x.tipo)}<br>${x.estado ?? ''}${x.estado_texto ? ` ${esc(x.estado_texto.toLowerCase())}` : ''}</td></tr>
      <tr class="car-linha"><td colspan="4"><span class="car-rot">CAR</span>${x.cars.map(c => `<span class="car">${esc(c)}</span>`).join(' ') || '<span class="mut">sem CAR</span>'}</td></tr></tbody>`).join('')}
    </table></div>`;
}

function medida(x) {
  return x ? `<b>${n2(x.percentual)}%</b> <span class="peq mut">${n2(x.dentro_ha)} de ${n2(x.total_ha)} ha</span>` : '<span class="mut">sem cálculo</span>';
}

function abaGlebas() {
  const e = P.est;
  const glebas = e.glebas.length ? `<div class="rol"><table><thead><tr><th>Utilização</th><th>Gleba</th><th>Dentro do CAR na contratação</th><th>Dentro do CAR hoje</th></tr></thead><tbody>
    ${e.glebas.map(g => `<tr><td>${esc(g.utilizacao)}${g.vigente ? '' : ' <span class="ch neu">só no histórico</span>'}</td><td>${esc(g.gleba) || '<span class="mut">não achada</span>'}</td>
      <td>${medida(g.contratacao)}</td><td>${medida(g.hoje)}</td></tr>`).join('')}</tbody></table></div>` : '<p class="vazio">Sem gleba no caso.</p>';
  const cars = e.cars.map(c => `<h3>${esc(c.codigo)} <span class="ch ${c.papel === 'contratacao' ? 'auto' : 'parc'}">${c.papel === 'contratacao' ? 'na contratação' : c.papel === 'atual' ? 'na operação hoje' : 'novo'}</span></h3>
    ${c.versoes.length ? `<div class="rol"><table><thead><tr><th>Início</th><th>Fim</th><th>Situação</th><th class="n">Área (ha)</th></tr></thead><tbody>
    ${c.versoes.map(v => `<tr><td>${esc(v.inicio)}</td><td>${esc(v.fim) || '<span class="mut">vale</span>'}</td><td>${esc(v.situacao)}</td><td class="n">${n2(v.area_ha)}</td></tr>`).join('')}</tbody></table></div>`
    : '<p class="mut peq">Sem versões no Oracle.</p>'}`).join('');
  return `<p class="mut peq">Todo percentual traz a área da gleba. Nenhum percentual aprova sozinho.</p>${glebas}
    <h2>CAR</h2>${cars || '<p class="vazio">Sem CAR no caso.</p>'}
    <p class="peq"><button class="btn s" data-ir="mapa">Ver nos mapas</button></p>`;
}

function abaImagens() {
  const figs = P.est.figuras.map(f => `<figure><img src="/api/analises/${P.id}/figuras/${f.arquivo}" alt="${esc(f.legenda || 'Imagem sem legenda')}">
    <input type="text" data-chave="leg:${f.arquivo}" data-legenda="${f.arquivo}" value="${esc(f.legenda)}" placeholder="Legenda, obrigatória" aria-label="Legenda">
    <button class="btn s x rem" data-remover="${f.arquivo}">Tirar do caso</button></figure>`).join('');
  return `<div class="solta" id="soltaImg"><p><b>Cole uma imagem aqui (Ctrl+V)</b>, como um recorte de tela do Sisbb ou do SICAR, ou</p>
    <p class="linha"><label class="btn s" for="arqImg">Escolher imagem</label><input type="file" id="arqImg" accept="image/*" class="oculto" multiple></p></div>
    <div class="figs">${figs}</div>`;
}

function abaAvisos() {
  const e = P.est;
  return `<h3>Avisos da captura</h3>${e.avisos.length ? `<ul class="lista">${e.avisos.map(a => `<li class="nao">${esc(a)}</li>`).join('')}</ul>` : '<p class="mut">Nenhum.</p>'}
    <h3>Dados que faltam</h3>${e.pendencias.length ? `<ul class="lista">${e.pendencias.map(p => `<li class="nao">${esc(p)}</li>`).join('')}</ul><p class="mut peq">Informe em “Dados da operação”.</p>` : '<p class="mut">Nenhum.</p>'}`;
}

function abaHistorico() {
  const h = [...P.est.historico].reverse();
  return `<p class="mut peq">Cada mudança fica registrada. Nada se apaga.</p><ul class="lista">${h.map(x => `<li>${esc(x.o_que)}${x.item ? `: ${esc(x.item)}` : x.texto ? `: ${esc(x.texto)}` : x.campo ? `: ${esc(x.campo)}` : ''}<small>${esc(x.quando.replace('T', ' '))}</small></li>`).join('')}</ul>`;
}

/* ---------- parecer ---------- */
const CLASSE_QUEM = {analista: 'h', adaptavel: 'r', fixo: 'f', diretoria: 'v', checklist: 'h'};
const CHIP_QUEM = {analista: 'anal', adaptavel: 'mod', fixo: 'mod', diretoria: 'ok'};

function desenharParecer() {
  const e = P.est;
  $('#entendimento').innerHTML = `<option value="">Escolha o entendimento</option>` +
    e.entendimentos.map(x => `<option value="${x.id}"${x.id === e.entendimento ? ' selected' : ''}>${esc(x.titulo)}</option>`).join('');
  $('#travas').innerHTML = e.travas.map(t => `<li class="${t.ok ? 'ok' : 'nao'}">${esc(t.texto)}</li>`).join('');
  const origem = $('#verOrigem').checked;
  $('#legOrigem').classList.toggle('oculto', !origem);

  const dl = e.folha.dados.map(c => `<div><dt>${esc(c.rotulo)}</dt><dd><span data-o="a">${c.valor ? esc(c.valor) : '<span class="falta">não veio</span>'}</span></dd></div>`).join('');

  const secoes = e.parecer.map(s => {
    let corpo = s.trechos.map(trecho).join('');
    if (s.id === 'geografica') corpo = medidasDoParecer() + corpo;
    if (!s.trechos.length) corpo += `<p class="sec-vazia">${s.id === 'pendencias' ? 'Nenhuma pendência.' : 'Sem conteúdo.'}</p>`;
    return `<h2>${esc(s.titulo)}</h2>${corpo}`;
  }).join('');

  desenharMedicao();
  $('#folhaBox').innerHTML = `<article class="folha${origem ? ' origem' : ''}">
    <header>${LOGO}<div><h1>${esc(e.titulo)}</h1><p class="mut">${esc(e.modelo.nome)}</p></div></header>
    <dl>${dl}</dl>${secoes}
    <p class="rod">Minuta, ainda sem validação da Diretoria.</p></article>`;
}

/* ---------- caso real (bloco 1.6) ---------- */
function desenharMedicao() {
  const caixa = $('#medicaoBox'), m = P.est.medicao;
  if (caixa.contains(document.activeElement)) return;  // não apaga o que está sendo digitado
  caixa.innerHTML = `<h2>Caso real</h2>
    <p class="peq mut">Tempo de trabalho neste caso, contado só com a aba em uso.</p>
    <div class="num" id="medAtivo">${esc(m.ativo)}</div>
    <p class="peq">${m.telas.map(t => `${esc(t.rotulo)}: <b>${esc(t.tempo)}</b>`).join(' · ')}</p>
    <label class="c" for="medEstimativa">Do jeito de hoje, quantos minutos este parecer levaria?</label>
    <input id="medEstimativa" inputmode="numeric" autocomplete="off" value="${m.estimativa_min ?? ''}">
    <label class="c" for="medObs">O que ajudou e o que atrapalhou</label>
    <textarea id="medObs" placeholder="Sem nome de cliente nem CPF">${esc(m.observacao)}</textarea>
    <a class="btn s" href="/api/analises/${P.id}/relatorio" target="_blank" rel="noopener">Relatório em QR</a>
    <p class="peq mut">Leva o tempo e as contagens, sem texto do parecer nem nome. Números longos e CAR saem só com o final.</p>`;
}

/* Sinal de presença: a cada 30 s, só com a aba visível, em foco e usada
   nos últimos 2 minutos. O servidor conta 30 s por sinal aceito. */
let ultimaMexida = Date.now();
['pointerdown', 'keydown', 'wheel', 'input', 'scroll'].forEach(t =>
  addEventListener(t, () => { ultimaMexida = Date.now(); }, {passive: true, capture: true}));
setInterval(() => {
  if (!P.id || !['analise', 'mapa', 'parecer'].includes(P.tela)) return;
  if (document.visibilityState !== 'visible' || !document.hasFocus() || Date.now() - ultimaMexida > 120000) return;
  fetch(`/api/analises/${P.id}/sinal`, {method: 'POST', headers: {'X-Portal': '1', 'Content-Type': 'application/json'},
    body: JSON.stringify({tela: P.tela})})
    .then(r => r.ok ? r.json() : null)
    .then(d => { if (d && $('#medAtivo')) $('#medAtivo').textContent = d.ativo; })
    .catch(() => {});
}, 30000);

function medidasDoParecer() {  // a frase vem do servidor: a mesma do Word
  return P.est.folha.medidas.map(m =>
    `<div class="bloco a"><div class="cabb"><span class="ch auto">Dado capturado</span></div><p><span data-o="a">${esc(m)}</span></p></div>`).join('');
}

/* A página do parecer é A4 retrato; a da prancha, deitada. O @page não
   depende de classe, então o retrato entra só durante esta impressão. */
function imprimirParecer() {
  const estilo = Object.assign(document.createElement('style'), {id: 'paginaParecer', textContent: '@page{size:A4 portrait;margin:18mm 15mm 18mm 25mm}'});
  document.head.append(estilo);
  document.body.classList.add('so-parecer');
  window.print();
}
window.addEventListener('afterprint', () => $('#paginaParecer')?.remove());

/* Word e PDF: o servidor gera; a tela só baixa. Sem Word nem LibreOffice
   na máquina, o PDF sai pela impressão do navegador (Salvar como PDF). */
async function baixar(formato) {
  const botao = $(formato === 'docx' ? '#baixarWord' : '#baixarPdf');
  botao.disabled = true; salvo(formato === 'docx' ? 'Gerando o Word…' : 'Gerando o PDF…');
  try {
    const r = await fetch(`/api/analises/${P.id}/documento/${formato}`, {method: 'POST', headers: {'X-Portal': '1'}});
    if (!r.ok) {
      const dados = await r.json().catch(() => ({}));
      if (r.status === 503 && formato === 'pdf') {
        salvo('');
        toast('Sem Word nem LibreOffice nesta máquina. Na impressão, escolha “Salvar como PDF”.');
        imprimirParecer(); return;
      }
      throw new Error(dados.erro || `erro ${r.status}`);
    }
    const nome = (r.headers.get('Content-Disposition') || '').match(/filename="([^"]+)"/)?.[1] || `parecer.${formato}`;
    const url = URL.createObjectURL(await r.blob());
    const a = Object.assign(document.createElement('a'), {href: url, download: nome});
    document.body.append(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 10000);
    salvo('Baixado'); toast(`${nome} baixado. Nele não vai o nome de quem gerou.`);
  } catch (e) {
    salvo('Não gerou', true); toast(e.message);
  } finally { botao.disabled = false; }
}

function trecho(t) {
  if (t.tipo === 'item') {
    return `<div class="bloco h"><div class="cabb"><b>${esc(t.titulo)}</b><span class="ch anal">Vem do checklist</span>${t.situacao ? `<span class="ch neu">${esc(t.situacao)}</span>` : ''}
      <span class="ac"><button class="btn s" data-ir-item="${t.id}">Editar no checklist</button></span></div><p><span data-o="h">${esc(t.conteudo)}</span></p></div>`;
  }
  const x = P.est.textos[t.id];
  if (x.quem === 'diretoria') {
    return `<div class="bloco v"><div class="cabb"><b>${esc(x.titulo)}</b><span class="ch ok">${esc(x.quem_rotulo)}</span></div><p class="mut">A Diretoria escreve na validação.</p></div>`;
  }
  const editando = P.editando === t.id, chave = 'txt:' + t.id;
  const chip = {escrever: ['Falta escrever', 'nao'], revisar: [x.editado ? 'A revisar' : 'Texto de partida, a revisar', 'esp'], 'completar o dado que faltou': ['Falta um dado', 'nao']}[x.falta]
    || (x.quem === 'adaptavel' && x.editado ? ['Adaptado', 'esp'] : x.quem === 'analista' && x.revisado ? ['Revisado', 'ok'] : null);
  const pode = x.quem === 'analista' || x.quem === 'adaptavel';
  const acoes = pode && !editando ? `${x.quem === 'analista' && x.conteudo.trim() && !x.revisado ? `<button class="btn s x" data-correto="${t.id}">Está correto</button>` : ''}
    <button class="btn s" data-editar="${t.id}">${x.quem === 'adaptavel' ? 'Adaptar' : x.conteudo.trim() ? 'Editar' : 'Escrever'}</button>` : '';
  const o = x.quem === 'analista' || x.editado ? 'h' : 'r';
  const corpo = editando
    ? `<p class="mut peq">${esc(x.orientacao)}</p><textarea class="escreve" data-chave="${chave}" data-texto="${t.id}" aria-label="${esc(x.titulo)}">${esc(chave in rascunho && timers[chave] ? rascunho[chave] : x.conteudo)}</textarea>
       <div class="linha"><button class="btn s" data-pronto="${t.id}">Pronto</button>${x.tem_partida ? `<button class="btn s x" data-partida="${t.id}">Voltar ao texto de partida</button>` : ''}<span class="mut peq">Salva enquanto você digita</span></div>`
    : `<p>${x.conteudo.trim() ? `<span data-o="${o}">${esc(x.conteudo)}</span>` : '<span class="falta">A preencher.</span>'}</p>`;
  return `<div class="bloco ${CLASSE_QUEM[x.quem]}"><div class="cabb"><b>${esc(x.titulo)}</b><span class="ch ${CHIP_QUEM[x.quem]}">${esc(x.quem_rotulo)}</span>${chip ? `<span class="ch ${chip[1]}">${chip[0]}</span>` : ''}${acoes ? `<span class="ac">${acoes}</span>` : ''}</div>${corpo}</div>`;
}

/* ---------- eventos ---------- */
document.addEventListener('click', async ev => {
  const alvo = ev.target.closest('button, tr[data-abrir]');
  if (!alvo) return;
  const d = alvo.dataset;
  if (d.ir) return ir(d.ir);
  if (d.abrir) return abrir(d.abrir);
  if (d.recapturar) return recapturar();
  if (d.aba) { P.aba = d.aba; P.corrigindo = null; desenharCaso(); return $('#caso').scrollIntoView({block: 'nearest', behavior: 'smooth'}); }
  if (d.filtro) { P.filtro = d.filtro; return desenharAnalise(); }
  if (d.copiar) {
    try { await navigator.clipboard.writeText(d.copiar); toast(`${d.copiar} copiado.`); } catch (_) { toast('O navegador não deixou copiar.'); }
    return;
  }
  if (d.abre) { abertos.add(d.abre); desenhar(); return $(`#e-${d.abre}`)?.focus(); }
  if (d.aceita) return acao('avaliar_item', {item: d.aceita, situacao: d.sit});
  if (alvo.id === 'confAuto') return acao('confirmar_sugestoes');
  if (d.corrigir) { P.corrigindo = d.corrigir; desenharCaso(); return $('#corrValor')?.focus(); }
  if (d.corrNao) { P.corrigindo = null; return desenharCaso(); }
  if (d.corrOk) {
    if (await acao('corrigir_campo', {campo: d.corrOk, valor: $('#corrValor').value, motivo: $('#corrMotivo').value})) { P.corrigindo = null; desenharCaso(); }
    return;
  }
  if (d.restaurar) return acao('restaurar_campo', {campo: d.restaurar});
  if (d.remover) return acao('remover_figura', {arquivo: d.remover});
  if (d.editar) { P.editando = d.editar; desenhar(); return document.querySelector(`[data-texto="${d.editar}"]`)?.focus(); }
  if (d.pronto) {
    const caixa = document.querySelector(`[data-texto="${d.pronto}"]`);
    clearTimeout(timers['txt:' + d.pronto]); delete timers['txt:' + d.pronto];
    P.editando = null;
    return acao('escrever_texto', {texto: d.pronto, valor: caixa.value, pronto: true});
  }
  if (d.partida) { P.editando = null; return acao('voltar_a_partida', {texto: d.partida}); }
  if (d.correto) return acao('marcar_correto', {texto: d.correto});
  if (alvo.id === 'baixarWord') return baixar('docx');
  if (alvo.id === 'baixarPdf') return baixar('pdf');
  if (d.irItem) {
    abertos.add(d.irItem); P.filtro = 'todos'; ir('analise');
    const caixa = $(`#e-${d.irItem}`); caixa?.scrollIntoView({block: 'center'}); caixa?.focus();
  }
});

document.addEventListener('change', ev => {
  const d = ev.target.dataset;
  if (d.sitItem) return acao('avaliar_item', {item: d.sitItem, situacao: ev.target.value});
  if (d.levar) return acao('avaliar_item', {item: d.levar, levar_ao_parecer: ev.target.checked});
  if (ev.target.id === 'entendimento') return acao('escolher_entendimento', {entendimento: ev.target.value});
  if (ev.target.id === 'verOrigem') return desenharParecer();
  if (ev.target.id === 'medEstimativa') return acao('anotar_medicao', {estimativa_min: ev.target.value.trim()});
  if (ev.target.id === 'medObs') return acao('anotar_medicao', {observacao: ev.target.value});
  if (ev.target.id === 'arqCaso') { abrirArquivo(ev.target.files[0]); ev.target.value = ''; }
  if (ev.target.id === 'arqImg') { [...ev.target.files].forEach(enviarImagem); ev.target.value = ''; }
});

document.addEventListener('input', ev => {
  const d = ev.target.dataset, chave = d.chave;
  if (!chave) return;
  rascunho[chave] = ev.target.value;
  if (d.exp) digitando(chave, () => acao('avaliar_item', {item: d.exp, explicacao: rascunho[chave]}));
  if (d.texto) digitando(chave, () => acao('escrever_texto', {texto: d.texto, valor: rascunho[chave], pronto: false}));
  if (d.legenda) digitando(chave, () => acao('legendar_figura', {arquivo: d.legenda, legenda: rascunho[chave]}));
});

/* imagens: colar, arrastar ou escolher */
async function enviarImagem(arquivo) {
  if (!arquivo || !arquivo.type.startsWith('image/')) return toast('Só imagens.');
  salvo('Enviando imagem…');
  try {
    P.est = await api(`/api/analises/${P.id}/figuras`, {metodo: 'POST', tipo: arquivo.type, corpo: arquivo});
    P.aba = 'Imagens'; salvo('Salvo'); desenhar(); toast('Imagem incluída. Escreva a legenda.');
  } catch (e) { salvo('Não salvou', true); toast(e.message); }
}

document.addEventListener('paste', ev => {
  if (P.tela !== 'analise' || !P.est) return;
  const imagens = [...(ev.clipboardData?.items || [])].filter(i => i.type.startsWith('image/')).map(i => i.getAsFile());
  if (imagens.length) { ev.preventDefault(); imagens.forEach(enviarImagem); }
});

['dragover', 'dragleave', 'drop'].forEach(tipo => document.addEventListener(tipo, ev => {
  const zona = ev.target.closest?.('.solta');
  if (!zona) return;
  ev.preventDefault();
  zona.classList.toggle('ativa', tipo === 'dragover');
  if (tipo !== 'drop') return;
  const arquivos = [...ev.dataTransfer.files];
  if (zona.id === 'soltaCaso') abrirArquivo(arquivos[0]);
  else arquivos.forEach(enviarImagem);
}));

window.addEventListener('beforeunload', ev => { if (Object.keys(timers).length) { ev.preventDefault(); ev.returnValue = ''; } });

/* ---------- início: #/analise/<id>, #/mapa/<id> e #/parecer/<id> abrem direto ---------- */
/* Depois do mapa.js, que também é "defer": o DOMContentLoaded espera os dois. */
document.addEventListener('DOMContentLoaded', () => {
  const inicio = location.hash.match(/^#\/(analise|mapa|parecer)\/([0-9a-f]{16})(?:\/(contratacao|hoje|novo))?$/);
  ir('lista');
  carregarLista();
  $('#formCaptura').addEventListener('submit', iniciarCaptura);
  $('#capTipo').addEventListener('change', tipoDaBusca);
  retomarCaptura();
  if (inicio) { if (inicio[3]) M.fig = inicio[3]; abrir(inicio[2], inicio[1]); }
});
