/* Próximas cobranças: a faixa de dias (no desenho do cell-pag) filtra a lista pelo dia escolhido.
   "Todos" mostra tudo; ao escolher um dia, as setas aparecem ao lado dele e a faixa o centraliza.
   Os cliques são tratados na página inteira (delegação), e a faixa é lida a cada clique: assim
   continua funcionando depois que o HTMX troca o painel (aba, janela de dias ou paginação).
   Sem JavaScript, cada dia é uma âncora para a seção dele. */
(function () {
  'use strict';

  var reduz = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  function faixa() { return document.querySelector('[data-faixa-dias]'); }

  function botoes(raiz) {
    return Array.prototype.slice.call(raiz.querySelectorAll(':scope > [data-dia]'));
  }

  function escolhido(raiz) {
    return raiz.querySelector(':scope > [data-dia][aria-pressed="true"]');
  }

  function criarSeta(direcao) {
    var b = document.createElement('button');
    b.type = 'button';
    b.className = 'faixa-seta';
    b.setAttribute('data-direcao', String(direcao));
    b.setAttribute('aria-label', direcao < 0 ? 'Dia anterior' : 'Próximo dia');
    b.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="' +
      (direcao < 0 ? 'm15 5-7 7 7 7' : 'm9 5 7 7-7 7') + '"/></svg>';
    return b;
  }

  function posicionarSetas(raiz, dia) {
    raiz.querySelectorAll('.faixa-seta').forEach(function (s) { s.remove(); });
    var lista = botoes(raiz);
    var i = lista.indexOf(dia);
    if (i > 0) raiz.insertBefore(criarSeta(-1), dia);
    if (i > -1 && i < lista.length - 1) raiz.insertBefore(criarSeta(1), dia.nextSibling);
  }

  function centralizar(raiz, dia) {
    var alvo = dia.offsetLeft - (raiz.clientWidth - dia.offsetWidth) / 2;
    raiz.scrollTo({ left: Math.max(0, alvo), behavior: reduz ? 'auto' : 'smooth' });
  }

  function selecionar(raiz, dia) {
    var valor = dia.getAttribute('data-dia');
    botoes(raiz).forEach(function (b) {
      var ativo = b === dia;
      b.classList.toggle('ativo', ativo);
      b.setAttribute('aria-pressed', ativo ? 'true' : 'false');
    });
    document.querySelectorAll('[data-dia-grupo]').forEach(function (g) {
      g.hidden = !(valor === 'todos' || g.id === valor);
    });
    posicionarSetas(raiz, dia);
    // Espera o botão terminar de crescer para centralizar.
    window.setTimeout(function () { centralizar(raiz, dia); }, reduz ? 0 : 290);
  }

  document.addEventListener('click', function (evento) {
    var alvo = evento.target;
    if (!alvo || !alvo.closest) return;

    var seta = alvo.closest('[data-faixa-dias] .faixa-seta');
    if (seta) {
      evento.preventDefault();
      var raizSeta = seta.closest('[data-faixa-dias]');
      var lista = botoes(raizSeta);
      var proximo = lista[lista.indexOf(escolhido(raizSeta)) + Number(seta.getAttribute('data-direcao'))];
      if (proximo) selecionar(raizSeta, proximo);
      return;
    }

    var dia = alvo.closest('[data-faixa-dias] > [data-dia]');
    if (!dia) return;
    evento.preventDefault();
    selecionar(dia.parentNode, dia);
  });

  // Depois que o HTMX troca o painel, a faixa nova começa com "Todos" e as setas do dia escolhido.
  document.body.addEventListener('htmx:afterSettle', function () {
    var raiz = faixa();
    if (raiz && escolhido(raiz)) posicionarSetas(raiz, escolhido(raiz));
  });

  var inicial = faixa();
  if (inicial && escolhido(inicial)) posicionarSetas(inicial, escolhido(inicial));
})();
