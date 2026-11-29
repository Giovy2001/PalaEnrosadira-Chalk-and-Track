/* Disegna le prese salvate sulla foto della via. */

document.addEventListener('DOMContentLoaded', () => {
  const holds = window.holds;
  if (!Array.isArray(holds) || typeof window.createHold !== 'function') return;
  holds.forEach((hold) => window.createHold(hold));
});
