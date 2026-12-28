document.addEventListener('click', async (event) => {
  const copyButton = event.target.closest('[data-copy]');
  if (copyButton) {
    try {
      await navigator.clipboard.writeText(copyButton.dataset.copy);
      copyButton.innerHTML = '<i class="bi bi-check2"></i>';
      window.setTimeout(() => { copyButton.innerHTML = '<i class="bi bi-copy"></i>'; }, 1400);
    } catch {
      copyButton.title = 'No se pudo copiar';
    }
  }
});

document.addEventListener('submit', (event) => {
  const form = event.target.closest('[data-confirm]');
  if (form && !window.confirm(form.dataset.confirm)) event.preventDefault();
});

document.querySelectorAll('input, select, textarea').forEach((field) => {
  if (!field.classList.contains('form-control') && field.type !== 'checkbox') {
    field.classList.add('form-control');
  }
});