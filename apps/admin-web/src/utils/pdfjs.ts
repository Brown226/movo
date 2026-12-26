import '../polyfills';

let pdfjsPromise: Promise<any> | null = null;

/** 由 scripts/build-pdfjs-worker.mjs 生成，内置 ReadableStream 异步迭代等老内核 polyfill。 */
export function getPdfWorkerUrl(): string {
  const base = import.meta.env.BASE_URL || '/';
  return `${base.endsWith('/') ? base : `${base}/`}pdfjs/pdf.worker.compat.mjs`;
}

export function loadPdfjs() {
  if (!pdfjsPromise) {
    pdfjsPromise = import('pdfjs-dist/legacy/build/pdf.mjs').then((pdfjs) => {
      pdfjs.GlobalWorkerOptions.workerSrc = getPdfWorkerUrl();
      return pdfjs;
    });
  }
  return pdfjsPromise;
}
