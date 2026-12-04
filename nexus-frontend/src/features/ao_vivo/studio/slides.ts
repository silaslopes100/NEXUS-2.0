/** PDFs de slides: cada página vira um ImageBitmap (para o canvas) e uma miniatura. */
import { GlobalWorkerOptions, getDocument, type PDFDocumentProxy } from 'pdfjs-dist';
import workerUrl from 'pdfjs-dist/build/pdf.worker.min.mjs?url';
import { urlArquivo } from '@/lib/uploadDireto';
import { LARGURA } from './cenas';

GlobalWorkerOptions.workerSrc = workerUrl;

const LARGURA_MINIATURA = 192;

async function renderizar(pdf: PDFDocumentProxy, numero: number, largura: number): Promise<HTMLCanvasElement> {
  const pagina = await pdf.getPage(numero);
  const base = pagina.getViewport({ scale: 1 });
  const viewport = pagina.getViewport({ scale: largura / base.width });
  const canvas = document.createElement('canvas');
  canvas.width = Math.round(viewport.width);
  canvas.height = Math.round(viewport.height);
  const ctx = canvas.getContext('2d')!;
  ctx.fillStyle = '#ffffff';
  ctx.fillRect(0, 0, canvas.width, canvas.height);
  await pagina.render({ canvasContext: ctx, viewport }).promise;
  pagina.cleanup();
  return canvas;
}

export class DocumentoSlides {
  private paginas = new Map<number, Promise<ImageBitmap>>();
  private miniaturas = new Map<number, Promise<string>>();

  private constructor(private pdf: PDFDocumentProxy) {}

  static async abrir(url: string): Promise<DocumentoSlides> {
    const pdf = await getDocument({ url: urlArquivo(url) }).promise;
    return new DocumentoSlides(pdf);
  }

  get total(): number {
    return this.pdf.numPages;
  }

  /** Página em alta (largura do quadro), com cache. */
  pagina(numero: number): Promise<ImageBitmap> {
    let p = this.paginas.get(numero);
    if (!p) {
      p = renderizar(this.pdf, numero, LARGURA * 1.5).then((c) => createImageBitmap(c));
      this.paginas.set(numero, p);
    }
    return p;
  }

  miniatura(numero: number): Promise<string> {
    let p = this.miniaturas.get(numero);
    if (!p) {
      p = renderizar(this.pdf, numero, LARGURA_MINIATURA).then((c) => c.toDataURL('image/jpeg', 0.7));
      this.miniaturas.set(numero, p);
    }
    return p;
  }

  async fechar() {
    for (const p of this.paginas.values()) p.then((b) => b.close()).catch(() => undefined);
    this.paginas.clear();
    this.miniaturas.clear();
    await this.pdf.destroy();
  }
}

/** Número de páginas de um PDF local (antes do envio). */
export async function contarPaginas(arquivo: File): Promise<number | null> {
  try {
    const pdf = await getDocument({ data: new Uint8Array(await arquivo.arrayBuffer()) }).promise;
    const total = pdf.numPages;
    await pdf.destroy();
    return total;
  } catch {
    return null;
  }
}
