import React, { useEffect, useState } from 'react';
import { TelefoneInput } from '@/components/forms/TelefoneInput';
import { ArrowDown, ArrowLeft, ArrowRight, ArrowUp, ExternalLink, Globe, ImagePlus, Loader2, Plus, Save, Trash2 } from 'lucide-react';
import { enviarArquivoDireto, urlArquivo } from '@/lib/uploadDireto';
import { VideoEmbed } from '@/features/comunicacao/components/CartaoLink';
import { IconeLanding, ItemDestaque, LandingConteudo, PassoLanding, landingApi } from '@/features/landing/api';
import { ICONES_LANDING } from '@/features/landing/icones';

const inputCls = 'w-full px-3 py-2 bg-slate-950 border border-slate-800 rounded-xl text-xs text-white placeholder-slate-500 focus:outline-none focus:border-nexus-yellow';
const MAX_PASSOS = 8;
const MAX_IMAGENS = 10; // igual ao backend (admin/landing.py)
const MAX_DESTAQUES = 10;
const DESTAQUE_VAZIO: ItemDestaque = { titulo: '', citacao: '', nome: '', cargo: '', arquivo: null, link: '' };

const Bloco: React.FC<{ titulo: string; mostrar?: boolean; onMostrar?: (v: boolean) => void; children: React.ReactNode }> = ({
  titulo, mostrar, onMostrar, children,
}) => (
  <fieldset className="space-y-3 rounded-xl border border-slate-800 p-4">
    <legend className="flex items-center gap-3 px-1 text-xs font-bold uppercase tracking-wider text-slate-300">
      {titulo}
      {onMostrar && (
        <label className="flex items-center gap-1.5 text-[11px] font-semibold normal-case tracking-normal text-slate-400">
          <input type="checkbox" checked={!!mostrar} onChange={(e) => onMostrar(e.target.checked)} /> Mostrar na página
        </label>
      )}
    </legend>
    {children}
  </fieldset>
);

const Campo: React.FC<{ rotulo: string; dica?: string; className?: string; children: React.ReactNode }> = ({ rotulo, dica, className = '', children }) => (
  <label className={`block space-y-1 ${className}`}>
    <span className="text-[11px] font-semibold text-slate-400">{rotulo}</span>
    {children}
    {dica && <span className="block text-[11px] text-slate-500">{dica}</span>}
  </label>
);

