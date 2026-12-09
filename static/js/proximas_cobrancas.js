/* Próximas cobranças: a faixa de dias filtra a lista pelo dia escolhido (como no cell-pag).
   Melhoria progressiva: sem JavaScript, cada dia é uma âncora para a seção dele na página. */
(function () {
  'use strict';

  document.addEventListener('click', function (evento) {
    var alvo = evento.target && evento.target.closest ? evento.target : null;
    var dia = alvo && alvo.closest('[data-faixa-dias] [data-dia]');
    if (!dia) return;
    evento.preventDefault();
    var faixa = dia.closest('[data-faixa-dias]');
    var escolhido = dia.getAttribute('data-dia');
    faixa.querySelectorAll('[data-dia]').forEach(function (chip) {
      chip.setAttribute('aria-pressed', chip === dia ? 'true' : 'false');
    });
    document.querySelectorAll('[data-dia-grupo]').forEach(function (grupo) {
      grupo.hidden = !(escolhido === 'todos' || grupo.id === escolhido);
    });
  });
})();
