/* Esplora: feed verticale infinito.
   Un solo blocco alla volta, scorrimento gestures/wheel/tastiera e nessuno zoom. */
(function () {
  'use strict';

  const feed = document.getElementById('exploreFeed');
  const routes = Array.isArray(window.EXPLORE_ROUTES) ? window.EXPLORE_ROUTES : [];
  if (!feed || routes.length === 0) return;

  const activeInitial = feed.querySelector('.explore-slide');
  if (!activeInitial) return;

  const TRANSITION_MS = 320;
  const SWIPE_THRESHOLD = 45;
  const WHEEL_THRESHOLD = 30;
  const WHEEL_COOLDOWN_MS = 550;
  const HISTORY_LIMIT = 120;

  const live = document.getElementById('exploreLive');
  const routeUrlPrefix = window.ROUTE_URL_PREFIX || '/route_';

  let activeSlide = activeInitial;
  let deck = [];
  let deckIndex = 0;
  let visited = [currentRoute()];
  let position = 0;
  let busy = false;
  let touchStartY = null;
  let touchMoved = false;
  let lastTouchAt = 0;
  let descriptionScroll = null;
  let wheelDelta = 0;
  let lastWheelAt = 0;

  function currentRoute() {
    const id = Number(activeSlide.dataset.routeId);
    return routes.find((route) => Number(route.route_id) === id) || routes[0];
  }

  function element(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }

  function syncDescription(slide) {
    if (!slide) return;
    const description = slide.querySelector('.explore-slide__description');
    const toggle = slide.querySelector('.explore-slide__toggle');
    if (!description || !toggle) return;
    const expanded = description.classList.contains('is-expanded');
    toggle.textContent = expanded ? 'mostra meno' : 'altro';
    toggle.setAttribute('aria-expanded', expanded ? 'true' : 'false');
    if (expanded) {
      toggle.hidden = false;
      return;
    }
    const truncated = description.scrollHeight > description.clientHeight + 1;
    toggle.hidden = !truncated;
  }

  function setDescriptionExpanded(slide, expanded) {
    if (!slide) return;
    const description = slide.querySelector('.explore-slide__description');
    const toggle = slide.querySelector('.explore-slide__toggle');
    if (!description || !toggle) return;
    description.classList.toggle('is-expanded', expanded);
    description.scrollTop = 0;
    syncDescription(slide);
  }

  function buildSlide(route) {
    const name = route.route_name || 'Via senza nome';
    const slide = element('article', 'explore-slide');
    slide.dataset.routeId = String(route.route_id);
    slide.tabIndex = 0;
    slide.setAttribute('role', 'link');
    slide.setAttribute(
      'aria-label',
      `Apri la visualizzazione completa della via ${name}`
    );

    const media = element('div', 'explore-slide__media');
    const image = element('img');
    image.src = route.image_url || '';
    image.alt = `Foto della via ${name}`;
    image.draggable = false;
    image.decoding = 'async';
    media.appendChild(image);
    slide.appendChild(media);

    const scrim = element('div', 'explore-slide__scrim');
    scrim.setAttribute('aria-hidden', 'true');
    slide.appendChild(scrim);

    const info = element('div', 'explore-slide__info');
    const tag = element('div', 'explore-slide__tag');
    const calendar = element('i', 'fa-solid fa-calendar-day');
    calendar.setAttribute('aria-hidden', 'true');
    tag.appendChild(calendar);
    tag.appendChild(element('span', null, route.creation_date || ''));
    info.appendChild(tag);

    const pills = element('div', 'explore-slide__pills');
    if (route.route_grade) {
      pills.appendChild(element('span', 'chip', route.route_grade));
    }
    if (Number(route.image_count) > 1) {
      pills.appendChild(element('span', 'chip', `${route.image_count} parti`));
    }
    if (route.has_order) {
      pills.appendChild(element('span', 'chip', 'Ordine'));
    }
    if (route.completed) {
      const done = element('span', 'chip');
      const check = element('i', 'fa-solid fa-check');
      check.setAttribute('aria-hidden', 'true');
      done.appendChild(check);
      done.appendChild(element('span', null, 'Completato'));
      pills.appendChild(done);
    }
    if (pills.childElementCount > 0) info.appendChild(pills);

    const title = element('h1', 'explore-slide__title');
    const titleLink = element('a', 'explore-slide__link', name);
    titleLink.href = `${routeUrlPrefix}${route.route_id}`;
    title.appendChild(titleLink);
    info.appendChild(title);

    const author = element('p', 'explore-slide__author');
    const user = element('i', 'fa-solid fa-user');
    user.setAttribute('aria-hidden', 'true');
    author.appendChild(user);
    author.appendChild(document.createTextNode(` Tracciato da ${route.author || 'sconosciuto'}`));
    info.appendChild(author);

    const descriptionText = typeof route.route_description === 'string'
      ? route.route_description.trim()
      : '';
    if (descriptionText) {
      const caption = element('div', 'explore-slide__caption');
      const description = element('p', 'explore-slide__description', descriptionText);
      description.id = `exploreDescription-${route.route_id}`;
      const toggle = element('button', 'explore-slide__toggle', 'altro');
      toggle.type = 'button';
      toggle.hidden = true;
      toggle.setAttribute('aria-expanded', 'false');
      toggle.setAttribute('aria-controls', description.id);
      caption.append(description, toggle);
      info.appendChild(caption);
    }
    slide.appendChild(info);

    return slide;
  }

  function shuffle(list) {
    const copy = list.slice();
    for (let index = copy.length - 1; index > 0; index -= 1) {
      const swap = Math.floor(Math.random() * (index + 1));
      const temporary = copy[index];
      copy[index] = copy[swap];
      copy[swap] = temporary;
    }
    return copy;
  }

  function refillDeck(excludedId) {
    deck = shuffle(routes);
    deckIndex = 0;
    const firstDifferent = deck.findIndex(
      (route) => Number(route.route_id) !== Number(excludedId)
    );
    if (firstDifferent > 0) {
      const temporary = deck[0];
      deck[0] = deck[firstDifferent];
      deck[firstDifferent] = temporary;
    }
  }

  function drawNext(currentId) {
    if (deckIndex >= deck.length) refillDeck(currentId);
    return deck[deckIndex];
  }

  function preloadNext() {
    const upcoming =
      position + 1 < visited.length
        ? visited[position + 1]
        : deckIndex < deck.length
          ? deck[deckIndex]
          : null;
    if (upcoming && upcoming.image_url) {
      const image = new Image();
      image.src = upcoming.image_url;
    }
  }

  function transitionTo(route, direction) {
    if (busy || !route) return;
    busy = true;

    const incoming = buildSlide(route);
    incoming.classList.add(direction === 'next' ? 'is-below' : 'is-above');
    feed.appendChild(incoming);
    syncDescription(incoming);
    // Forza il paint della posizione iniziale prima di animare.
    void incoming.offsetHeight;

    activeSlide.classList.add(direction === 'next' ? 'is-above' : 'is-below');
    incoming.classList.remove('is-below', 'is-above');

    let finished = false;
    function finish() {
      if (finished) return;
      finished = true;
      activeSlide.remove();
      activeSlide = incoming;
      busy = false;
      feed.classList.add('has-navigated');
      if (live) live.textContent = `${route.route_name || 'Via'}, tracciato da ${route.author || 'sconosciuto'}`;
      preloadNext();
    }

    incoming.addEventListener(
      'transitionend',
      (event) => {
        if (event.propertyName === 'transform') finish();
      },
      { once: true }
    );
    setTimeout(finish, TRANSITION_MS + 120);
  }

  function goNext() {
    if (busy) return;
    if (position + 1 < visited.length) {
      position += 1;
      transitionTo(visited[position], 'next');
      return;
    }

    const next = drawNext(visited[position].route_id);
    deckIndex += 1;
    visited.push(next);
    position += 1;
    if (position > HISTORY_LIMIT) {
      const removed = position - HISTORY_LIMIT;
      visited.splice(0, removed);
      position -= removed;
    }
    transitionTo(next, 'next');
  }

  function goPrevious() {
    if (busy || position === 0) return;
    position -= 1;
    transitionTo(visited[position], 'previous');
  }

  function openCurrent() {
    const route = currentRoute();
    if (!route) return;
    window.location.href = `${routeUrlPrefix}${route.route_id}`;
  }

  feed.addEventListener(
    'touchstart',
    (event) => {
      touchMoved = false;
      const expandedDescription = event.target.closest(
        '.explore-slide__description.is-expanded'
      );
      if (expandedDescription) {
        descriptionScroll = {
          element: expandedDescription,
          startY: event.touches.length === 1 ? event.touches[0].clientY : null,
          startTop: expandedDescription.scrollTop,
          moved: false,
        };
        touchStartY = null;
        return;
      }
      descriptionScroll = null;
      touchStartY = event.touches.length === 1 ? event.touches[0].clientY : null;
    },
    { passive: true }
  );
  feed.addEventListener(
    'touchmove',
    (event) => {
      // Il testo espanso si scorre al suo interno senza cambiare blocco.
      if (descriptionScroll) {
        if (descriptionScroll.startY === null || event.touches.length !== 1) return;
        const delta = descriptionScroll.startY - event.touches[0].clientY;
        if (Math.abs(delta) > 5) {
          descriptionScroll.moved = true;
          descriptionScroll.element.scrollTop = descriptionScroll.startTop + delta;
          touchMoved = true;
          event.preventDefault();
        }
        return;
      }
      if (touchStartY === null) return;
      // Blocca solo lo scorrimento del gesto: un tap resta valido.
      if (Math.abs(touchStartY - event.touches[0].clientY) > 8) {
        touchMoved = true;
        event.preventDefault();
      }
    },
    { passive: false }
  );
  feed.addEventListener(
    'touchend',
    (event) => {
      lastTouchAt = Date.now();
      if (descriptionScroll) {
        if (descriptionScroll.moved) touchMoved = true;
        descriptionScroll = null;
        touchStartY = null;
        return;
      }
      if (touchStartY === null) return;
      const endY = event.changedTouches.length ? event.changedTouches[0].clientY : touchStartY;
      const delta = touchStartY - endY;
      touchStartY = null;
      if (Math.abs(delta) < SWIPE_THRESHOLD) return;
      if (delta > 0) goNext();
      else goPrevious();
    },
    { passive: true }
  );
  feed.addEventListener(
    'touchcancel',
    () => {
      touchStartY = null;
      descriptionScroll = null;
    },
    { passive: true }
  );

  // Un tap ovunque sul feed apre il blocco; gli swipe non devono aprirlo.
  feed.addEventListener('click', (event) => {
    const toggle = event.target.closest('.explore-slide__toggle');
    if (toggle) {
      const slide = toggle.closest('.explore-slide');
      const description = slide
        ? slide.querySelector('.explore-slide__description')
        : null;
      setDescriptionExpanded(
        slide,
        !(description && description.classList.contains('is-expanded'))
      );
      return;
    }
    const caption = event.target.closest('.explore-slide__caption');
    if (caption) {
      const slide = caption.closest('.explore-slide');
      const toggleButton = caption.querySelector('.explore-slide__toggle');
      if (slide && toggleButton && !toggleButton.hidden) {
        setDescriptionExpanded(slide, true);
      }
      return;
    }
    if (busy) return;
    if (event.target.closest('a, button')) return;
    if (touchMoved && Date.now() - lastTouchAt < 500) return;
    openCurrent();
  });

  feed.addEventListener('keydown', (event) => {
    if (event.key !== 'Enter' || event.target !== activeSlide || busy) return;
    event.preventDefault();
    openCurrent();
  });

  feed.addEventListener(
    'wheel',
    (event) => {
      // Il testo espanso scorre con la rotellina senza navigare il feed.
      if (event.target.closest('.explore-slide__description.is-expanded')) return;
      event.preventDefault();
      if (event.ctrlKey || event.metaKey) return;
      if (busy) return;

      wheelDelta += event.deltaY;
      if (Math.abs(wheelDelta) < WHEEL_THRESHOLD) return;

      const now = Date.now();
      if (now - lastWheelAt < WHEEL_COOLDOWN_MS) {
        wheelDelta = 0;
        return;
      }
      lastWheelAt = now;
      const direction = wheelDelta > 0 ? 'next' : 'previous';
      wheelDelta = 0;
      if (direction === 'next') goNext();
      else goPrevious();
    },
    { passive: false }
  );

  document.addEventListener('keydown', (event) => {
    const interactive = event.target.closest
      ? event.target.closest('button, a, input, textarea, select')
      : null;
    if (interactive && (event.key === ' ' || event.key === 'Enter')) return;

    const expandedDescription =
      (event.target.closest &&
        event.target.closest('.explore-slide__description.is-expanded')) ||
      activeSlide.querySelector('.explore-slide__description.is-expanded');
    if (expandedDescription) {
      const page = expandedDescription.clientHeight * 0.85;
      if (event.key === 'Escape') {
        const slide = expandedDescription.closest('.explore-slide');
        const toggle = slide ? slide.querySelector('.explore-slide__toggle') : null;
        setDescriptionExpanded(slide, false);
        if (toggle) toggle.focus();
        event.preventDefault();
        return;
      }
      if (event.key === 'ArrowDown') {
        expandedDescription.scrollTop += 40;
        event.preventDefault();
        return;
      }
      if (event.key === 'ArrowUp') {
        expandedDescription.scrollTop -= 40;
        event.preventDefault();
        return;
      }
      if (event.key === 'PageDown' || event.key === ' ') {
        expandedDescription.scrollTop += page;
        event.preventDefault();
        return;
      }
      if (event.key === 'PageUp') {
        expandedDescription.scrollTop -= page;
        event.preventDefault();
        return;
      }
    }

    if (event.key === 'ArrowDown' || event.key === 'PageDown' || event.key === ' ') {
      event.preventDefault();
      goNext();
    } else if (event.key === 'ArrowUp' || event.key === 'PageUp') {
      event.preventDefault();
      goPrevious();
    }
  });

  // iOS: nessun pinch-zoom e nessun doppio tap sul feed.
  ['gesturestart', 'gesturechange'].forEach((type) => {
    document.addEventListener(type, (event) => event.preventDefault(), { passive: false });
  });
  feed.addEventListener('dblclick', (event) => event.preventDefault());

  syncDescription(activeSlide);
  window.addEventListener('resize', () => syncDescription(activeSlide));
  if (document.fonts && document.fonts.ready) {
    document.fonts.ready.then(() => syncDescription(activeSlide));
  }

  preloadNext();
})();
