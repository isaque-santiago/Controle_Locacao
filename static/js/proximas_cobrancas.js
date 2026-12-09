/* Próximas cobranças: a faixa de dias (no desenho do cell-pag) filtra a lista pelo dia escolhido.
   "Todos" mostra tudo; ao escolher um dia, as setas aparecem ao lado dele para ir ao dia anterior ou seguinte,
   e a faixa centraliza o dia escolhido. Melhoria progressiva: sem JavaScript, cada dia é uma âncora para a seção dele. */
(function () {
  'use strict';

  var raiz = document.querySelector('[data-faixa-dias]');
  if (!raiz) return;
  var faixa = raiz;
  var botoes = Array.prototype.slice.call(faixa.querySelectorAll('[data-dia]'));
  var grupos = document.querySelectorAll('[data-dia-grupo]');
  var reduz = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var setas = [];

  function seta(direcao) {
    var b = document.createElement('button');
    b.type = 'button';
    b.className = 'faixa-seta';
    b.setAttribute('aria-label', direcao < 0 ? 'Dia anterior' : 'Próximo dia');
    b.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="' +
      (direcao < 0 ? 'm15 5-7 7 7 7' : 'm9 5 7 7-7 7') + '"/></svg>';
    b.addEventListener('click', function () {
      var i = botoes.indexOf(faixa.querySelector('[data-dia][aria-pressed="true"]'));
      var alvo = botoes[i + direcao];
      if (alvo) selecionar(alvo);
    });
    return b;
  }

  function posicionarSetas(escolhido) {
    setas.forEach(function (s) { s.remove(); });
    setas = [];
    var i = botoes.indexOf(escolhido);
    if (i > 0) { var esq = seta(-1); faixa.insertBefore(esq, escolhido); setas.push(esq); }
    if (i < botoes.length - 1) { var dir = seta(1); faixa.insertBefore(dir, escolhido.nextSibling); setas.push(dir); }
  }

  function selecionar(escolhido) {
    var dia = escolhido.getAttribute('data-dia');
    botoes.forEach(function (o) {
      var ativo = o === escolhido;
      o.classList.toggle('ativo', ativo);
      o.setAttribute('aria-pressed', ativo ? 'true' : 'false');
    });
    grupos.forEach(function (g) {
      g.hidden = !(dia === 'todos' || g.id === dia);
    });
    posicionarSetas(escolhido);
    var centro = function () {
      var alvo = escolhido.offsetLeft - (faixa.clientWidth - escolhido.offsetWidth) / 2;
      faixa.scrollTo({ left: Math.max(0, alvo), behavior: reduz ? 'auto' : 'smooth' });
    };
    // Espera o botão terminar de crescer para centralizar.
    window.setTimeout(centro, reduz ? 0 : 290);
  }

  botoes.forEach(function (b) {
    b.addEventListener('click', function (evento) {
      evento.preventDefault();
      selecionar(b);
    });
  });
  var todos = botoes[0];
  if (todos) posicionarSetas(todos);
})();
