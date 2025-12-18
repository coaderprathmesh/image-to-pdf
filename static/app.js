(function () {
  const form = document.getElementById('convert-form');
  const input = document.getElementById('files');
  const fileListEl = document.getElementById('file-list');
  const selectionSummary = document.getElementById('selection-summary');
  const resultEl = document.getElementById('result');
  const progressEl = document.getElementById('progress');
  const submitBtn = document.getElementById('submitBtn');
  const resetBtn = document.getElementById('resetBtn');

  function bytesToSize(bytes) {
    if (!bytes && bytes !== 0) return '';
    const sizes = ['B', 'KB', 'MB', 'GB'];
    if (bytes === 0) return '0 B';
    const i = Math.floor(Math.log(bytes) / Math.log(1024));
    return `${(bytes / Math.pow(1024, i)).toFixed(1)} ${sizes[i]}`;
  }

  function clearUI() {
    fileListEl.innerHTML = '';
    selectionSummary.textContent = '';
    resultEl.innerHTML = '';
    submitBtn.disabled = true;
    resetBtn.disabled = true;
    progressEl.hidden = true;
  }

  function renderFileList(filesArray) {
    fileListEl.innerHTML = '';
    filesArray.forEach((f, idx) => {
      const li = document.createElement('li');
      li.textContent = `${idx + 1}. ${f.name} (${bytesToSize(f.size)})`;
      fileListEl.appendChild(li);
    });
    selectionSummary.textContent = `${filesArray.length} file${filesArray.length === 1 ? '' : 's'} selected.`;
  }

  input.addEventListener('change', () => {
    resultEl.innerHTML = '';
    const filesArray = Array.from(input.files || []);
    if (filesArray.length === 0) {
      clearUI();
      return;
    }
    renderFileList(filesArray);
    submitBtn.disabled = false;
    resetBtn.disabled = false;
  });

  resetBtn.addEventListener('click', () => {
    input.value = '';
    clearUI();
    input.focus();
  });

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    resultEl.innerHTML = '';

    const filesArray = Array.from(input.files || []);
    if (filesArray.length === 0) {
      resultEl.innerHTML = '<p role="alert">Please choose at least one image.</p>';
      return;
    }

    submitBtn.disabled = true;
    resetBtn.disabled = true;
    progressEl.hidden = false;

    try {
      const fd = new FormData();
      // Preserve order by appending in the same sequence shown in the list
      for (const f of filesArray) {
        fd.append('files', f, f.name);
      }

      const resp = await fetch('/api/convert', {
        method: 'POST',
        body: fd,
      });

      const data = await resp.json().catch(() => ({}));
      if (!resp.ok) {
        const msg = data?.detail || 'Failed to create PDF.';
        throw new Error(msg);
      }

      // Show download button
      const link = document.createElement('a');
      link.href = data.download_url;
      link.className = 'button primary';
      link.textContent = 'Download PDF';
      link.setAttribute('aria-label', 'Download the generated PDF');
      link.download = 'images-to-pdf.pdf';

      const successMsg = document.createElement('p');
      successMsg.className = 'success';
      successMsg.textContent = 'PDF created successfully. You can download it below:';

      resultEl.innerHTML = '';
      resultEl.appendChild(successMsg);
      resultEl.appendChild(link);

      // Reset selection to encourage fresh selection for next conversion
      input.value = '';
      fileListEl.innerHTML = '';
      selectionSummary.textContent = '';
    } catch (err) {
      resultEl.innerHTML = `<p role="alert" class="error">${(err && err.message) || 'An error occurred.'}</p>`;
    } finally {
      progressEl.hidden = true;
      submitBtn.disabled = true; // stays disabled until next selection
      resetBtn.disabled = true;
    }
  });
})();
