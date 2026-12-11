/* Creazione e aggiornamento delle prese sovrapposte alla foto. */

(function () {
  'use strict';

  const HOLD_BASE = 24;
  const LABEL_GAP = 4;
  const CONSTRAINT_LABELS = {
    foot: 'P', only_foot: 'SP', only_hand: 'SM',
    only_volume: 'SV', no_volume: 'NV', right: 'DX', left: 'SX', normal: ''
  };

  const observedContainers = new WeakSet();

  function holdDiameter(size) {
    const value = Number.isFinite(Number(size)) ? Number(size) : 2;
    return HOLD_BASE * value;
  }

  function holdConstraintLabel(id) {
    return CONSTRAINT_LABELS[id] ?? '';
  }

  function orderNumbers(data) {
    if (!data || !Array.isArray(data.order_numbers)) return [];
    return data.order_numbers
      .map((value) => Number(value))
      .filter((value) => Number.isInteger(value) && value > 0);
  }

  function updateHoldOrder(hold, data) {
    if (!hold || !data) return;
    const badge = hold.querySelector('.hold-order');
    if (!badge) return;
    const numbers = orderNumbers(data);
    badge.textContent = numbers.join('·');
    badge.hidden = numbers.length === 0;
  }

  function refreshHoldConstraints(container) {
    const root = container || document;
    root.querySelectorAll('.hold').forEach((hold) => {
      if (hold._holdData) updateConstraintStyle(hold, hold._holdData);
    });
  }

  function observeContainer(container) {
    if (!container || observedContainers.has(container)) return;
    observedContainers.add(container);
    if (typeof ResizeObserver !== 'function') return;
    new ResizeObserver(() => refreshHoldConstraints(container)).observe(container);
  }

  function createHold(data, container) {
    const target = container || document.getElementById('holdContainer');
    if (!target || !data) return null;

    const x = Number.isFinite(Number(data.x)) ? Number(data.x) : 0;
    const y = Number.isFinite(Number(data.y)) ? Number(data.y) : 0;
    const hold = document.createElement('div');
    hold.classList.add('hold');
    hold.dataset.holdId = data.hold_id ?? '';
    hold._holdData = data;
    hold.style.left = `${x * 100}%`;
    hold.style.top = `${y * 100}%`;
    target.appendChild(hold);

    const constraint = document.createElement('label');
    constraint.classList.add('constraint');
    hold.appendChild(constraint);

    const order = document.createElement('span');
    order.classList.add('hold-order');
    order.setAttribute('aria-hidden', 'true');
    hold.appendChild(order);

    updateHoldStyle(hold, data);
    updateConstraintStyle(hold, data);
    updateHoldOrder(hold, data);
    observeContainer(target);
    return hold;
  }

  function renderHolds(container, holds) {
    if (!container || !Array.isArray(holds)) return [];
    container.querySelectorAll('.hold').forEach((hold) => hold.remove());
    return holds
      .map((data) => createHold(data, container))
      .filter(Boolean);
  }

  function updateHoldStyle(hold, data) {
    if (!hold || !data) return;
    const x = Number.isFinite(Number(data.x)) ? Number(data.x) : 0;
    const y = Number.isFinite(Number(data.y)) ? Number(data.y) : 0;
    const diameter = holdDiameter(data.size);
    hold._holdData = data;
    hold.style.left = `${x * 100}%`;
    hold.style.top = `${y * 100}%`;
    hold.style.width = `${diameter}px`;
    hold.style.height = `${diameter}px`;
    hold.classList.remove('start', 'middle', 'top', 'zone');
    if (data.progression_id) hold.classList.add(data.progression_id);
  }

  function labelExtent(constraint, directionX, directionY) {
    const width = constraint.offsetWidth || constraint.textContent.length * 8;
    const height = constraint.offsetHeight || 14;
    return Math.abs(directionX) * (width / 2) + Math.abs(directionY) * (height / 2);
  }

  function updateConstraintStyle(hold, data) {
    if (!hold || !data) return;
    hold._holdData = data;
    const diameter = holdDiameter(data.size);
    const constraint = hold.querySelector('.constraint');
    if (!constraint) return;
    constraint.textContent = holdConstraintLabel(data.constraint_id);

    const container = hold.parentElement;
    const rect = container ? container.getBoundingClientRect() : null;
    const x = Number.isFinite(Number(data.x)) ? Number(data.x) : 0;
    const y = Number.isFinite(Number(data.y)) ? Number(data.y) : 0;

    let directionX = 1;
    let directionY = 0;
    if (rect && rect.width > 0 && rect.height > 0) {
      // Direzione della presa verso il centro dell'immagine: l'etichetta
      // resta sempre dentro la foto invece di finire fuori schermo.
      const deltaX = rect.width / 2 - x * rect.width;
      const deltaY = rect.height / 2 - y * rect.height;
      const length = Math.hypot(deltaX, deltaY);
      if (length > 0.5) {
        directionX = deltaX / length;
        directionY = deltaY / length;
      }
    }

    const distance = diameter / 2 + LABEL_GAP
      + labelExtent(constraint, directionX, directionY);
    constraint.style.left = '50%';
    constraint.style.top = '50%';
    constraint.style.transform = 'translate(-50%, -50%) translate('
      + `${directionX * distance}px, ${directionY * distance}px)`;
  }

  window.createHold = createHold;
  window.renderHolds = renderHolds;
  window.updateHoldStyle = updateHoldStyle;
  window.updateConstraintStyle = updateConstraintStyle;
  window.updateHoldOrder = updateHoldOrder;
  window.refreshHoldConstraints = refreshHoldConstraints;
  window.holdDiameter = holdDiameter;
  window.holdConstraintLabel = holdConstraintLabel;

  window.addEventListener('resize', () => refreshHoldConstraints(document), {
    passive: true
  });
})();
