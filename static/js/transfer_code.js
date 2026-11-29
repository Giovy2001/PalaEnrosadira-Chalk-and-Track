/* Copia del codice di trasferimento con fallback di selezione manuale. */

document.addEventListener('DOMContentLoaded', () => {
  const button = document.getElementById('copyTransferCode');
  const codeElement = document.getElementById('transferCode');
  const code = window.TRANSFER_CODE;

  if (!button || !codeElement || !code) return;

  button.addEventListener('click', async () => {
    try {
      await navigator.clipboard.writeText(String(code));
      button.textContent = 'Copiato';
    } catch (_) {
      const range = document.createRange();
      range.selectNodeContents(codeElement);
      const selection = window.getSelection();
      selection.removeAllRanges();
      selection.addRange(range);
      button.textContent = 'Seleziona e copia';
    }
  });
});
