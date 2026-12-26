// Phone builds share and print through expo-sharing / expo-print instead; the browser
// version is webPdf.web.ts. These stubs keep the web-only PDF libraries out of the app.

export async function createPdfBlob(_html: string): Promise<Blob> {
  throw new Error('Web only');
}

export async function sharePdf(_blob: Blob, _fileName: string): Promise<'shared' | 'downloaded' | 'cancelled'> {
  throw new Error('Web only');
}

export function canShareFiles() {
  return false;
}
