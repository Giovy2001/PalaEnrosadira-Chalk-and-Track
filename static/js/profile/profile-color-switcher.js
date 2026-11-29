/* Selettore colore profilo: 8 colori, sincronizzati con il backend. */

(function () {
  'use strict';

  let currentColorId = 0;

  function paletteColor(colorId) {
    const cssVar = `--user-color-${Number(colorId) + 1 || 1}`;
    const value = getComputedStyle(document.documentElement).getPropertyValue(cssVar).trim();
    return value || '#3A86FF';
  }

  function profileIconUrl(colorId) {
    const template = window.PROFILE_ICON_TEMPLATE || '/static/icons/profile/Icon_{id}.png';
    const id = Number(colorId) || 0;
    return template.replace('{id}', String(id));
  }

  function profileManifestUrl(colorId) {
    const template = window.MANIFEST_URL_TEMPLATE || '/static/icons/site-color-{id}.webmanifest';
    const id = Number(colorId) || 0;
    return template.replace('{id}', String(id));
  }

  function updateWebsiteIcon(colorId) {
    const id = Number(colorId) || 0;
    const iconUrl = `${profileIconUrl(id)}?v=${id}`;
    for (const elementId of ['apple-icon', 'favicon-32', 'favicon-16']) {
      const link = document.getElementById(elementId);
      if (link) link.href = iconUrl;
    }
    const manifest = document.getElementById('manifest');
    if (manifest) manifest.href = profileManifestUrl(id);
  }

  function applyColor(colorId) {
    const id = Number(colorId) || 0;
    const swatch = document.getElementById('profile-color-active');
    const image = document.getElementById('profile-image');
    if (swatch) swatch.style.backgroundColor = paletteColor(id);
    if (image) image.src = profileIconUrl(id);
    updateWebsiteIcon(id);
  }

  function setColor(colorId) {
    currentColorId = Number(colorId) || 0;
    applyColor(currentColorId);
    localStorage.setItem('chalk_and_track_color', String(currentColorId));
  }

  function currentUsername() {
    return typeof window.getUsername === 'function' ? window.getUsername() : (window.APP_USER || null);
  }

  async function switch_profile_color() {
    const next = (currentColorId + 1) % 8;
    const username = currentUsername();
    if (!username || typeof window.appFetch !== 'function') {
      setColor(next);
      return;
    }
    try {
      const endpoints = window.API_URLS || {};
      const response = await window.appFetch(endpoints.updateColor || '/backend_update_color', {
        method: 'POST',
        body: JSON.stringify({ username, color_id: next })
      });
      const data = await response.json();
      if (!response.ok || !data.success) throw new Error(data.message || 'Aggiornamento non riuscito');
      setColor(next);
      if (typeof window.clearUiError === 'function') window.clearUiError();
    } catch (error) {
      if (typeof window.showUiError === 'function') {
        window.showUiError('Impossibile aggiornare il colore del profilo. Riprova più tardi.');
      }
      applyColor(currentColorId);
    }
  }

  window.setColor = setColor;
  window.switch_profile_color = switch_profile_color;
})();