/** Editor do conteúdo da página inicial pública (textos, passos, seções e contato). */
export const LandingConfigCard: React.FC<{ onSalvo: (msg: string, erro?: boolean) => void }> = ({ onSalvo }) => {
  const [c, setC] = useState<LandingConteudo | null>(null);
  const [salvando, setSalvando] = useState(false);
  const [enviando, setEnviando] = useState<number | null>(null);

  const [midia, setMidia] = useState<{ i: number; pct: number } | null>(null); // envio da foto/vídeo de um destaque

  useEffect(() => {
    landingApi.obter().then(setC).catch(() => onSalvo('Não foi possível carregar a página inicial.', true));
  }, [onSalvo]);

  if (!c) return <Loader2 className="h-5 w-5 animate-spin text-slate-400" />;

  const salvar = async (e: React.FormEvent) => {
    e.preventDefault();
    setSalvando(true);
    try {
      setC(await landingApi.salvar(c));
      onSalvo('Página inicial salva.');
    } catch (err: any) {
      const detalhe = err.response?.data?.detail;
      onSalvo(typeof detalhe === 'string' ? detalhe : 'Não foi possível salvar: revise o tamanho dos textos.', true);
    } finally {
      setSalvando(false);
    }
  };

  const enviarImagens = async (arquivos: File[]) => {
    const vagas = MAX_IMAGENS - c.destaque.imagens.length;
    if (arquivos.length > vagas) onSalvo(`O carrossel aceita até ${MAX_IMAGENS} fotos: só as primeiras ${vagas} foram enviadas.`, true);
    let enviadas = 0;
    for (const arquivo of arquivos.slice(0, vagas)) {
      if (!/^image\/(jpeg|png|webp)$/.test(arquivo.type)) { onSalvo(`${arquivo.name}: use uma imagem JPG, PNG ou WebP.`, true); continue; }
      if (arquivo.size > 5 * 1024 * 1024) { onSalvo(`${arquivo.name} passa de 5 MB. Reduza o tamanho e tente de novo.`, true); continue; }
      setEnviando(0);
      try {
        const imagem = await enviarArquivoDireto(landingApi.rotaUploadImagem, arquivo, arquivo.name, setEnviando);
        setC((atual) => (atual ? { ...atual, destaque: { ...atual.destaque, imagens: [...atual.destaque.imagens, imagem] } } : atual));
        enviadas += 1;
      } catch (err: any) {
        const detalhe = err.response?.data?.detail;
        onSalvo(typeof detalhe === 'string' ? detalhe : `Não foi possível enviar ${arquivo.name}.`, true);
      } finally {
        setEnviando(null);
      }
    }
    if (enviadas) onSalvo(`${enviadas === 1 ? 'Foto enviada' : `${enviadas} fotos enviadas`}. Clique em Salvar para publicar.`);
  };

  const secao = <K extends 'destaque' | 'turmas' | 'novidades' | 'sobre' | 'contato'>(k: K, campos: Partial<LandingConteudo[K]>) =>
    setC({ ...c, [k]: { ...c[k], ...campos } });
  const passo = (i: number, campos: Partial<PassoLanding>) =>
    setC({ ...c, passos: c.passos.map((p, j) => (j === i ? { ...p, ...campos } : p)) });
  const mover = (i: number, d: -1 | 1) => {
    const passos = [...c.passos];
    [passos[i], passos[i + d]] = [passos[i + d], passos[i]];
    setC({ ...c, passos });
  };
  const destaques = c.destaques ?? { mostrar: false, titulo: '', itens: [] };
  const setDestaques = (campos: Partial<typeof destaques>) => setC({ ...c, destaques: { ...destaques, ...campos } });
  const destaque = (i: number, campos: Partial<ItemDestaque>) =>
    setDestaques({ itens: destaques.itens.map((d, j) => (j === i ? { ...d, ...campos } : d)) });
  const moverDestaque = (i: number, d: -1 | 1) => {
    const itens = [...destaques.itens];
    [itens[i], itens[i + d]] = [itens[i + d], itens[i]];
    setDestaques({ itens });
  };
  const enviarMidia = async (i: number, arquivo?: File) => {
    if (!arquivo) return;
    const video = /^video\/(mp4|webm)$/.test(arquivo.type);
    if (!video && !/^image\/(jpeg|png|webp)$/.test(arquivo.type)) {
      onSalvo(`${arquivo.name}: use uma foto JPG, PNG ou WebP, ou um vídeo MP4 ou WebM.`, true);
      return;
    }
    const limite = video ? 100 : 5;
    if (arquivo.size > limite * 1024 * 1024) { onSalvo(`${arquivo.name} passa de ${limite} MB.`, true); return; }
    setMidia({ i, pct: 0 });
    try {
      const enviado = await enviarArquivoDireto(landingApi.rotaUploadDestaque, arquivo, arquivo.name, (pct) => setMidia({ i, pct }));
      // Mover e remover ficam bloqueados durante o envio: o índice continua valendo.
      setC((atual) => (atual?.destaques
        ? { ...atual, destaques: { ...atual.destaques, itens: atual.destaques.itens.map((d, j) => (j === i ? { ...d, arquivo: enviado, link: '', embed_tipo: null, embed_id: null } : d)) } }
        : atual));
      onSalvo('Arquivo enviado. Clique em Salvar para publicar.');
    } catch (err: any) {
      const detalhe = err.response?.data?.detail;
      onSalvo(typeof detalhe === 'string' ? detalhe : `Não foi possível enviar ${arquivo.name}.`, true);
    } finally {
      setMidia(null);
    }
  };
  const imagens = c.destaque.imagens;
  const moverImagem = (i: number, d: -1 | 1) => {
    const lista = [...imagens];
    [lista[i], lista[i + d]] = [lista[i + d], lista[i]];
    secao('destaque', { imagens: lista });
  };

  return (
    <form onSubmit={salvar} className="glass space-y-4 rounded-2xl border border-indigo-500/30 bg-slate-900/80 p-5 shadow-md">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="flex items-center gap-2 text-sm font-bold text-white"><Globe className="h-4 w-4 text-indigo-300" /> Página inicial</h2>
          <p className="text-xs text-slate-500">O que o visitante vê ao abrir o site, antes de entrar. O login abre em um pop-up quando o visitante clica em Entrar.</p>
        </div>
        <div className="flex gap-2">
          <a href="/inicio" target="_blank" rel="noreferrer" className="inline-flex items-center gap-2 rounded-xl bg-slate-800 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-700">
            <ExternalLink className="h-3.5 w-3.5" /> Ver página
          </a>
          <button disabled={salvando || midia !== null} className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-on-accent disabled:opacity-50">
            {salvando ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Save className="h-3.5 w-3.5" />} Salvar
          </button>
        </div>
      </div>

      <Bloco titulo="Banner (topo da página)">
        <div className="grid gap-3 md:grid-cols-2">
          <Campo rotulo="Título"><input className={inputCls} maxLength={120} value={c.destaque.titulo} onChange={(e) => secao('destaque', { titulo: e.target.value })} /></Campo>
          <Campo rotulo="Título em destaque (colorido)"><input className={inputCls} maxLength={80} value={c.destaque.titulo_destaque} onChange={(e) => secao('destaque', { titulo_destaque: e.target.value })} /></Campo>
        </div>
        <Campo rotulo="Texto" dica="Escreva {preco} para mostrar o menor preço por disciplina das turmas abertas.">
          <textarea className={inputCls} rows={3} maxLength={400} value={c.destaque.subtitulo} onChange={(e) => secao('destaque', { subtitulo: e.target.value })} />
        </Campo>
        <div className="space-y-1">
          <span className="text-[11px] font-semibold text-slate-400">Fotos de fundo (carrossel)</span>
          <div className="flex flex-wrap items-start gap-3">
            {imagens.map((img, i) => (
              <div key={img.url} className="w-40 space-y-1">
                <div className="aspect-video w-full overflow-hidden rounded-xl border border-slate-800 bg-slate-950 bg-cover bg-center"
                  style={{ backgroundImage: `url(${JSON.stringify(urlArquivo(img.url))})` }} role="img" aria-label={`Foto ${i + 1}: ${img.nome}`} />
                <div className="flex items-center gap-1">
                  <span className="mr-auto text-[11px] text-slate-500">{i + 1}ª</span>
                  <button type="button" title="Antes" aria-label={`Mover foto ${i + 1} para antes`} disabled={i === 0} onClick={() => moverImagem(i, -1)} className="rounded-lg border border-slate-700 p-1 text-slate-400 hover:text-white disabled:opacity-30"><ArrowLeft size={12} /></button>
                  <button type="button" title="Depois" aria-label={`Mover foto ${i + 1} para depois`} disabled={i === imagens.length - 1} onClick={() => moverImagem(i, 1)} className="rounded-lg border border-slate-700 p-1 text-slate-400 hover:text-white disabled:opacity-30"><ArrowRight size={12} /></button>
                  <button type="button" title="Remover" aria-label={`Remover foto ${i + 1}`} onClick={() => secao('destaque', { imagens: imagens.filter((_, j) => j !== i) })} className="rounded-lg border border-red-500/40 p-1 text-red-300"><Trash2 size={12} /></button>
                </div>
              </div>
            ))}
            {imagens.length < MAX_IMAGENS && (
              <label className={`flex aspect-video w-40 cursor-pointer flex-col items-center justify-center gap-1 rounded-xl border border-dashed border-slate-700 text-xs font-semibold text-slate-300 hover:border-nexus-yellow/60 hover:text-white ${enviando !== null ? 'pointer-events-none opacity-50' : ''}`}>
                {enviando !== null ? <Loader2 className="h-4 w-4 animate-spin" /> : <ImagePlus className="h-4 w-4" />}
                {enviando !== null ? `Enviando… ${Math.round(enviando)}%` : 'Adicionar fotos'}
                <input type="file" multiple accept="image/jpeg,image/png,image/webp" className="sr-only"
                  onChange={(e) => { const fs = Array.from(e.target.files ?? []); e.target.value = ''; if (fs.length) void enviarImagens(fs); }} />
              </label>
            )}
          </div>
          <span className="block text-[11px] text-slate-500">
            Até {MAX_IMAGENS} fotos JPG, PNG ou WebP de até 5 MB, de preferência horizontais (1920×1080). Com mais de uma, elas se alternam a cada 6 segundos, na ordem acima. As fotos ficam escurecidas para o texto continuar legível.
          </span>
        </div>
        <Campo rotulo="Botão (leva às turmas)" className="md:w-1/3">
          <input className={inputCls} maxLength={40} value={c.destaque.botao} onChange={(e) => secao('destaque', { botao: e.target.value })} />
        </Campo>
        <label className="flex items-center gap-2 text-xs font-semibold text-slate-300">
          <input type="checkbox" checked={c.destaque.mostrar_entrar !== false} onChange={(e) => secao('destaque', { mostrar_entrar: e.target.checked })} />
          Mostrar o botão “Acessar minha conta”
        </label>
      </Bloco>

      <Bloco titulo="Passos / diferenciais" mostrar={c.mostrar_passos} onMostrar={(v) => setC({ ...c, mostrar_passos: v })}>
        {c.passos.map((p, i) => (
          <div key={i} className="grid items-end gap-2 md:grid-cols-[140px_1fr_2fr_auto]">
            <Campo rotulo={`Ícone ${i + 1}`}>
              <select className={inputCls} value={p.icone} onChange={(e) => passo(i, { icone: e.target.value as IconeLanding })}>
                {Object.entries(ICONES_LANDING).map(([id, { rotulo }]) => <option key={id} value={id}>{rotulo}</option>)}
              </select>
            </Campo>
            <Campo rotulo="Título"><input className={inputCls} required maxLength={60} value={p.titulo} onChange={(e) => passo(i, { titulo: e.target.value })} /></Campo>
            <Campo rotulo="Texto"><input className={inputCls} required maxLength={200} value={p.texto} onChange={(e) => passo(i, { texto: e.target.value })} /></Campo>
            <div className="flex gap-1 pb-0.5">
              <button type="button" title="Subir" aria-label="Subir passo" disabled={i === 0} onClick={() => mover(i, -1)} className="rounded-lg border border-slate-700 p-1.5 text-slate-400 hover:text-white disabled:opacity-30"><ArrowUp size={14} /></button>
              <button type="button" title="Descer" aria-label="Descer passo" disabled={i === c.passos.length - 1} onClick={() => mover(i, 1)} className="rounded-lg border border-slate-700 p-1.5 text-slate-400 hover:text-white disabled:opacity-30"><ArrowDown size={14} /></button>
              <button type="button" title="Remover" aria-label="Remover passo" onClick={() => setC({ ...c, passos: c.passos.filter((_, j) => j !== i) })} className="rounded-lg border border-red-500/40 p-1.5 text-red-300"><Trash2 size={14} /></button>
            </div>
          </div>
        ))}
        {c.passos.length < MAX_PASSOS && (
          <button type="button" onClick={() => setC({ ...c, passos: [...c.passos, { icone: 'estrela', titulo: '', texto: '' }] })}
            className="inline-flex items-center gap-2 rounded-xl border border-slate-700 px-3 py-1.5 text-xs font-semibold text-slate-300 hover:text-white">
            <Plus size={14} /> Adicionar passo
          </button>
        )}
      </Bloco>

      <Bloco titulo="Turmas EAD abertas" mostrar={c.turmas.mostrar} onMostrar={(v) => secao('turmas', { mostrar: v })}>
        <p className="text-[11px] text-slate-500">As turmas vêm do cadastro de Turmas EAD. Só aparecem com o módulo de vendas EAD ativo.</p>
        <div className="grid gap-3 md:grid-cols-2">
          <Campo rotulo="Título"><input className={inputCls} maxLength={80} value={c.turmas.titulo} onChange={(e) => secao('turmas', { titulo: e.target.value })} /></Campo>
          <Campo rotulo="Subtítulo"><input className={inputCls} maxLength={200} value={c.turmas.subtitulo} onChange={(e) => secao('turmas', { subtitulo: e.target.value })} /></Campo>
        </div>
      </Bloco>

      <Bloco titulo="Destaques (carrossel)" mostrar={destaques.mostrar} onMostrar={(mostrar) => setDestaques({ mostrar })}>
        <p className="text-[11px] text-slate-500">
          Cartões com foto ou vídeo, como depoimentos e resultados. Aparecem depois das turmas EAD; com mais de um, viram carrossel. Campos vazios não aparecem.
        </p>
        <Campo rotulo="Título da seção (opcional)" className="md:w-1/2">
          <input className={inputCls} maxLength={80} value={destaques.titulo} onChange={(e) => setDestaques({ titulo: e.target.value })} />
        </Campo>
        {destaques.itens.map((d, i) => (
          <div key={i} role="group" aria-label={`Destaque ${i + 1}`} className="space-y-3 rounded-xl border border-slate-800 p-3">
            <div className="flex items-center gap-1">
              <span className="mr-auto text-xs font-semibold text-slate-300">Destaque {i + 1}</span>
              <button type="button" title="Subir" aria-label={`Subir destaque ${i + 1}`} disabled={i === 0 || midia !== null} onClick={() => moverDestaque(i, -1)} className="rounded-lg border border-slate-700 p-1.5 text-slate-400 hover:text-white disabled:opacity-30"><ArrowUp size={14} /></button>
              <button type="button" title="Descer" aria-label={`Descer destaque ${i + 1}`} disabled={i === destaques.itens.length - 1 || midia !== null} onClick={() => moverDestaque(i, 1)} className="rounded-lg border border-slate-700 p-1.5 text-slate-400 hover:text-white disabled:opacity-30"><ArrowDown size={14} /></button>
              <button type="button" title="Remover" aria-label={`Remover destaque ${i + 1}`} disabled={midia !== null} onClick={() => setDestaques({ itens: destaques.itens.filter((_, j) => j !== i) })} className="rounded-lg border border-red-500/40 p-1.5 text-red-300 disabled:opacity-30"><Trash2 size={14} /></button>
            </div>
            <div className="grid gap-3 md:grid-cols-[1fr_16rem]">
              <div className="space-y-3">
                <Campo rotulo="Título"><input className={inputCls} maxLength={120} value={d.titulo} onChange={(e) => destaque(i, { titulo: e.target.value })} /></Campo>
                <Campo rotulo="Citação"><textarea className={inputCls} rows={4} maxLength={600} value={d.citacao} onChange={(e) => destaque(i, { citacao: e.target.value })} /></Campo>
                <div className="grid gap-3 sm:grid-cols-2">
                  <Campo rotulo="Nome"><input className={inputCls} maxLength={80} value={d.nome} onChange={(e) => destaque(i, { nome: e.target.value })} /></Campo>
                  <Campo rotulo="Cargo ou curso"><input className={inputCls} maxLength={120} value={d.cargo} onChange={(e) => destaque(i, { cargo: e.target.value })} /></Campo>
                </div>
              </div>
              <div className="space-y-2">
                <span className="block text-[11px] font-semibold text-slate-400">Foto ou vídeo</span>
                {d.arquivo ? (
                  d.arquivo.mime.startsWith('video/')
                    ? <video src={urlArquivo(d.arquivo.url)} controls playsInline preload="metadata" className="aspect-video w-full rounded-xl bg-black" />
                    : <img src={urlArquivo(d.arquivo.url)} alt={d.arquivo.nome} className="aspect-video w-full rounded-xl object-cover" />
                ) : d.embed_tipo && d.embed_id ? <VideoEmbed key={d.embed_id} tipo={d.embed_tipo} id={d.embed_id} titulo={d.titulo} /> : null}
                <div className="flex flex-wrap gap-2">
                  <label className={`inline-flex cursor-pointer items-center gap-2 rounded-xl border border-dashed border-slate-700 px-3 py-2 text-xs font-semibold text-slate-300 focus-within:border-nexus-yellow hover:text-white ${midia ? 'pointer-events-none opacity-50' : ''}`}>
                    {midia?.i === i ? <Loader2 className="h-4 w-4 animate-spin" /> : <ImagePlus className="h-4 w-4" />}
                    {midia?.i === i ? `Enviando… ${Math.round(midia.pct)}%` : d.arquivo ? 'Trocar arquivo' : 'Enviar arquivo'}
                    <input type="file" accept="image/jpeg,image/png,image/webp,video/mp4,video/webm" className="sr-only" disabled={midia !== null}
                      onChange={(e) => { const f = e.target.files?.[0]; e.target.value = ''; void enviarMidia(i, f); }} />
                  </label>
                  {d.arquivo && (
                    <button type="button" disabled={midia !== null} onClick={() => destaque(i, { arquivo: null })} className="inline-flex items-center gap-2 rounded-xl border border-red-500/40 px-3 py-2 text-xs font-semibold text-red-300 disabled:opacity-30"><Trash2 size={14} /> Remover arquivo</button>
                  )}
                </div>
                {!d.arquivo && (
                  <Campo rotulo="Ou link do YouTube ou Vimeo" dica="A prévia do vídeo aparece depois de salvar.">
                    <input className={inputCls} maxLength={500} placeholder="https://youtu.be/…" value={d.link} onChange={(e) => destaque(i, { link: e.target.value, embed_tipo: null, embed_id: null })} />
                  </Campo>
                )}
              </div>
            </div>
          </div>
        ))}
        {destaques.itens.length < MAX_DESTAQUES && (
          <button type="button" onClick={() => setDestaques({ itens: [...destaques.itens, DESTAQUE_VAZIO] })}
            className="inline-flex items-center gap-2 rounded-xl border border-slate-700 px-3 py-1.5 text-xs font-semibold text-slate-300 hover:text-white">
            <Plus size={14} /> Adicionar destaque
          </button>
        )}
        <span className="block text-[11px] text-slate-500">Até {MAX_DESTAQUES} destaques. Foto JPG, PNG ou WebP de até 5 MB; vídeo MP4 ou WebM de até 100 MB.</span>
      </Bloco>

      <Bloco titulo="Novidades (posts, fotos e vídeos)" mostrar={c.novidades.mostrar} onMostrar={(v) => secao('novidades', { mostrar: v })}>
        <p className="text-[11px] text-slate-500">
          Os conteúdos são publicados pelo <a href="/feed" className="font-semibold text-indigo-300 hover:underline">Feed</a>: no editor, abra as opções de público e escolha
          “Feed e página inicial” ou “Só na página inicial”. Para editar ou excluir, use o próprio post no Feed. Só aparecem com o módulo Feed ativo.
        </p>
        <div className="grid gap-3 md:grid-cols-2">
          <Campo rotulo="Título"><input className={inputCls} maxLength={80} value={c.novidades.titulo} onChange={(e) => secao('novidades', { titulo: e.target.value })} /></Campo>
          <Campo rotulo="Subtítulo"><input className={inputCls} maxLength={200} value={c.novidades.subtitulo} onChange={(e) => secao('novidades', { subtitulo: e.target.value })} /></Campo>
        </div>
      </Bloco>

      <Bloco titulo="Sobre a instituição" mostrar={c.sobre.mostrar} onMostrar={(v) => secao('sobre', { mostrar: v })}>
        <Campo rotulo="Título" className="md:w-1/2"><input className={inputCls} maxLength={80} value={c.sobre.titulo} onChange={(e) => secao('sobre', { titulo: e.target.value })} /></Campo>
        <Campo rotulo="Texto" dica="Linhas em branco separam os parágrafos.">
          <textarea className={inputCls} rows={6} maxLength={3000} value={c.sobre.texto} onChange={(e) => secao('sobre', { texto: e.target.value })} />
        </Campo>
      </Bloco>

      <Bloco titulo="Contato (rodapé)">
        <p className="text-[11px] text-slate-500">Os campos vazios não aparecem.</p>
        <div className="grid gap-3 md:grid-cols-2">
          <Campo rotulo="WhatsApp"><TelefoneInput formatado className={inputCls} value={c.contato.whatsapp} onChange={(whatsapp) => secao('contato', { whatsapp })} /></Campo>
          <Campo rotulo="Telefone"><TelefoneInput formatado className={inputCls} value={c.contato.telefone} onChange={(telefone) => secao('contato', { telefone })} /></Campo>
          <Campo rotulo="E-mail"><input className={inputCls} type="email" maxLength={120} value={c.contato.email} onChange={(e) => secao('contato', { email: e.target.value })} /></Campo>
          <Campo rotulo="Instagram" dica="@perfil ou o endereço completo do perfil."><input className={inputCls} maxLength={120} placeholder="@perfil" value={c.contato.instagram ?? ''} onChange={(e) => secao('contato', { instagram: e.target.value })} /></Campo>
          <Campo rotulo="Endereço"><input className={inputCls} maxLength={200} value={c.contato.endereco} onChange={(e) => secao('contato', { endereco: e.target.value })} /></Campo>
        </div>
      </Bloco>
    </form>
  );
};
