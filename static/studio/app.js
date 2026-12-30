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

const qrEditorForm = document.querySelector('[data-qr-preview-url]');
if (qrEditorForm) {
  const previewImage = qrEditorForm.querySelector('[data-preview-image]');
  const previewPlaceholder = qrEditorForm.querySelector('[data-preview-placeholder]');
  const previewMessage = qrEditorForm.querySelector('[data-preview-message]');
  const previewStatus = qrEditorForm.querySelector('[data-preview-status]');
  let previewTimer;
  let previewController;
  let previewObjectUrl;

  const renderPreview = async () => {
    previewController?.abort();
    const formData = new FormData(qrEditorForm);
    qrEditorForm.querySelectorAll('[disabled][name]').forEach((field) => {
      if (!formData.has(field.name)) formData.append(field.name, field.value);
    });
    if (!formData.get('name') || !formData.get('content_type') || !formData.get('content')) {
      previewImage.hidden = true;
      previewPlaceholder.hidden = false;
      previewMessage.textContent = 'Completá nombre, tipo y contenido para ver el QR.';
      previewStatus.textContent = 'Esperando contenido';
      return;
    }

    previewStatus.textContent = 'Generando...';
    const controller = new AbortController();
    previewController = controller;
    try {
      const response = await fetch(qrEditorForm.dataset.qrPreviewUrl, {
        method: 'POST',
        body: formData,
        credentials: 'same-origin',
        signal: controller.signal,
      });
      if (!response.ok) throw new Error('Preview request failed');

      const nextObjectUrl = URL.createObjectURL(await response.blob());
      if (previewObjectUrl) URL.revokeObjectURL(previewObjectUrl);
      previewObjectUrl = nextObjectUrl;
      previewImage.src = nextObjectUrl;
      previewImage.hidden = false;
      previewPlaceholder.hidden = true;
      previewStatus.textContent = 'Actualizada';
    } catch (error) {
      if (error.name === 'AbortError') return;
      previewImage.hidden = true;
      previewPlaceholder.hidden = false;
      previewMessage.textContent = 'Revisá los datos para generar la vista previa.';
      previewStatus.textContent = 'No disponible';
    }
  };

  const schedulePreview = () => {
    window.clearTimeout(previewTimer);
    previewTimer = window.setTimeout(renderPreview, 350);
  };

  qrEditorForm.addEventListener('input', schedulePreview);
  qrEditorForm.addEventListener('change', schedulePreview);
  if (qrEditorForm.querySelector('[name="content"]')?.value) schedulePreview();
  window.addEventListener('pagehide', () => {
    previewController?.abort();
    if (previewObjectUrl) URL.revokeObjectURL(previewObjectUrl);
  });
}