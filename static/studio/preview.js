// Vista previa del QR mientras se completa el formulario
(() => {
  const panel = document.querySelector('[data-preview-url]');
  if (!panel) return;
  const form = panel.closest('form');
  const art = panel.querySelector('.qr-art');
  const img = art.querySelector('img');
  const status = panel.querySelector('[role=status]');
  let timer, request;

  async function update() {
    request?.abort();
    request = new AbortController();
    const data = new FormData(form);
    data.set('pk', panel.dataset.pk);
    try {
      const response = await fetch(panel.dataset.previewUrl, { method: 'POST', body: data, signal: request.signal });
      if (!response.ok || !response.headers.get('content-type').startsWith('image/')) {
        art.hidden = true;
        status.textContent = response.status === 400
          ? await response.text()
          : 'No se pudo generar la vista previa. Recargá la página.';
        return;
      }
      URL.revokeObjectURL(img.src);
      img.src = URL.createObjectURL(await response.blob());
      art.hidden = false;
      status.textContent = data.get('kind') === 'dynamic' && !panel.dataset.pk
        ? 'Es una muestra: el enlace definitivo se crea al guardar.'
        : 'Así se ve con los cambios actuales.';
    } catch (error) {
      if (error.name !== 'AbortError') status.textContent = 'Sin conexión con el servidor.';
    }
  }

  const schedule = () => { clearTimeout(timer); timer = setTimeout(update, 300); };
  form.addEventListener('input', schedule);
  form.addEventListener('change', schedule);
  if (form.querySelector('[name=content]').value) update();
})();
