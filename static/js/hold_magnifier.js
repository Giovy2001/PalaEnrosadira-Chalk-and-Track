/* Lente di ingrandimento fissa per la presa selezionata. */

(function () {
  'use strict';

  const LENS_SIZE = 120;
  const RING_PADDING = 8;
  const MAX_ZOOM = 3;
  const LENS_GAP = 16;
  const EDGE_MARGIN = 8;
  const TYPES = ['start', 'middle', 'top', 'zone'];

  let lens = null;
  let photo = null;
  let ring = null;
  let label = null;

  function elements() {
    if (lens) return true;
    lens = document.getElementById('holdMagnifier');
    if (!lens) return false;
    photo = lens.querySelector('.hold-magnifier__photo');
    ring = lens.querySelector('.hold-magnifier__ring');
    label = lens.querySelector('.hold-magnifier__constraint');
    return Boolean(photo && ring && label);
  }

  function finite(value, fallback) {
    const number = Number(value);
    return Number.isFinite(number) ? number : fallback;
  }

  function clamp(value, min, max) {
    if (max < min) return min;
    return Math.min(Math.max(value, min), max);
  }

  function normalized(value) {
    return clamp(finite(value, 0), 0, 1);
  }

  function hide() {
    if (!elements()) return;
    lens.classList.remove('is-visible', ...TYPES);
  }

  function update(data, hold) {
    if (!elements() || !data || !hold || !lens.classList.contains('is-visible')) return;

    const container = document.getElementById('holdContainer');
    const frame = lens.parentElement;
    if (!container || !frame) return;

    const rect = container.getBoundingClientRect();
    const frameRect = frame.getBoundingClientRect();
    const centerX = rect.width * normalized(data.x);
    const centerY = rect.height * normalized(data.y);
    const diameter = typeof window.holdDiameter === 'function'
      ? window.holdDiameter(data.size)
      : 24 * finite(data.size, 2);
    const usable = LENS_SIZE - 2 * RING_PADDING;
    const zoom = Math.min(MAX_ZOOM, usable / Math.max(diameter, 1));
    const ringSize = Math.min(usable, diameter * zoom);

    lens.classList.remove(...TYPES);
    if (TYPES.includes(data.progression_id)) lens.classList.add(data.progression_id);

    const image = document.getElementById('routeImage');
    if (image && image.complete && image.naturalWidth > 0) {
      const source = image.currentSrc || image.src;
      photo.style.backgroundImage = `url(${JSON.stringify(source)})`;
      photo.style.backgroundSize = `${rect.width * zoom}px ${rect.height * zoom}px`;
      photo.style.backgroundPosition = `${LENS_SIZE / 2 - centerX * zoom}px ${LENS_SIZE / 2 - centerY * zoom}px`;
    } else {
      photo.style.backgroundImage = 'none';
    }

    ring.style.width = `${ringSize}px`;
    ring.style.height = `${ringSize}px`;
    label.textContent = typeof window.holdConstraintLabel === 'function'
      ? window.holdConstraintLabel(data.constraint_id)
      : '';
    label.style.left = `calc(50% + ${ringSize / 2 + 6}px)`;

    const offset = LENS_SIZE / 2 + LENS_GAP;
    const above = rect.top + centerY - offset;
    const centerViewportY = above - LENS_SIZE / 2 < Math.max(0, frameRect.top)
      ? rect.top + centerY + offset
      : above;
    const minY = LENS_SIZE / 2 + EDGE_MARGIN;
    const maxY = Math.max(minY, window.innerHeight - LENS_SIZE / 2 - EDGE_MARGIN);
    const minX = LENS_SIZE / 2 + EDGE_MARGIN;
    const maxX = Math.max(minX, window.innerWidth - LENS_SIZE / 2 - EDGE_MARGIN);

    lens.style.left = `${clamp(rect.left + centerX, minX, maxX) - frameRect.left}px`;
    lens.style.top = `${clamp(centerViewportY, minY, maxY) - frameRect.top}px`;
  }

  function show(data, hold) {
    if (!elements() || !data || !hold) return;
    lens.classList.add('is-visible');
    update(data, hold);
  }

  window.holdMagnifier = { show, update, hide };
})();
