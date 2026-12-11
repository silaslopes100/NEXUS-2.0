import React, { useCallback, useEffect, useState } from 'react';
import { BookMarked, Check, Loader2, QrCode, Barcode, Ticket, X } from 'lucide-react';
import { mensagemErro } from '@/features/comunicacao/api';
import { urlArquivo } from '@/lib/uploadDireto';
import { lookupAddressByCep } from '@/features/alunos/viacep';
import { useModuloAtivo } from '@/stores/instalacaoStore';
import { noBrasil } from '@/lib/paises';
import { AlvoCompra, CursoLivreVitrine, CupomAplicado, DisciplinaLoja, Endereco, PedidoAluno, TurmaLoja, brl, lojaApi } from '../api';
import { PagamentoPainel } from './PagamentoPainel';

const campo =
  'w-full rounded-xl border border-slate-700 bg-slate-950/70 px-3 py-2.5 text-sm text-white placeholder-slate-500 focus:border-nexus-yellow focus:outline-none';
const rotulo = 'mb-1 block text-[11px] font-semibold uppercase tracking-wider text-slate-400';

/** O que está sendo comprado: uma disciplina da turma ou um curso livre inteiro. */
export interface ItemCompra {
  alvo: AlvoCompra;
  /** "Disciplina" ou "Curso livre": título do drawer e linha do resumo. */
  rotulo: string;
  titulo: string;
  subtitulo: string;
  detalhe: string;
  valor: number;
  capa_url?: string | null;
  /** Valor do livro físico opcional; null = sem livro. */
  livro: number | null;
  recompra?: boolean;
}

/** Disciplina de uma turma, ou de um curso livre vendido por disciplina (sem turma). */
export const itemDisciplina = (d: DisciplinaLoja, origem: Pick<TurmaLoja, 'nome' | 'curso_nome'> & { id?: string }): ItemCompra => ({
  alvo: { disciplina_id: d.id, turma_id: origem.id },
  rotulo: 'Disciplina',
  titulo: d.nome,
  subtitulo: `${origem.nome} · ${origem.curso_nome}`,
  detalhe: `${d.total_aulas} aulas${d.prazo_dias ? ` · ${d.prazo_dias} dias para concluir` : ''}`,
  valor: d.valor_ead,
  capa_url: d.capa_url,
  livro: d.livro_disponivel ? d.valor_livro_ead : null,
  recompra: d.estado === 'recompra',
});

export const itemCurso = (c: CursoLivreVitrine): ItemCompra => ({
  alvo: { curso_id: c.id },
  rotulo: 'Curso livre',
  titulo: c.nome,
  subtitulo: 'Curso livre · acesso a todas as disciplinas',
  detalhe: `${c.total_disciplinas} disciplina(s)${c.carga_horaria_total ? ` · ${c.carga_horaria_total}h` : ''}`,
  valor: c.valor_ead ?? 0,
  livro: null,
});

interface Props {
  item: ItemCompra;
  endereco: Endereco;
  /** false: aluno sem CPF; pede um responsável pelo pagamento (CPF/CNPJ). */
  temCpf?: boolean;
  /** Pedido em aberto já existente: abre direto no pagamento. */
  pedidoInicial?: PedidoAluno | null;
  onFechar: () => void;
  onMudou: () => void;
}

