/* Visore a schermo intero delle foto di un blocco, parti incluse. */

(function () {
  'use strict';

  const dialog = document.getElementById('routeViewer');
  const openButton = document.getElementById('openRouteViewer');
  if (!dialog || !openButton) return;

  const images = Array.isArray(window.VIEWER_IMAGES)
    ? window.VIEWER_IMAGES.filter((image) => image && image.image_url)
    : [];
  if (!images.length) return;

  const track = document.getElementById('viewerTrack');
  const counter = document.getElementById('viewerCounter');
  const prevButton = document.getElementById('viewerPrev');
  const nextButton = document.getElementById('viewerNext');
  const grayButton = document.getElementById('viewerGray');
  const orderButton = document.getElementById('viewerOrder');
  const zoomInButton = document.getElementById('viewerZoomIn');
  const zoomOutButton = document.getElementById('viewerZoomOut');
  const closeButton = document.getElementById('viewerClose');
  const viewport = dialog.querySelector('.viewer-dialog__viewport');
  if (!track || !counter || !prevButton || !nextButton || !grayButton || !closeButton || !viewport) {
    return;
  }

  let index = 0;
  let built = false;
  let grayscale = window.ROUTE_ARCHIVED === true;
  let showOrder = false;
  const MIN_ZOOM = 1;
  const MAX_ZOOM = 5;
  const pointers = new Map();
  let gesture = null;

  function currentSlide() {
    return track.children[index] || null;
  }

  function currentCanvas() {
    const slide = currentSlide();
    return slide ? slide.querySelector('.viewer-canvas') : null;
  }

  function state(canvas) {
    if (!canvas._viewerZoom) {
      canvas._viewerZoom = { scale: 1, x: 0, y: 0 };
    }
    return canvas._viewerZoom;
  }

  function clamp(value, min, max) {
    return Math.min(max, Math.max(min, value));
  }

  function clampPan(canvas) {
    const zoom = state(canvas);
    const slide = canvas.closest('.viewer-slide');
    if (!slide) return;
    const slideRect = slide.getBoundingClientRect();
    const baseWidth = canvas.offsetWidth * zoom.scale;
    const baseHeight = canvas.offsetHeight * zoom.scale;
    const maxX = Math.max(0, (baseWidth - slideRect.width) / 2);
    const maxY = Math.max(0, (baseHeight - slideRect.height) / 2);
    zoom.x = clamp(zoom.x, -maxX, maxX);
    zoom.y = clamp(zoom.y, -maxY, maxY);
  }

  function applyZoom(canvas) {
    if (!canvas) return;
    const zoom = state(canvas);
    clampPan(canvas);
    canvas.style.transform = `translate(${zoom.x}px, ${zoom.y}px) scale(${zoom.scale})`;
    dialog.classList.toggle('is-zoomed', zoom.scale > 1.01);
    refreshSlide(canvas);
  }

  function resetZoom(canvas) {
    if (!canvas) return;
    canvas._viewerZoom = { scale: 1, x: 0, y: 0 };
    canvas.style.transform = '';
  }

  function resetCurrentZoom() {
    resetZoom(currentCanvas());
    dialog.classList.toggle('is-zoomed', false);
  }

  function refreshSlide(slideOrCanvas) {
    if (!slideOrCanvas || typeof window.refreshHoldConstraints !== 'function') return;
    const canvas = slideOrCanvas.classList && slideOrCanvas.classList.contains('viewer-canvas')
      ? slideOrCanvas
      : slideOrCanvas.querySelector('.viewer-canvas') || slideOrCanvas;
    window.refreshHoldConstraints(canvas);
  }

  function update() {
    const single = images.length < 2;
    prevButton.hidden = single;
    nextButton.hidden = single;
    prevButton.disabled = index === 0;
    nextButton.disabled = index === images.length - 1;
    counter.textContent = `${index + 1} / ${images.length}`;
    track.style.transform = `translateX(${-index * 100}%)`;
    dialog.classList.toggle('is-bw', grayscale);
    grayButton.setAttribute('aria-pressed', grayscale ? 'true' : 'false');
    updateOrderButton();
    const zoom = state(currentCanvas() || document.createElement('div'));
    if (zoomOutButton) zoomOutButton.disabled = zoom.scale <= 1.01;
    if (zoomInButton) zoomInButton.disabled = zoom.scale >= MAX_ZOOM - 0.01;
  }

  function hasOrderNumbers() {
    return images.some((image) => Array.isArray(image.holds) && image.holds.some(
      (hold) => Array.isArray(hold.order_numbers) && hold.order_numbers.length > 0
    ));
  }

  function updateOrderButton() {
    if (!orderButton) return;
    const available = hasOrderNumbers();
    if (!available) showOrder = false;
    orderButton.disabled = !available;
    orderButton.setAttribute('aria-pressed', showOrder ? 'true' : 'false');
    dialog.classList.toggle('is-order', showOrder);
  }

  function build() {
    if (built) return;
    built = true;
    track.replaceChildren();

    images.forEach((image, slideIndex) => {
      const slide = document.createElement('div');
      slide.className = 'viewer-slide';

      const canvas = document.createElement('div');
      canvas.className = 'viewer-canvas';

      const photo = document.createElement('img');
      photo.className = 'viewer-image';
      photo.src = image.image_url;
      photo.alt = `Foto ${slideIndex + 1} del blocco`;
      photo.draggable = false;
      photo.addEventListener('load', () => refreshSlide(canvas));

      canvas.appendChild(photo);
      slide.appendChild(canvas);
      track.appendChild(slide);

      if (typeof window.renderHolds === 'function') {
        window.renderHolds(canvas, image.holds);
      }
      if (photo.complete) {
        requestAnimationFrame(() => refreshSlide(canvas));
      }
    });
  }

  function go(step) {
    const next = Math.min(images.length - 1, Math.max(0, index + step));
    if (next === index) return;
    resetCurrentZoom();
    index = next;
    update();
    refreshSlide(currentCanvas());
  }

  function setZoom(nextScale, focusPoint) {
    const canvas = currentCanvas();
    if (!canvas) return;
    const zoom = state(canvas);
    const previous = zoom.scale;
    const scale = clamp(nextScale, MIN_ZOOM, MAX_ZOOM);
    if (Math.abs(scale - previous) < 0.01) return;

    if (focusPoint) {
      const rect = canvas.getBoundingClientRect();
      const centerX = rect.left + rect.width / 2;
      const centerY = rect.top + rect.height / 2;
      const offsetX = focusPoint.x - centerX;
      const offsetY = focusPoint.y - centerY;
      const ratio = scale / previous;
      zoom.x = offsetX - ratio * (offsetX - zoom.x);
      zoom.y = offsetY - ratio * (offsetY - zoom.y);
    }

    zoom.scale = scale;
    if (zoom.scale <= 1.01) {
      zoom.scale = 1;
      zoom.x = 0;
      zoom.y = 0;
    }
    applyZoom(canvas);
    update();
  }

  function zoomBy(factor, focusPoint) {
    const canvas = currentCanvas();
    if (!canvas) return;
    setZoom(state(canvas).scale * factor, focusPoint);
  }

  function open() {
    build();
    index = 0;
    grayscale = window.ROUTE_ARCHIVED === true;
    showOrder = false;
    Array.from(track.querySelectorAll('.viewer-canvas')).forEach(resetZoom);
    update();
    if (typeof dialog.showModal === 'function') {
      if (!dialog.open) dialog.showModal();
    } else {
      dialog.setAttribute('open', '');
    }
    requestAnimationFrame(() => {
      Array.from(track.querySelectorAll('.viewer-canvas')).forEach((canvas) => {
        applyZoom(canvas);
        refreshSlide(canvas);
      });
      update();
      closeButton.focus();
    });
  }

  function close() {
    pointers.clear();
    gesture = null;
    if (typeof dialog.close === 'function' && dialog.open) {
      dialog.close();
    } else {
      dialog.removeAttribute('open');
    }
    openButton.focus();
  }

  openButton.addEventListener('click', open);
  closeButton.addEventListener('click', close);
  prevButton.addEventListener('click', () => go(-1));
  nextButton.addEventListener('click', () => go(1));
  grayButton.addEventListener('click', () => {
    grayscale = !grayscale;
    update();
  });
  if (orderButton) {
    orderButton.addEventListener('click', () => {
      if (orderButton.disabled) return;
      showOrder = !showOrder;
      updateOrderButton();
    });
  }
  if (zoomInButton) zoomInButton.addEventListener('click', () => zoomBy(1.25));
  if (zoomOutButton) zoomOutButton.addEventListener('click', () => zoomBy(0.8));

  dialog.addEventListener('keydown', (event) => {
    if (event.key === 'ArrowLeft') {
      event.preventDefault();
      go(-1);
    } else if (event.key === 'ArrowRight') {
      event.preventDefault();
      go(1);
    } else if (event.key === '+' || event.key === '=') {
      event.preventDefault();
      zoomBy(1.25);
    } else if (event.key === '-') {
      event.preventDefault();
      zoomBy(0.8);
    } else if (event.key === '0') {
      event.preventDefault();
      resetCurrentZoom();
      update();
    }
  });

  viewport.addEventListener('wheel', (event) => {
    if (!dialog.open) return;
    event.preventDefault();
    const factor = event.deltaY < 0 ? 1.12 : 0.89;
    zoomBy(factor, { x: event.clientX, y: event.clientY });
  }, { passive: false });

  function pointerDistance() {
    const values = Array.from(pointers.values());
    if (values.length < 2) return 0;
    return Math.hypot(values[0].x - values[1].x, values[0].y - values[1].y);
  }

  function pointerMidpoint() {
    const values = Array.from(pointers.values());
    if (values.length < 2) return null;
    return {
      x: (values[0].x + values[1].x) / 2,
      y: (values[0].y + values[1].y) / 2,
    };
  }

  viewport.addEventListener('pointerdown', (event) => {
    if (event.target.closest('button')) return;
    viewport.setPointerCapture(event.pointerId);
    pointers.set(event.pointerId, { x: event.clientX, y: event.clientY });
    const canvas = currentCanvas();
    if (!canvas) return;
    const zoom = state(canvas);
    if (pointers.size === 1) {
      gesture = {
        mode: zoom.scale > 1.01 ? 'pan' : 'swipe',
        startX: event.clientX,
        startY: event.clientY,
        panX: zoom.x,
        panY: zoom.y,
      };
    } else if (pointers.size === 2) {
      gesture = {
        mode: 'pinch',
        startDistance: pointerDistance(),
        startScale: zoom.scale,
        startX: zoom.x,
        startY: zoom.y,
        startMid: pointerMidpoint(),
      };
    }
  });

  viewport.addEventListener('pointermove', (event) => {
    if (!pointers.has(event.pointerId)) return;
    pointers.set(event.pointerId, { x: event.clientX, y: event.clientY });
    const canvas = currentCanvas();
    if (!canvas || !gesture) return;

    if (gesture.mode === 'pinch' && pointers.size >= 2) {
      const distance = pointerDistance();
      const mid = pointerMidpoint();
      if (!distance || !gesture.startDistance || !mid || !gesture.startMid) return;
      const zoom = state(canvas);
      const nextScale = clamp(gesture.startScale * (distance / gesture.startDistance), MIN_ZOOM, MAX_ZOOM);
      const ratio = nextScale / gesture.startScale;
      const slideRect = canvas.closest('.viewer-slide').getBoundingClientRect();
      const cx = slideRect.left + slideRect.width / 2;
      const cy = slideRect.top + slideRect.height / 2;
      zoom.scale = nextScale;
      zoom.x = (mid.x - cx) - ratio * (gesture.startMid.x - cx - gesture.startX);
      zoom.y = (mid.y - cy) - ratio * (gesture.startMid.y - cy - gesture.startY);
      if (zoom.scale <= 1.01) {
        zoom.scale = 1;
        zoom.x = 0;
        zoom.y = 0;
      }
      applyZoom(canvas);
      update();
      return;
    }

    if (gesture.mode === 'pan' && pointers.size === 1) {
      const zoom = state(canvas);
      zoom.x = gesture.panX + (event.clientX - gesture.startX);
      zoom.y = gesture.panY + (event.clientY - gesture.startY);
      applyZoom(canvas);
      return;
    }

    // swipe mode: handled on pointer end
  });

  function endPointer(event) {
    if (pointers.has(event.pointerId)) pointers.delete(event.pointerId);
    const canvas = currentCanvas();
    if (!canvas) return;

    if (gesture && gesture.mode === 'pinch') {
      if (pointers.size < 2) {
        const zoom = state(canvas);
        if (zoom.scale <= 1.01) {
          resetCurrentZoom();
          update();
        }
        gesture = null;
      }
      return;
    }

    if (gesture && gesture.mode === 'swipe' && pointers.size === 0) {
      const deltaX = event.clientX - gesture.startX;
      const deltaY = event.clientY - gesture.startY;
      if (Math.abs(deltaX) > 45 && Math.abs(deltaX) > Math.abs(deltaY)) {
        go(deltaX > 0 ? -1 : 1);
      }
      gesture = null;
      return;
    }

    if (pointers.size === 0) {
      gesture = null;
      applyZoom(canvas);
      update();
    }
  }

  viewport.addEventListener('pointerup', endPointer);
  viewport.addEventListener('pointercancel', endPointer);

  viewport.addEventListener('dblclick', (event) => {
    const canvas = currentCanvas();
    if (!canvas) return;
    const zoom = state(canvas);
    if (zoom.scale > 1.01) {
      resetCurrentZoom();
      update();
    } else {
      setZoom(2.5, { x: event.clientX, y: event.clientY });
    }
  });
})();
