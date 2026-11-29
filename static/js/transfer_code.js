/* Copia dei codici di trasferimento e di recupero con fallback di selezione. */

(function () {
  function setLabel(button, text) {
    // Aggiorna solo il testo: l'icona del pulsante resta al suo posto.
    const label = button.querySelector('.btn__label') || button;
    label.textContent = text;
  }

  function setupCopy(buttonId, codeElementId, code) {
    const button = document.getElementById(buttonId);
    const codeElement = document.getElementById(codeElementId);

    if (!button || !codeElement || !code) return;

    button.addEventListener('click', async () => {
      try {
        await navigator.clipboard.writeText(String(code));
        setLabel(button, 'Copiato');
      } catch (_) {
        const range = document.createRange();
        range.selectNodeContents(codeElement);
        const selection = window.getSelection();
        selection.removeAllRanges();
        selection.addRange(range);
        setLabel(button, 'Seleziona e copia');
      }
    });
  }

  document.addEventListener('DOMContentLoaded', () => {
    setupCopy('copyTransferCode', 'transferCode', window.TRANSFER_CODE);
    setupCopy('copyAdminCode', 'claimCode', window.CLAIM_CODE);
  });
})();