/** Checkout de uma disciplina EAD ou de um curso livre: upsell do livro, endereço, Pix ou boleto e o pagamento. */
export const CheckoutDrawer: React.FC<Props> = ({ item, endereco, temCpf = true, pedidoInicial, onFechar, onMudou }) => {
  const [comLivro, setComLivro] = useState(false);
  const [meio, setMeio] = useState<'PIX' | 'BOLETO'>('PIX');
  const [end, setEnd] = useState<Endereco>({ ...endereco });
  const [resp, setResp] = useState({ nome: '', documento: '', email: '' });
  const [respEnd, setRespEnd] = useState<Endereco>({});
  // Fora do Brasil o material é feito por gráfica local: só a licença é vendida.
  const livroPermitido = item.livro != null && noBrasil(endereco.pais);
  const [buscandoCep, setBuscandoCep] = useState(false);
  const [enviando, setEnviando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const [pedido, setPedido] = useState<PedidoAluno | null>(pedidoInicial ?? null);

  const temCupons = useModuloAtivo('cupons');
  const [codigoCupom, setCodigoCupom] = useState('');
  const [cupom, setCupom] = useState<CupomAplicado | null>(null);
  const [aplicando, setAplicando] = useState(false);
  const [erroCupom, setErroCupom] = useState<string | null>(null);

  const bruto = item.valor + (comLivro ? item.livro ?? 0 : 0);
  const total = cupom ? cupom.valor_total : bruto;
  const { alvo } = item;

  const aplicarCupom = useCallback(async (codigo: string) => {
    setAplicando(true);
    setErroCupom(null);
    try {
      setCupom(await lojaApi.simularCupom({ ...alvo, codigo, com_livro: comLivro }));
    } catch (e) {
      setCupom(null);
      setErroCupom(mensagemErro(e, 'Não foi possível aplicar o cupom.'));
    } finally {
      setAplicando(false);
    }
  }, [alvo, comLivro]);

  // O desconto depende do total: recalcula quando o livro entra ou sai.
  const codigoAplicado = cupom?.codigo;
  useEffect(() => {
    if (codigoAplicado) void aplicarCupom(codigoAplicado);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [comLivro]);
  const completo = (e: Endereco) => !!(e.cep && e.logradouro && e.numero && e.cidade && e.uf);
  const enderecoOk = completo(end);
  const respDoc = resp.documento.replace(/\D/g, '');
  const respOk = temCpf || (resp.nome.trim().length >= 2 && /\S+@\S+\.\S+/.test(resp.email)
    && (respDoc.length === 11 || respDoc.length === 14) && completo(respEnd));

  const buscarCep = async (cep: string, setE: React.Dispatch<React.SetStateAction<Endereco>>) => {
    const digitos = cep.replace(/\D/g, '');
    if (digitos.length !== 8) return;
    setBuscandoCep(true);
    try {
      const a = await lookupAddressByCep(digitos, new AbortController().signal);
      setE((e) => ({ ...e, logradouro: a.logradouro || e.logradouro, bairro: a.bairro || e.bairro, cidade: a.cidade || e.cidade, uf: a.uf || e.uf }));
    } catch {
      /* preenchimento manual */
    } finally {
      setBuscandoCep(false);
    }
  };

  const pagar = async () => {
    setEnviando(true);
    setErro(null);
    try {
      const p = await lojaApi.checkout({
        ...alvo, com_livro: comLivro, meio,
        endereco: comLivro ? end : null, cupom: cupom?.codigo ?? null,
        responsavel_pagamento: temCpf ? null : { ...resp, documento: respDoc, endereco: respEnd },
      });
      setPedido(p);
      onMudou();
    } catch (e) {
      setErro(mensagemErro(e, 'Não foi possível gerar o pagamento.'));
    } finally {
      setEnviando(false);
    }
  };

  const atualizado = useCallback((p: PedidoAluno) => { setPedido(p); onMudou(); }, [onMudou]);
  const camposEndereco = (v: Endereco, setE: React.Dispatch<React.SetStateAction<Endereco>>) => {
    const setCampo = (k: keyof Endereco) => (e: React.ChangeEvent<HTMLInputElement>) => setE((x) => ({ ...x, [k]: e.target.value }));
    return (
      <div className="grid grid-cols-3 gap-2 sm:gap-3">
        <label className="col-span-1">
          <span className={rotulo}>CEP</span>
          <span className="relative block">
            <input value={v.cep ?? ''} onChange={setCampo('cep')} onBlur={(e) => void buscarCep(e.target.value, setE)} className={campo} inputMode="numeric" maxLength={9} />
            {buscandoCep && <Loader2 size={14} className="absolute right-3 top-3 animate-spin text-slate-400" />}
          </span>
        </label>
        <label className="col-span-2"><span className={rotulo}>Rua</span><input value={v.logradouro ?? ''} onChange={setCampo('logradouro')} className={campo} /></label>
        <label><span className={rotulo}>Número</span><input value={v.numero ?? ''} onChange={setCampo('numero')} className={campo} /></label>
        <label className="col-span-2"><span className={rotulo}>Complemento</span><input value={v.complemento ?? ''} onChange={setCampo('complemento')} className={campo} /></label>
        <label className="col-span-3"><span className={rotulo}>Bairro</span><input value={v.bairro ?? ''} onChange={setCampo('bairro')} className={campo} /></label>
        <label className="col-span-2"><span className={rotulo}>Cidade</span><input value={v.cidade ?? ''} onChange={setCampo('cidade')} className={campo} /></label>
        <label><span className={rotulo}>UF</span><input value={v.uf ?? ''} onChange={(e) => setE((x) => ({ ...x, uf: e.target.value.toUpperCase() }))} maxLength={2} className={campo} /></label>
      </div>
    );
  };

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-black/60" onMouseDown={onFechar}>
      <aside className="flex h-full w-full max-w-lg flex-col border-l border-slate-700 bg-slate-900 shadow-2xl" onMouseDown={(e) => e.stopPropagation()}>
        <header className="flex items-center justify-between border-b border-slate-800 px-4 py-4 sm:px-6">
          <h2 className="text-lg font-bold text-white">{pedido ? 'Pagamento' : `Comprar ${item.rotulo.toLowerCase()}`}</h2>
          <button type="button" onClick={onFechar} aria-label="Fechar" className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800 hover:text-white"><X size={18} /></button>
        </header>

        <div className="min-h-0 flex-1 space-y-5 overflow-y-auto overscroll-contain px-4 py-5 sm:px-6">
          {pedido ? (
            <PagamentoPainel pedido={pedido} onAtualizado={atualizado} onFechar={onFechar} />
          ) : (
            <>
              <div className="flex gap-4 rounded-2xl border border-slate-800 bg-slate-950/60 p-4">
                <div className="h-16 w-24 shrink-0 overflow-hidden rounded-xl bg-gradient-to-br from-blue-800 to-slate-950">
                  {item.capa_url && <img src={urlArquivo(item.capa_url)} alt="" className="h-full w-full object-cover" />}
                </div>
                <div className="min-w-0 flex-1">
                  <p className="text-[11px] text-slate-400">{item.subtitulo}</p>
                  <p className="font-bold text-white">{item.titulo}</p>
                  <p className="text-xs text-slate-400">{item.detalhe}</p>
                </div>
                <p className="shrink-0 font-bold text-white">{brl(item.valor)}</p>
              </div>

              {item.recompra && (
                <p className="rounded-xl border border-amber-500/30 bg-amber-500/10 p-3 text-xs text-amber-200">
                  O prazo anterior terminou. Com o novo pagamento, a disciplina reabre com um prazo novo.
                </p>
              )}

              <section className="space-y-2">
                <p className="text-sm font-bold text-white">Forma de pagamento</p>
                <div className="grid grid-cols-2 gap-3">
                  {([['PIX', 'Pix', 'Liberação em minutos', QrCode], ['BOLETO', 'Boleto', 'Até 3 dias úteis', Barcode]] as const).map(([v, r, a, Icone]) => (
                    <button key={v} type="button" onClick={() => setMeio(v)}
                      className={`rounded-2xl border-2 p-3 text-left transition ${meio === v ? 'border-nexus-yellow bg-nexus-yellow/10' : 'border-slate-800 hover:border-slate-600'}`}>
                      <span className="flex items-center gap-2 font-bold text-white"><Icone size={16} className="text-nexus-yellow" /> {r}</span>
                      <span className="text-[11px] text-slate-400">{a}</span>
                    </button>
                  ))}
                </div>
              </section>

              {comLivro && (
                <section className="space-y-3 rounded-2xl border border-slate-800 p-4">
                  <p className="text-sm font-bold text-white">Endereço de entrega</p>
                  {camposEndereco(end, setEnd)}
                </section>
              )}

              {!temCpf && (
                <section className="space-y-3 rounded-2xl border border-slate-800 p-4">
                  <div>
                    <p className="text-sm font-bold text-white">Responsável pelo pagamento</p>
                    <p className="text-[11px] text-slate-400">Seu cadastro não tem CPF. A cobrança sai no nome de quem paga (CPF ou CNPJ); esses dados não são salvos.</p>
                  </div>
                  <div className="grid grid-cols-2 gap-2 sm:gap-3">
                    <label className="col-span-2"><span className={rotulo}>Nome</span><input value={resp.nome} onChange={(e) => setResp((r) => ({ ...r, nome: e.target.value }))} className={campo} /></label>
                    <label><span className={rotulo}>CPF ou CNPJ</span><input value={resp.documento} onChange={(e) => setResp((r) => ({ ...r, documento: e.target.value }))} className={campo} inputMode="numeric" maxLength={18} /></label>
                    <label><span className={rotulo}>E-mail</span><input type="email" value={resp.email} onChange={(e) => setResp((r) => ({ ...r, email: e.target.value }))} className={campo} /></label>
                  </div>
                  {camposEndereco(respEnd, setRespEnd)}
                </section>
              )}

              {erro && <p role="alert" className="rounded-xl border border-red-500/30 bg-red-500/10 p-3 text-sm text-red-200">{erro}</p>}
            </>
          )}
        </div>

        {!pedido && (
          <footer className="space-y-3 border-t border-slate-800 px-4 pt-4 pb-safe-4 sm:px-6">
            {item.livro != null && !livroPermitido && (
              <p className="rounded-xl border border-slate-800 p-3 text-[11px] text-slate-400">
                Fora do Brasil o material é produzido por gráfica local; só a licença é enviada.
              </p>
            )}
            {livroPermitido && (
              <button type="button" onClick={() => setComLivro((v) => !v)}
                className={`flex w-full items-center gap-3 rounded-2xl border-2 p-3 text-left transition ${comLivro ? 'border-nexus-yellow bg-nexus-yellow/10' : 'border-dashed border-nexus-yellow/40 hover:border-nexus-yellow'}`}>
                <span className={`flex h-5 w-5 shrink-0 items-center justify-center rounded-md border ${comLivro ? 'border-nexus-yellow bg-nexus-yellow text-ink' : 'border-slate-600'}`}>
                  {comLivro && <Check size={13} />}
                </span>
                <span className="min-w-0 flex-1">
                  <span className="flex items-center gap-2 text-sm font-bold text-white"><BookMarked size={15} className="text-nexus-yellow" /> Incluir o livro físico</span>
                  <span className="block text-[11px] text-slate-400">
                    {comLivro ? 'Preencha o endereço de entrega acima.' : 'Material impresso da disciplina, entregue no seu endereço.'}
                  </span>
                </span>
                <span className="shrink-0 font-extrabold text-nexus-yellow">+ {brl(item.livro)}</span>
              </button>
            )}
            {temCupons && (
              <div className="space-y-1">
                {cupom ? (
                  <div className="flex items-center justify-between rounded-xl border border-emerald-500/30 bg-emerald-500/10 px-3 py-2 text-sm text-emerald-200">
                    <span className="flex items-center gap-2"><Ticket size={15} /> Cupom <b className="font-mono">{cupom.codigo}</b> aplicado</span>
                    <button type="button" onClick={() => { setCupom(null); setCodigoCupom(''); }} className="text-xs font-semibold underline">Remover</button>
                  </div>
                ) : (
                  <form className="flex gap-2" onSubmit={(e) => { e.preventDefault(); if (codigoCupom.trim()) void aplicarCupom(codigoCupom.trim()); }}>
                    <input value={codigoCupom} onChange={(e) => setCodigoCupom(e.target.value.toUpperCase())} placeholder="Cupom de desconto"
                      aria-label="Cupom de desconto" maxLength={40} className={`${campo} font-mono`} />
                    <button type="submit" disabled={aplicando || !codigoCupom.trim()}
                      className="flex shrink-0 items-center gap-2 rounded-xl border border-slate-700 px-4 text-sm font-semibold text-white hover:bg-slate-800 disabled:opacity-50">
                      {aplicando && <Loader2 size={14} className="animate-spin" />} Aplicar
                    </button>
                  </form>
                )}
                {erroCupom && <p role="alert" className="text-xs text-red-300">{erroCupom}</p>}
              </div>
            )}
            <div className="space-y-1 text-sm">
              <div className="flex justify-between text-slate-300"><span>{item.rotulo}</span><span>{brl(item.valor)}</span></div>
              {comLivro && <div className="flex justify-between text-slate-300"><span>Livro físico</span><span>{brl(item.livro)}</span></div>}
              {cupom && (
                <div className="flex justify-between text-emerald-300">
                  <span>Cupom {cupom.codigo}</span><span>− {brl(cupom.desconto)}</span>
                </div>
              )}
              <div className="flex justify-between border-t border-slate-800 pt-2 text-base font-extrabold text-white"><span>Total</span><span>{brl(total)}</span></div>
            </div>
            <button type="button" onClick={() => void pagar()} disabled={enviando || (comLivro && !enderecoOk) || !respOk}
              className="flex w-full items-center justify-center gap-2 rounded-2xl bg-nexus-yellow py-4 text-sm font-extrabold text-ink hover:bg-nexus-yellow-hover disabled:opacity-50">
              {enviando && <Loader2 size={16} className="animate-spin" />} Gerar {meio === 'PIX' ? 'Pix' : 'boleto'} de {brl(total)}
            </button>
          </footer>
        )}
      </aside>
    </div>
  );
};
