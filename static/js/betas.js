/* Gestione bete: aggiunta, modifica ed eliminazione via API JSON. */

(function () {
  const list = document.getElementById('betaList');
  if (!list) return;

  const routeId = Number(list.dataset.routeId);
  const form = document.getElementById('betaForm');
  const editForm = document.getElementById('betaEditForm');
  const editTitle = document.getElementById('betaEditTitle');
  const editBody = document.getElementById('betaEditBody');
  const canManage = window.BETA_CAN_MANAGE === true;
  const endpoints = window.API_URLS || {};
  if (!Number.isInteger(routeId) || routeId <= 0) return;

  function showError(message) {
    if (typeof window.showUiError === 'function') {
      window.showUiError(message, 'betaError');
    }
  }

  function clearError() {
    if (typeof window.clearUiError === 'function') {
      window.clearUiError('betaError');
    }
  }

  function betaElement(beta) {
    const wrapper = document.createElement('div');
    wrapper.className = 'beta';
    wrapper.dataset.betaId = beta.beta_id;

    const title = document.createElement('strong');
    title.textContent = beta.title;
    const body = document.createElement('p');
    body.textContent = beta.body;
    wrapper.append(title, body);

    if (canManage) {
      const actions = document.createElement('div');
      actions.className = 'beta-actions';

      const edit = document.createElement('button');
      edit.type = 'button';
      edit.className = 'btn btn--ghost beta-edit';
      edit.dataset.betaId = beta.beta_id;
      edit.dataset.title = beta.title;
      edit.dataset.body = beta.body;
      edit.textContent = 'Modifica';

      const remove = document.createElement('button');
      remove.type = 'button';
      remove.className = 'btn btn--danger beta-delete';
      remove.dataset.betaId = beta.beta_id;
      remove.textContent = 'Elimina';

      actions.append(edit, remove);
      wrapper.append(actions);
    }
    return wrapper;
  }

  function renderBetas(betas) {
    list.replaceChildren();
    if (!Array.isArray(betas) || betas.length === 0) {
      const empty = document.createElement('p');
      empty.id = 'betaEmpty';
      empty.className = 'empty-state';
      empty.textContent = 'Nessuna beta per questo blocco.';
      list.append(empty);
      return;
    }
    betas.forEach((beta) => list.append(betaElement(beta)));
  }

  async function request(url, payload) {
    if (!url || typeof window.appFetch !== 'function') {
      throw new Error('Endpoint non disponibile');
    }
    const response = await window.appFetch(url, {
      method: 'POST',
      body: JSON.stringify(payload)
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok || !data.success) {
      throw new Error(data.message || 'Operazione non riuscita');
    }
    return data.betas;
  }

  function openEdit(button) {
    if (!editForm || !editTitle || !editBody) return;
    clearError();
    editForm.dataset.betaId = button.dataset.betaId || '';
    editTitle.value = button.dataset.title || '';
    editBody.value = button.dataset.body || '';
    editForm.hidden = false;
    editForm.scrollIntoView({ behavior: 'smooth', block: 'center' });
    editTitle.focus();
  }

  function closeEdit() {
    if (!editForm) return;
    editForm.hidden = true;
    delete editForm.dataset.betaId;
  }

  if (form) {
    form.addEventListener('submit', async (event) => {
      event.preventDefault();
      clearError();
      const title = form.elements.title.value.trim();
      const body = form.elements.body.value.trim();
      if (!title || !body) {
        showError('Inserisci titolo e testo della beta.');
        return;
      }
      try {
        renderBetas(
          await request(endpoints.addBeta, { route_id: routeId, title, body })
        );
        form.reset();
      } catch (error) {
        showError(error.message);
      }
    });
  }

  if (editForm) {
    editForm.addEventListener('submit', async (event) => {
      event.preventDefault();
      clearError();
      const betaId = Number(editForm.dataset.betaId);
      const title = editTitle ? editTitle.value.trim() : '';
      const body = editBody ? editBody.value.trim() : '';
      if (!Number.isInteger(betaId) || betaId <= 0 || !title || !body) {
        showError('Inserisci titolo e testo della beta.');
        return;
      }
      try {
        renderBetas(
          await request(endpoints.editBeta, { route_id: routeId, beta_id: betaId, title, body })
        );
        closeEdit();
      } catch (error) {
        showError(error.message);
      }
    });

    const cancel = document.getElementById('betaEditCancel');
    if (cancel) cancel.addEventListener('click', closeEdit);
  }

  list.addEventListener('click', async (event) => {
    const button = event.target.closest('button');
    if (!button) return;
    const betaId = Number(button.dataset.betaId);

    if (button.classList.contains('beta-delete')) {
      if (!window.confirm('Eliminare questa beta?')) return;
      clearError();
      try {
        renderBetas(
          await request(endpoints.delBeta, { route_id: routeId, beta_id: betaId })
        );
        closeEdit();
      } catch (error) {
        showError(error.message);
      }
      return;
    }

    if (button.classList.contains('beta-edit')) {
      openEdit(button);
    }
  });
})();
