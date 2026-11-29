/* Creazione e aggiornamento delle prese sovrapposte alla foto. */

(function () {
  'use strict';

  const HOLD_BASE = 24;
  const CONSTRAINT_LABELS = {
    foot: 'P', only_foot: 'SP', only_hand: 'SM',
    only_volume: 'SV', no_volume: 'NV', normal: ''
  };

  function holdDiameter(size) {
    const value = Number.isFinite(Number(size)) ? Number(size) : 2;
    return HOLD_BASE * value;
  }

  function holdConstraintLabel(id) {
    return CONSTRAINT_LABELS[id] ?? '';
  }

  function createHold(data) {
    const container = document.getElementById('holdContainer');
    if (!container || !data) return null;

    const x = Number.isFinite(Number(data.x)) ? Number(data.x) : 0;
    const y = Number.isFinite(Number(data.y)) ? Number(data.y) : 0;
    const hold = document.createElement('div');
    hold.classList.add('hold');
    hold.dataset.holdId = data.hold_id ?? '';
    hold.style.left = `${x * 100}%`;
    hold.style.top = `${y * 100}%`;
    container.appendChild(hold);

    const constraint = document.createElement('label');
    constraint.classList.add('constraint');
    hold.appendChild(constraint);

    updateHoldStyle(hold, data);
    updateConstraintStyle(hold, data);
    return hold;
  }

  function updateHoldStyle(hold, data) {
    if (!hold || !data) return;
    const x = Number.isFinite(Number(data.x)) ? Number(data.x) : 0;
    const y = Number.isFinite(Number(data.y)) ? Number(data.y) : 0;
    const diameter = holdDiameter(data.size);
    hold.style.left = `${x * 100}%`;
    hold.style.top = `${y * 100}%`;
    hold.style.width = `${diameter}px`;
    hold.style.height = `${diameter}px`;
    hold.classList.remove('start', 'middle', 'top', 'zone');
    if (data.progression_id) hold.classList.add(data.progression_id);
  }

  function updateConstraintStyle(hold, data) {
    if (!hold || !data) return;
    const diameter = holdDiameter(data.size);
    const constraint = hold.querySelector('.constraint');
    if (!constraint) return;
    constraint.textContent = holdConstraintLabel(data.constraint_id);
    constraint.style.left = `${diameter + 2}px`;
    constraint.style.top = `${diameter / 2}px`;
  }

  window.createHold = createHold;
  window.updateHoldStyle = updateHoldStyle;
  window.updateConstraintStyle = updateConstraintStyle;
  window.holdDiameter = holdDiameter;
  window.holdConstraintLabel = holdConstraintLabel;
})();
