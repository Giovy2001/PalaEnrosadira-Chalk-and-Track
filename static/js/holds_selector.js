// Selettore interattivo delle prese sulla foto della via.

document.addEventListener('DOMContentLoaded', () => {
  const holdsLabel = document.getElementById('jsonHoldsHidden');
  const holdsForm = document.getElementById('holdsForm');
  const holdContainer = document.getElementById('holdContainer');
  const holdTypeSelect = document.getElementById('hold_type_select');
  const holdUseSelect = document.getElementById('hold_use_select');
  const holdSize = document.getElementById('hold_size');
  const deleteBtn = document.getElementById('delete_hold');
  const holdsError = document.getElementById('holdsError');
  const routeImage = document.getElementById('routeImage');

  if (!holdsLabel || !holdsForm || !holdContainer ||
      !holdTypeSelect || !holdUseSelect || !holdSize) return;
  if (typeof window.createHold !== 'function' ||
      typeof window.updateHoldStyle !== 'function' ||
      typeof window.updateConstraintStyle !== 'function' ||
      !window.holdMagnifier ||
      typeof window.holdMagnifier.show !== 'function' ||
      typeof window.holdMagnifier.update !== 'function' ||
      typeof window.holdMagnifier.hide !== 'function') return;

  const previousData = window.previous_data || {};
  let holds = [];
  let selectedHold = null;
  let holdId = 0;

  function finiteNumber(value, fallback) {
    const number = Number(value);
    return Number.isFinite(number) ? number : fallback;
  }

  function clamp(value) {
    return Math.min(Math.max(finiteNumber(value, 0), 0), 1);
  }

  function holdSizeValue() {
    return Math.min(8, Math.max(0.5, finiteNumber(holdSize.value, 2)));
  }

  function holdSizeValueFrom(value) {
    return Math.min(12, Math.max(0.1, finiteNumber(value, 2)));
  }

  function showHoldsError(message) {
    if (!holdsError) return;
    holdsError.textContent = message || '';
    holdsError.hidden = !message;
  }

  function refreshMagnifier() {
    if (!selectedHold) return;
    const found = holds.find((item) => item.element === selectedHold);
    if (found) window.holdMagnifier.update(found.data, selectedHold);
  }

  function addExisting(data) {
    const hold = window.createHold(data);
    if (!hold) return null;
    holds.push({ element: hold, data });
    addHoldEvents(hold);
    return hold;
  }

  const existing = Array.isArray(previousData.holds_array) ? previousData.holds_array : [];
  existing.forEach((hold) => {
    const loadedId = Math.max(0, Math.floor(finiteNumber(hold.hold_id ?? hold.id, holdId)));
    const data = {
      hold_id: loadedId,
      x: clamp(hold.x),
      y: clamp(hold.y),
      size: holdSizeValueFrom(hold.size),
      progression_id: hold.progression_id,
      constraint_id: hold.constraint_id,
      order_numbers: Array.isArray(hold.order_numbers) ? hold.order_numbers : []
    };
    holdId = Math.max(holdId, loadedId + 1);
    addExisting(data);
  });

  function addHoldEvents(hold) {
    hold.addEventListener('pointerdown', (event) => {
      event.stopPropagation();
      selectHold(hold);
      startDrag(event, hold);
    });
  }

  function selectHold(hold) {
    document.querySelectorAll('.hold').forEach((item) => item.classList.remove('selected'));
    hold.classList.add('selected');
    selectedHold = hold;

    const found = holds.find((item) => item.element === hold);
    if (!found) return;
    holdTypeSelect.value = found.data.progression_id;
    holdUseSelect.value = found.data.constraint_id;
    holdSize.value = String(found.data.size);
    window.holdMagnifier.show(found.data, hold);
    if (deleteBtn) deleteBtn.style.display = 'block';
  }

  function deselectHold() {
    document.querySelectorAll('.hold').forEach((item) => item.classList.remove('selected'));
    selectedHold = null;
    window.holdMagnifier.hide();
    if (deleteBtn) deleteBtn.style.display = 'none';
  }

  function startDrag(event, hold) {
    const rect = holdContainer.getBoundingClientRect();
    const pointerId = event.pointerId;
    hold.setPointerCapture(pointerId);

    function move(moveEvent) {
      const width = rect.width || 1;
      const height = rect.height || 1;
      const x = clamp((moveEvent.clientX - rect.left) / width);
      const y = clamp((moveEvent.clientY - rect.top) / height);
      hold.style.left = `${x * 100}%`;
      hold.style.top = `${y * 100}%`;
      const found = holds.find((item) => item.element === hold);
      if (found) {
        found.data.x = x;
        found.data.y = y;
        window.updateConstraintStyle(hold, found.data);
        window.holdMagnifier.update(found.data, hold);
      }
    }

    function stop() {
      hold.removeEventListener('pointermove', move);
      hold.removeEventListener('pointerup', stop);
      hold.removeEventListener('pointercancel', stop);
      if (hold.hasPointerCapture(pointerId)) hold.releasePointerCapture(pointerId);
    }

    hold.addEventListener('pointermove', move);
    hold.addEventListener('pointerup', stop);
    hold.addEventListener('pointercancel', stop);
  }

  holdContainer.addEventListener('pointerdown', (event) => {
    if (event.target.classList.contains('hold')) return;
    if (selectedHold) {
      deselectHold();
      return;
    }
    const rect = holdContainer.getBoundingClientRect();
    const width = rect.width || 1;
    const height = rect.height || 1;
    const data = {
      hold_id: holdId++,
      x: clamp((event.clientX - rect.left) / width),
      y: clamp((event.clientY - rect.top) / height),
      size: holdSizeValue(),
      progression_id: holdTypeSelect.value,
      constraint_id: holdUseSelect.value
    };
    const created = addExisting(data);
    if (created) {
      selectHold(created);
      startDrag(event, created);
    }
  });

  holdTypeSelect.addEventListener('change', () => {
    const found = holds.find((item) => item.element === selectedHold);
    if (!found) return;
    found.data.progression_id = holdTypeSelect.value;
    window.updateHoldStyle(selectedHold, found.data);
    refreshMagnifier();
  });

  holdUseSelect.addEventListener('change', () => {
    const found = holds.find((item) => item.element === selectedHold);
    if (!found) return;
    found.data.constraint_id = holdUseSelect.value;
    window.updateConstraintStyle(selectedHold, found.data);
    refreshMagnifier();
  });

  holdSize.addEventListener('input', () => {
    const found = holds.find((item) => item.element === selectedHold);
    if (!found) return;
    found.data.size = holdSizeValue();
    window.updateHoldStyle(selectedHold, found.data);
    window.updateConstraintStyle(selectedHold, found.data);
    refreshMagnifier();
  });

  if (deleteBtn) {
    deleteBtn.addEventListener('click', () => {
      if (!selectedHold) return;
      const index = holds.findIndex((item) => item.element === selectedHold);
      selectedHold.remove();
      holds.splice(index, 1);
      deselectHold();
    });
  }

  if (routeImage) routeImage.addEventListener('load', refreshMagnifier);
  window.addEventListener('resize', refreshMagnifier);
  window.addEventListener('scroll', refreshMagnifier, { passive: true });

  holdsForm.addEventListener('submit', (event) => {
    if (holds.length === 0) {
      event.preventDefault();
      holdsLabel.value = '';
      showHoldsError('Seleziona almeno una presa prima di continuare.');
      return;
    }
    showHoldsError('');
    window.holdMagnifier.hide();
    holdsLabel.value = JSON.stringify(holds.map((item) => ({ data: item.data })));
  });
});
