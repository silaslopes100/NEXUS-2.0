/**
 * Marca da instalação nos arquivos estáticos do build (título, theme-color, favicon, ícones PWA,
 * manifest e página offline). Esses arquivos precisam de URL fixa, então não dá para trocá-los em
 * tempo de execução como o resto da marca: o plugin lê `${VITE_API_BASE_URL}/instalacao/config` no
 * fim do build e sobrescreve as cópias em `dist/`. O Console gera um novo deploy do frontend quando
 * nome, logo ou cores mudam.
 *
 * Sem API configurada, ou com a config padrão (versão 0), os arquivos do repositório valem.
 * Com MARCA_OBRIGATORIA=1 (deploys criados pelo Console), falhar ao ler a marca derruba o build:
 * melhor não publicar do que publicar o cliente com a marca de outro.
 */
import { readFile, writeFile } from 'node:fs/promises';
import path from 'node:path';
import type { Plugin } from 'vite';

interface ConfigMarca {
  versao: number;
  marca: { nome: string; nome_curto: string; subtitulo: string };
  tema: { padrao: 'escuro' | 'claro'; cor_destaque: string };
  icones: Record<string, string>;
}

/** Chave do ícone gerado pela API -> arquivo publicado (mesmos nomes de public/). */
export const ICONES_PUBLICOS: Record<string, string> = {
  favicon: 'favicon.ico',
  'favicon-16': 'icons/favicon-16.png',
  'favicon-32': 'icons/favicon-32.png',
  'favicon-64': 'icons/favicon-64.png',
  'apple-touch': 'icons/apple-touch-icon.png',
  'icon-192': 'icons/icon-192.png',
  'icon-512': 'icons/icon-512.png',
  'maskable-512': 'icons/icon-maskable-512.png',
};

const FUNDO = { escuro: '#0B0F19', claro: '#F3EFE6' };

export const escaparHtml = (s: string) =>
  s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');

/** Aplica a marca no index.html já gerado (funções puras, testadas em tests/vite-plugin-marca.test.ts). */
export function marcarIndexHtml(html: string, cfg: ConfigMarca): string {
  const titulo = escaparHtml(`${cfg.marca.nome} - ${cfg.marca.subtitulo}`);
  const fundo = FUNDO[cfg.tema.padrao] ?? FUNDO.escuro;
  return html
    .replace(/<title>[^<]*<\/title>/, `<title>${titulo}</title>`)
    .replace(
      /(<meta name="apple-mobile-web-app-title" content=")[^"]*(")/,
      `$1${escaparHtml(cfg.marca.nome_curto)}$2`,
    )
    .replace(/(<meta name="theme-color" content=")[^"]*(" media="\(prefers-color-scheme: dark\)")/, `$1${fundo}$2`)
    .replace(/(<meta name="theme-color" content=")[^"]*(" media="\(prefers-color-scheme: light\)")/, `$1${fundo}$2`);
}

export function marcarManifest(manifest: Record<string, unknown>, cfg: ConfigMarca): Record<string, unknown> {
  const fundo = FUNDO[cfg.tema.padrao] ?? FUNDO.escuro;
  return {
    ...manifest,
    name: `${cfg.marca.nome} - ${cfg.marca.subtitulo}`,
    short_name: cfg.marca.nome_curto,
    background_color: fundo,
    theme_color: fundo,
  };
}

export function marcarOffline(html: string, cfg: ConfigMarca): string {
  return html
    .replace(/<title>[^<]*<\/title>/, `<title>Sem conexão · ${escaparHtml(cfg.marca.nome_curto)}</title>`)
    .replace(/alt="NEXUS"/, `alt="${escaparHtml(cfg.marca.nome_curto)}"`)
    .replace(/background: #FFB800;/, `background: ${/^#[0-9A-Fa-f]{6}$/.test(cfg.tema.cor_destaque) ? cfg.tema.cor_destaque : '#FFB800'};`);
}

/** Muda a versão do cache do service worker: PWAs instalados descartam os ícones antigos. */
export function marcarServiceWorker(js: string, cfg: ConfigMarca): string {
  return js.replace(/const VERSAO = '([^']+)';/, (_, v: string) => `const VERSAO = '${v}-m${Math.trunc(cfg.versao)}';`);
}

export function marcaDaInstalacao(apiBase: string | undefined, obrigatoria = false): Plugin {
  let outDir = 'dist';
  return {
    name: 'marca-da-instalacao',
    apply: 'build',
    configResolved(config) {
      outDir = path.resolve(config.root, config.build.outDir);
    },
    async closeBundle() {
      const base = (apiBase || '').replace(/\/$/, '');
      if (!base) {
        if (obrigatoria) throw new Error('MARCA_OBRIGATORIA=1 exige VITE_API_BASE_URL.');
        return;
      }
      let cfg: ConfigMarca;
      try {
        const resposta = await fetch(`${base}/instalacao/config`);
        if (!resposta.ok) throw new Error(`HTTP ${resposta.status}`);
        cfg = (await resposta.json()) as ConfigMarca;
      } catch (erro) {
        const msg = `Não foi possível ler a marca em ${base}/instalacao/config: ${String(erro)}`;
        if (obrigatoria) throw new Error(msg);
        console.warn(`[marca] ${msg}. Mantendo os arquivos do repositório.`);
        return;
      }
      if (!cfg?.versao) return; // config padrão: os arquivos do repositório já são a marca original

      for (const [chave, destino] of Object.entries(ICONES_PUBLICOS)) {
        const url = cfg.icones?.[chave];
        if (!url) continue;
        const resposta = await fetch(`${base}${url}`);
        if (!resposta.ok) throw new Error(`Ícone ${chave} indisponível (HTTP ${resposta.status}).`);
        await writeFile(path.join(outDir, destino), Buffer.from(await resposta.arrayBuffer()));
      }

      const arquivo = (nome: string) => path.join(outDir, nome);
      await writeFile(arquivo('index.html'), marcarIndexHtml(await readFile(arquivo('index.html'), 'utf-8'), cfg));
      const manifest = JSON.parse(await readFile(arquivo('manifest.webmanifest'), 'utf-8'));
      await writeFile(arquivo('manifest.webmanifest'), JSON.stringify(marcarManifest(manifest, cfg), null, 2));
      await writeFile(arquivo('offline.html'), marcarOffline(await readFile(arquivo('offline.html'), 'utf-8'), cfg));
      await writeFile(arquivo('sw.js'), marcarServiceWorker(await readFile(arquivo('sw.js'), 'utf-8'), cfg));
      console.log(`[marca] ${cfg.marca.nome} (config v${cfg.versao}) aplicada aos arquivos estáticos.`);
    },
  };
}
