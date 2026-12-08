document.querySelector('[data-swap]')?.addEventListener('click', () => {
  const origin = document.getElementById('origin');
  const destination = document.getElementById('destination');
  [origin.value, destination.value] = [destination.value, origin.value];
});
document.querySelectorAll('[data-print]').forEach(button => {
  button.addEventListener('click', () => window.print());
});
document.querySelectorAll('form[data-confirm]').forEach(form => {
  form.addEventListener('submit', event => {
    if (!window.confirm(form.dataset.confirm)) event.preventDefault();
  });
});
