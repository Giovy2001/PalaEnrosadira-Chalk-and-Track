// Riduce la foto nel browser prima dell'upload.
// Il server continua a validare, ritagliare e salvare l'immagine: qui l'obiettivo
// e' solo evitare di inviare byte che verrebbero comunque scartati.

(function () {
  'use strict';

  const MAX_WIDTH = 1080;
  const TARGET_RATIO = 7 / 10;
  const JPEG_QUALITY = 0.85;

  function formatBytes(size) {
    const bytes = Number(size) || 0;
    if (bytes < 1024) return `${bytes} B`;
    const unit = bytes >= 1024 * 1024 ? 'MB' : 'KB';
    const value = bytes / (unit === 'MB' ? 1024 * 1024 : 1024);
    return `${new Intl.NumberFormat('it-IT', { maximumFractionDigits: 1 }).format(value)} ${unit}`;
  }

  function decodeWithBitmap(file) {
    if (typeof createImageBitmap !== 'function') {
      return Promise.reject(new Error('createImageBitmap non disponibile'));
    }
    return createImageBitmap(file, { imageOrientation: 'from-image' });
  }

  function decodeWithImage(file) {
    return new Promise((resolve, reject) => {
      const url = URL.createObjectURL(file);
      const image = new Image();
      image.onload = () => {
        URL.revokeObjectURL(url);
        resolve(image);
      };
      image.onerror = () => {
        URL.revokeObjectURL(url);
        reject(new Error('Impossibile decodificare l\'immagine'));
      };
      image.src = url;
    });
  }

  async function decode(file) {
    try {
      return await decodeWithBitmap(file);
    } catch (_) {
      return decodeWithImage(file);
    }
  }

  // Stessa matematica di scripts/image_handler.py::crop, con guardie sui pixel.
  function cropBox(width, height) {
    let cropWidth;
    let cropHeight;
    if (width / height > TARGET_RATIO) {
      cropWidth = Math.floor(height * TARGET_RATIO);
      cropHeight = height;
    } else {
      cropWidth = width;
      cropHeight = Math.floor(width / TARGET_RATIO);
    }

    cropWidth = Math.max(1, Math.min(width, cropWidth));
    cropHeight = Math.max(1, Math.min(height, cropHeight));
    return {
      left: Math.max(0, Math.floor((width - cropWidth) / 2)),
      top: Math.max(0, Math.floor((height - cropHeight) / 2)),
      width: cropWidth,
      height: cropHeight
    };
  }

  function encodeJpeg(canvas) {
    return new Promise((resolve, reject) => {
      canvas.toBlob(
        (blob) => (blob ? resolve(blob) : reject(new Error('Codifica JPEG fallita'))),
        'image/jpeg',
        JPEG_QUALITY
      );
    });
  }

  async function preprocess(file) {
    if (!file || !file.size) return null;

    const source = await decode(file);
    try {
      const width = source.naturalWidth || source.width;
      const height = source.naturalHeight || source.height;
      if (!width || !height) return null;

      const box = cropBox(width, height);
      const scale = box.width > MAX_WIDTH ? MAX_WIDTH / box.width : 1;
      const outWidth = scale === 1 ? box.width : MAX_WIDTH;
      const outHeight = scale === 1 ? box.height : Math.max(1, Math.floor(box.height * scale));

      const canvas = document.createElement('canvas');
      canvas.width = outWidth;
      canvas.height = outHeight;
      const context = canvas.getContext('2d');
      if (!context) return null;
      context.imageSmoothingEnabled = true;
      context.imageSmoothingQuality = 'high';
      context.drawImage(source, box.left, box.top, box.width, box.height, 0, 0, outWidth, outHeight);

      const blob = await encodeJpeg(canvas);
      const stem = (file.name || 'image').replace(/\.[^.]+$/, '') || 'image';
      const processed = new File([blob], `${stem}.jpg`, {
        type: 'image/jpeg',
        lastModified: Date.now()
      });

      return processed;
    } finally {
      if (typeof source.close === 'function') source.close();
    }
  }

  function replaceInputFile(input, file) {
    try {
      const transfer = new DataTransfer();
      transfer.items.add(file);
      input.files = transfer.files;
      return input.files.length === 1 && input.files[0].size === file.size;
    } catch (_) {
      return false;
    }
  }

  function showInfo(element, message) {
    if (!element) return;
    element.textContent = message;
    element.hidden = false;
  }

  document.addEventListener('DOMContentLoaded', () => {
    const form = document.getElementById('uploadForm');
    const input = document.getElementById('imageInput');
    const button = document.getElementById('next1');
    const buttonLabelElement = document.getElementById('next1Label');
    const info = document.getElementById('uploadInfo');
    if (!form || !input || !button) return;

    const buttonLabel = buttonLabelElement ? buttonLabelElement.textContent : button.textContent;

    form.addEventListener('submit', async (event) => {
      const file = input.files && input.files[0];
      if (!file) return; // L'input required gestisce il caso vuoto.

      event.preventDefault();
      button.disabled = true;
      if (buttonLabelElement) buttonLabelElement.textContent = 'Elaborazione…';
      else button.textContent = 'Elaborazione…';

      let processed = null;
      try {
        processed = await preprocess(file);
        if (processed && processed.size < file.size && replaceInputFile(input, processed)) {
          showInfo(info, `Foto pronta per l'upload: ${formatBytes(file.size)} → ${formatBytes(processed.size)}`);
        } else if (processed) {
          // Non peggiorare l'upload: il server applica comunque crop e resize.
          showInfo(info, `Foto già leggera: viene inviata l'originale (${formatBytes(file.size)}).`);
        } else {
          showInfo(info, 'Anteprima non disponibile: viene inviata la foto originale.');
        }
      } catch (_) {
        showInfo(info, 'Anteprima non disponibile: viene inviata la foto originale.');
      } finally {
        button.disabled = false;
        if (buttonLabelElement) buttonLabelElement.textContent = buttonLabel;
        else button.textContent = buttonLabel;
        // submit() nativo: mantiene redirect, sessione e pagine di errore del server.
        form.submit();
      }
    });
  });
})();
