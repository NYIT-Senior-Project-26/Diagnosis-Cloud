// Web only (Metro picks this file over webPdf.ts in the browser): builds the summary PDF in
// the page, since expo-print can't write files on the web, and hands it to the browser's
// share sheet or downloads it. Nothing is uploaded; the PDF only exists in memory.

// A4 at 72 dpi, the same page size the phone build uses
const PAGE_W = 595;
const PAGE_H = 842;

/**
 * Renders the summary HTML in a hidden iframe (so its styles can't touch the app),
 * draws it to a canvas and puts it on A4 pages.
 */
export async function createPdfBlob(html: string): Promise<Blob> {
  const [{ default: html2canvas }, { jsPDF }] = await Promise.all([import('html2canvas'), import('jspdf')]);

  const frame = document.createElement('iframe');
  frame.setAttribute('aria-hidden', 'true');
  Object.assign(frame.style, { position: 'fixed', left: '-10000px', top: '0', width: `${PAGE_W}px`, height: `${PAGE_H}px`, border: '0' });
  document.body.appendChild(frame);
  try {
    const doc = frame.contentDocument!;
    doc.open();
    doc.write(html);
    doc.close();
    await Promise.all([...doc.images].map((img) => (img.complete ? null : new Promise((r) => (img.onload = img.onerror = r)))));
    await doc.fonts?.ready;

    const canvas = await html2canvas(doc.body, { scale: 3, backgroundColor: '#ffffff', windowWidth: PAGE_W, windowHeight: PAGE_H });
    const pdf = new jsPDF({ unit: 'pt', format: 'a4' });
    const image = canvas.toDataURL('image/jpeg', 0.92);
    const height = (canvas.height / canvas.width) * PAGE_W;
    // Longer summaries continue onto more pages
    for (let top = 0; top < height - 1; top += PAGE_H) {
      if (top > 0) pdf.addPage();
      pdf.addImage(image, 'JPEG', 0, -top, PAGE_W, height);
    }
    return pdf.output('blob');
  } finally {
    frame.remove();
  }
}

/**
 * Opens the browser's share sheet with the PDF where it can share files (phones, and
 * Chrome, Edge and Safari on desktop); elsewhere downloads it. Call it straight from a
 * click with a ready blob: browsers only allow sharing right after a tap.
 */
export async function sharePdf(blob: Blob, fileName: string): Promise<'shared' | 'downloaded' | 'cancelled'> {
  const file = new File([blob], fileName, { type: 'application/pdf' });
  if (navigator.canShare?.({ files: [file] })) {
    try {
      await navigator.share({ files: [file], title: 'Symptom Check Summary' });
      return 'shared';
    } catch (e) {
      if (e instanceof DOMException && e.name === 'AbortError') return 'cancelled';
      // Not allowed (e.g. the tap was too long ago): fall back to a download
    }
  }
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = fileName;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 10_000);
  return 'downloaded';
}

/** Whether the browser can share files, so the button can say Share or Download. */
export function canShareFiles() {
  try {
    const probe = new File([''], 'x.pdf', { type: 'application/pdf' });
    return Boolean(navigator.canShare?.({ files: [probe] }));
  } catch {
    return false;
  }
}
