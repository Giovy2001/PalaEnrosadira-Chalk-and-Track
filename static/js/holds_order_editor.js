/* Assegna i numeri d'ordine toccando le prese in sequenza. */

document.addEventListener('DOMContentLoaded', () => {
  const canvas = document.getElementById('orderCanvas');
  const image = document.getElementById('orderImage');
  const partSelect = document.getElementById('orderPartSelect');
  const form = document.getElementById('orderForm');
  const hidden = document.getElementById('jsonOrder');
  const count = document.getElementById('orderCount');
  const undoButton = document.getElementById('orderUndo');
  const resetButton = document.getElementById('orderReset');
  const errorBox = document.getElementById('orderError');

  if (!canvas || !image || !partSelect || !form || !hidden || !count) return;
  if (typeof window.createHold !== 'function' ||
      typeof window.renderHolds !== 'function' ||
      typeof window.updateHoldOrder !== 'function') return;

  const images = Array.isArray(window.ORDER_IMAGES)
    ? window.ORDER_IMAGES.filter(
      (item) => item && item.image_url && Array.isArray(item.holds)
    )
    : [];
  if (!images.length) return;

  const allHolds = [];
  const seen = new Set();
  images.forEach((item) => {
    item.holds.forEach((hold) => {
      const id = hold && hold.hold_id;
      if (id === undefined || id === null || seen.has(id)) return;
      seen.add(id);
      allHolds.push(hold);
    });
  });

  let current = 0;
  let sequence = [];

  function orderNumbers(hold) {
    if (!hold || !Array.isArray(hold.order_numbers)) return [];
    return hold.order_numbers
      .map((value) => Number(value))
      .filter((value) => Number.isInteger(value) && value > 0)
      .sort((a, b) => a - b);
  }

  function rebuildSequence() {
    let highest = 0;
    allHolds.forEach((hold) => {
      orderNumbers(hold).forEach((value) => {
        highest = Math.max(highest, value);
      });
    });
    sequence = new Array(highest).fill(null);
    allHolds.forEach((hold) => {
      orderNumbers(hold).forEach((value) => {
        sequence[value - 1] = hold;
      });
    });
  }

  function applySequence() {
    allHolds.forEach((hold) => {
      hold.order_numbers = [];
    });
    sequence.forEach((hold, index) => {
      if (hold) hold.order_numbers.push(index + 1);
    });
  }

  function showError(message) {
    if (!errorBox) return;
    errorBox.textContent = message || '';
    errorBox.hidden = !message;
  }

  function refreshVisibleHolds() {
    canvas.querySelectorAll('.hold').forEach((element) => {
      if (element._holdData) window.updateHoldOrder(element, element._holdData);
    });
  }

  function updateControls() {
    const assigned = sequence.reduce(
      (total, hold) => total + (hold ? 1 : 0),
      0
    );
    count.textContent = String(assigned);
    if (undoButton) undoButton.disabled = assigned === 0;
    if (resetButton) resetButton.disabled = assigned === 0;
  }

  function renderCurrent() {
    const selected = images[current];
    if (!selected) return;
    image.src = selected.image_url;
    window.renderHolds(canvas, selected.holds);
    refreshVisibleHolds();
    window.refreshHoldConstraints(canvas);
    updateControls();
  }

  function addNumber(hold) {
    if (!hold) return;
    sequence = sequence.filter(Boolean);
    sequence.push(hold);
    applySequence();
    refreshVisibleHolds();
    updateControls();
    showError('');
  }

  function undoLast() {
    while (sequence.length && !sequence[sequence.length - 1]) sequence.pop();
    if (!sequence.length) return;
    sequence.pop();
    applySequence();
    refreshVisibleHolds();
    updateControls();
    showError('');
  }

  function resetOrder() {
    if (!sequence.some(Boolean)) return;
    sequence = [];
    applySequence();
    refreshVisibleHolds();
    updateControls();
    showError('');
  }

  canvas.addEventListener('click', (event) => {
    const element = event.target.closest('.hold');
    if (!element || !element._holdData) return;
    addNumber(element._holdData);
  });

  partSelect.addEventListener('change', () => {
    current = Math.min(
      images.length - 1,
      Math.max(0, Number(partSelect.value) || 0)
    );
    renderCurrent();
  });

  if (undoButton) undoButton.addEventListener('click', undoLast);
  if (resetButton) resetButton.addEventListener('click', resetOrder);

  image.addEventListener('load', () => {
    refreshVisibleHolds();
    window.refreshHoldConstraints(canvas);
  });

  form.addEventListener('submit', () => {
    hidden.value = JSON.stringify(
      allHolds.map((hold) => ({
        hold_id: hold.hold_id,
        order_numbers: orderNumbers(hold)
      }))
    );
  });

  rebuildSequence();
  applySequence();
  renderCurrent();
});
