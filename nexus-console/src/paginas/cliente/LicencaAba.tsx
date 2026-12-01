import React, { useCallback, useEffect, useState } from 'react';
import { AlertTriangle, Ban, CalendarClock, Copy, ExternalLink, Loader2, Plus, Receipt, Send } from 'lucide-react';
import { api, Cliente, Cobranca, Contrato, dataBr, dataHora, moeda, PainelLicenca } from '@/lib/api';
import { SeloLicenca } from '@/paginas/ClientesPagina';

const CONTRATO_VAZIO: Contrato = {
  plano: 'mensal', valor: '', meio: 'UNDEFINED', carencia_dias: 7, aviso_dias: 15, antecedencia_cobranca_dias: 10,
  pagador_nome: '', pagador_documento: '', pagador_email: '', pagador_telefone: '', ativo: true,
};

const NOMES_MOTIVO = { inicial: 'Inicial', pagamento: 'Pagamento', manual: 'Ajuste manual', cortesia: 'Cortesia' } as const;
const CORES_COBRANCA: Record<Cobranca['status'], string> = {
  pendente: 'text-amber-300', pago: 'text-emerald-300', vencido: 'text-red-300', cancelado: 'text-slate-500', estornado: 'text-red-300',
};
const hojeIso = () => {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
};

export const LicencaAba: React.FC<{ cliente: Cliente; aoMudar: () => void }> = ({ cliente, aoMudar }) => {
  const [painel, setPainel] = useState<PainelLicenca | null>(null);
  const [contrato, setContrato] = useState<Contrato>(CONTRATO_VAZIO);
  const [ocupado, setOcupado] = useState<string | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [aviso, setAviso] = useState<string | null>(null);
  const [pagando, setPagando] = useState<string | null>(null);
  const [ajuste, setAjuste] = useState({ valida_ate: '', motivo: 'manual', observacao: '', confirmacao: '' });

  const carregar = useCallback(async () => {
    const dados = await api.get<PainelLicenca>(`/clientes/${cliente.id}/licenca`);
    setPainel(dados);
    if (dados.contrato) setContrato({ ...CONTRATO_VAZIO, ...dados.contrato, pagador_telefone: dados.contrato.pagador_telefone ?? '' });
  }, [cliente.id]);

  useEffect(() => {
    carregar().catch((e) => setErro(e.message));
  }, [carregar]);

  const acao = async (chave: string, fn: () => Promise<string | void>) => {
    setOcupado(chave);
    setErro(null);
    setAviso(null);
    try {
      const msg = await fn();
      if (msg) setAviso(msg);
      await carregar();
      aoMudar();
    } catch (e) {
      setErro((e as Error).message);
    } finally {
      setOcupado(null);
    }
  };

  if (!painel) return erro ? <p className="text-sm text-red-300">{erro}</p> : <Loader2 className="h-5 w-5 animate-spin text-slate-400" />;

  const conectada = !!cliente.api_url;
  const emAberto = painel.cobrancas.some((c) => c.status === 'pendente' || c.status === 'vencido');
  const campoContrato = <K extends keyof Contrato>(chave: K) => ({
    value: (contrato[chave] ?? '') as string | number,
    onChange: (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) =>
      setContrato({ ...contrato, [chave]: e.target.type === 'number' ? Number(e.target.value) : e.target.value }),
  });

  return (
    <div className="space-y-5">
      {erro && <p role="alert" className="rounded-lg border border-red-500/40 bg-red-500/10 p-3 text-sm text-red-200">{erro}</p>}
      {aviso && <p role="status" className="rounded-lg border border-emerald-500/40 bg-emerald-500/10 p-3 text-sm text-emerald-200">{aviso}</p>}

      <div className="grid gap-5 lg:grid-cols-[340px_1fr]">
        <section className="cartao space-y-3">
          <h2 className="text-sm font-bold text-white">Situação da licença</h2>
          <div className="text-lg"><SeloLicenca situacao={painel.situacao} /></div>
          <dl className="grid grid-cols-2 gap-y-2 text-sm">
            <dt className="text-slate-500">Válida até</dt><dd className="text-slate-200">{dataBr(painel.valida_ate)}</dd>
            <dt className="text-slate-500">Suspende em</dt><dd className="text-slate-200">{dataBr(painel.suspensao_em)}</dd>
            <dt className="text-slate-500">Licença nº</dt><dd className="text-slate-200">{painel.numero ?? '—'}</dd>
          </dl>
          {!conectada && <p className="text-sm text-amber-300">Conecte ou crie a instalação antes de emitir licenças.</p>}
          {painel.envio_pendente && (
            <div className="space-y-2 rounded-lg border border-amber-500/30 bg-amber-500/10 p-3 text-sm text-amber-200">
              <p className="flex items-start gap-2"><AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" /> A instalação ainda não recebeu a licença atual{painel.erro_envio ? `: ${painel.erro_envio}` : '.'} O cron tenta de novo todo dia.</p>
              <button type="button" className="botao-secundario" disabled={!!ocupado}
                onClick={() => void acao('reenviar', async () => { await api.post(`/clientes/${cliente.id}/licenca/reenviar`); return 'Licença entregue à instalação.'; })}>
                {ocupado === 'reenviar' ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />} Reenviar agora
              </button>
            </div>
          )}
        </section>

        <form className="cartao space-y-4" onSubmit={(e) => {
          e.preventDefault();
          void acao('contrato', async () => {
            await api.put(`/clientes/${cliente.id}/contrato`, { ...contrato, valor: Number(contrato.valor), pagador_telefone: contrato.pagador_telefone || null });
            return 'Contrato salvo.';
          });
        }}>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-sm font-bold text-white">Contrato e cobrança</h2>
            {!painel.asaas_configurado && <span className="text-xs text-amber-300">Asaas não configurado no Console (CONSOLE_ASAAS_API_KEY)</span>}
          </div>
          <div className="grid gap-3 sm:grid-cols-3">
            <div>
              <label className="rotulo" htmlFor="plano">Plano</label>
              <select id="plano" className="campo" {...campoContrato('plano')}>
                <option value="mensal">Mensal</option><option value="trimestral">Trimestral</option>
                <option value="semestral">Semestral</option><option value="anual">Anual</option>
              </select>
            </div>
            <div>
              <label className="rotulo" htmlFor="valor">Valor por período (R$)</label>
              <input id="valor" className="campo" type="number" min={0.01} step={0.01} required {...campoContrato('valor')} />
            </div>
            <div>
              <label className="rotulo" htmlFor="meio">Forma de pagamento</label>
              <select id="meio" className="campo" {...campoContrato('meio')}>
                <option value="UNDEFINED">A escola escolhe (boleto, Pix ou cartão)</option>
                <option value="PIX">Pix</option><option value="BOLETO">Boleto</option>
              </select>
            </div>
            <div className="sm:col-span-2">
              <label className="rotulo" htmlFor="pag-nome">Quem paga (razão social ou nome)</label>
              <input id="pag-nome" className="campo" required minLength={3} {...campoContrato('pagador_nome')} />
            </div>
            <div>
              <label className="rotulo" htmlFor="pag-doc">CNPJ ou CPF</label>
              <input id="pag-doc" className="campo font-mono" required {...campoContrato('pagador_documento')} />
            </div>
            <div className="sm:col-span-2">
              <label className="rotulo" htmlFor="pag-email">E-mail para a fatura</label>
              <input id="pag-email" className="campo" type="email" required {...campoContrato('pagador_email')} />
            </div>
            <div>
              <label className="rotulo" htmlFor="pag-tel">Celular (opcional)</label>
              <input id="pag-tel" className="campo" {...campoContrato('pagador_telefone')} />
            </div>
            <div>
              <label className="rotulo" htmlFor="aviso">Avisar antes (dias)</label>
              <input id="aviso" className="campo" type="number" min={0} max={60} {...campoContrato('aviso_dias')} />
            </div>
            <div>
              <label className="rotulo" htmlFor="carencia">Carência após vencer (dias)</label>
              <input id="carencia" className="campo" type="number" min={0} max={60} {...campoContrato('carencia_dias')} />
            </div>
            <div>
              <label className="rotulo" htmlFor="antecedencia">Gerar cobrança antes (dias)</label>
              <input id="antecedencia" className="campo" type="number" min={1} max={60} {...campoContrato('antecedencia_cobranca_dias')} />
            </div>
          </div>
          <label className="flex items-center gap-2 text-sm text-slate-300">
            <input type="checkbox" checked={contrato.ativo} onChange={(e) => setContrato({ ...contrato, ativo: e.target.checked })} />
            Cobrança automática (o Console gera a cobrança no Asaas antes de cada vencimento)
          </label>
          <p className="text-xs text-slate-500">
            O Asaas envia a fatura por e-mail. Quando o pagamento é confirmado, a validade é estendida e a plataforma liberada na hora.
            Avisos e carência valem a partir da próxima licença emitida.
          </p>
          <button type="submit" className="botao" disabled={!!ocupado}>
            {ocupado === 'contrato' && <Loader2 className="h-4 w-4 animate-spin" />} Salvar contrato
          </button>
        </form>
      </div>

      <section className="cartao space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="flex items-center gap-2 text-sm font-bold text-white"><Receipt className="h-4 w-4" /> Cobranças</h2>
          <button type="button" className="botao-secundario" disabled={!!ocupado || !painel.contrato || emAberto || !painel.asaas_configurado}
            title={emAberto ? 'Já existe uma cobrança em aberto' : undefined}
            onClick={() => void acao('gerar', async () => { await api.post(`/clientes/${cliente.id}/cobrancas`); return 'Cobrança gerada no Asaas.'; })}>
            {ocupado === 'gerar' ? <Loader2 className="h-4 w-4 animate-spin" /> : <Plus className="h-4 w-4" />} Gerar cobrança agora
          </button>
        </div>
        {!painel.cobrancas.length ? (
          <p className="text-sm text-slate-400">Nenhuma cobrança ainda.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[720px] text-sm">
              <thead className="text-left text-xs uppercase tracking-wide text-slate-500">
                <tr><th className="py-2">Período</th><th>Vencimento</th><th>Valor</th><th>Situação</th><th>Fatura</th><th /></tr>
              </thead>
              <tbody className="divide-y divide-slate-800">
                {painel.cobrancas.map((c) => (
                  <React.Fragment key={c.id}>
                    <tr>
                      <td className="py-2 text-slate-300">{dataBr(c.periodo_inicio)} a {dataBr(c.periodo_fim)}</td>
                      <td className="text-slate-300">{dataBr(c.vencimento)}</td>
                      <td className="text-slate-300">{moeda(c.valor)}</td>
                      <td className={CORES_COBRANCA[c.status]}>
                        {c.status}{c.pago_em && <span className="block text-xs text-slate-500">{dataHora(c.pago_em)}{c.forma_pagamento ? ` · ${c.forma_pagamento}` : ''}</span>}
                      </td>
                      <td>
                        <div className="flex items-center gap-2">
                          {c.invoice_url && <a href={c.invoice_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-indigo-300 hover:underline">Abrir <ExternalLink className="h-3 w-3" /></a>}
                          {c.pix_copia_cola && (
                            <button type="button" className="inline-flex items-center gap-1 text-xs text-slate-400 hover:text-white"
                              onClick={() => void navigator.clipboard?.writeText(c.pix_copia_cola ?? '').then(() => setAviso('Pix copia e cola copiado.'))}>
                              <Copy className="h-3 w-3" /> Pix
                            </button>
                          )}
                        </div>
                      </td>
                      <td className="text-right">
                        {(c.status === 'pendente' || c.status === 'vencido') && (
                          <div className="flex justify-end gap-2">
                            <button type="button" className="text-xs text-emerald-300 hover:underline" onClick={() => setPagando(pagando === c.id ? null : c.id)}>Pago por fora</button>
                            <button type="button" className="inline-flex items-center gap-1 text-xs text-red-300 hover:underline" disabled={!!ocupado}
                              onClick={() => { if (window.confirm('Cancelar esta cobrança também no Asaas?')) void acao(`cancelar-${c.id}`, async () => { await api.post(`/cobrancas/${c.id}/cancelar`); return 'Cobrança cancelada.'; }); }}>
                              <Ban className="h-3 w-3" /> Cancelar
                            </button>
                          </div>
                        )}
                      </td>
                    </tr>
                    {c.alerta && (
                      <tr><td colSpan={6} className="pb-2 text-xs text-red-300"><AlertTriangle className="mr-1 inline h-3 w-3" />{c.alerta}</td></tr>
                    )}
                    {pagando === c.id && (
                      <tr>
                        <td colSpan={6} className="pb-3">
                          <form className="flex flex-wrap items-end gap-2" onSubmit={(e) => {
                            e.preventDefault();
                            const f = new FormData(e.currentTarget);
                            void acao(`pagar-${c.id}`, async () => {
                              const r = await api.post<{ licenca: { numero: number; valida_ate: string } | null }>(`/cobrancas/${c.id}/pagamento-manual`,
                                { data: f.get('data'), observacao: f.get('observacao') });
                              setPagando(null);
                              return r.licenca ? `Pagamento registrado. Licença ${r.licenca.numero} válida até ${dataBr(r.licenca.valida_ate)}.` : 'Pagamento registrado.';
                            });
                          }}>
                            <div><label className="rotulo" htmlFor={`data-${c.id}`}>Data do pagamento</label>
                              <input id={`data-${c.id}`} name="data" type="date" className="campo" defaultValue={hojeIso()} required /></div>
                            <div className="min-w-[240px] flex-1"><label className="rotulo" htmlFor={`obs-${c.id}`}>Como foi pago</label>
                              <input id={`obs-${c.id}`} name="observacao" className="campo" required minLength={3} placeholder="Transferência, comprovante nº..." /></div>
                            <button type="submit" className="botao" disabled={!!ocupado}>Confirmar pagamento</button>
                          </form>
                        </td>
                      </tr>
                    )}
                  </React.Fragment>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section className="cartao">
        <details>
          <summary className="flex cursor-pointer items-center gap-2 text-sm font-bold text-white"><CalendarClock className="h-4 w-4" /> Ajustar a validade à mão</summary>
          <form className="mt-3 grid gap-3 sm:grid-cols-4" onSubmit={(e) => {
            e.preventDefault();
            void acao('ajustar', async () => {
              const r = await api.post<{ numero: number; valida_ate: string; erro_envio: string | null }>(`/clientes/${cliente.id}/licenca/ajustar`, ajuste);
              setAjuste({ valida_ate: '', motivo: 'manual', observacao: '', confirmacao: '' });
              return `Licença ${r.numero} válida até ${dataBr(r.valida_ate)}${r.erro_envio ? ' (a instalação ainda não recebeu; o cron reenvia)' : ' enviada à instalação'}.`;
            });
          }}>
            <p className="text-xs text-slate-400 sm:col-span-4">
              Para cortesia, teste grátis ou correção. Emite uma licença nova (pode encurtar a validade) e envia na hora.
            </p>
            <div><label className="rotulo" htmlFor="aj-data">Válida até</label>
              <input id="aj-data" type="date" className="campo" required value={ajuste.valida_ate} onChange={(e) => setAjuste({ ...ajuste, valida_ate: e.target.value })} /></div>
            <div><label className="rotulo" htmlFor="aj-motivo">Motivo</label>
              <select id="aj-motivo" className="campo" value={ajuste.motivo} onChange={(e) => setAjuste({ ...ajuste, motivo: e.target.value })}>
                <option value="manual">Ajuste manual</option><option value="cortesia">Cortesia</option>
              </select></div>
            <div className="sm:col-span-2"><label className="rotulo" htmlFor="aj-obs">Justificativa</label>
              <input id="aj-obs" className="campo" required minLength={5} value={ajuste.observacao} onChange={(e) => setAjuste({ ...ajuste, observacao: e.target.value })} /></div>
            <div className="sm:col-span-2"><label className="rotulo" htmlFor="aj-conf">Digite <code className="text-slate-200">{cliente.slug}</code> para confirmar</label>
              <input id="aj-conf" className="campo font-mono" autoComplete="off" value={ajuste.confirmacao} onChange={(e) => setAjuste({ ...ajuste, confirmacao: e.target.value })} /></div>
            <div className="flex items-end">
              <button type="submit" className="botao" disabled={!!ocupado || !conectada || ajuste.confirmacao !== cliente.slug}>
                {ocupado === 'ajustar' && <Loader2 className="h-4 w-4 animate-spin" />} Emitir licença
              </button>
            </div>
          </form>
        </details>
      </section>

      <section className="cartao space-y-2">
        <h2 className="text-sm font-bold text-white">Licenças emitidas</h2>
        {!painel.licencas.length ? <p className="text-sm text-slate-400">Nenhuma ainda.</p> : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[640px] text-sm">
              <thead className="text-left text-xs uppercase tracking-wide text-slate-500">
                <tr><th className="py-2">Nº</th><th>Válida até</th><th>Motivo</th><th>Emitida</th><th>Entregue</th></tr>
              </thead>
              <tbody className="divide-y divide-slate-800">
                {painel.licencas.map((l) => (
                  <tr key={l.id}>
                    <td className="py-2 text-slate-300">{l.numero}</td>
                    <td className="text-slate-200">{dataBr(l.valida_ate)}</td>
                    <td className="text-slate-300">{NOMES_MOTIVO[l.motivo]}{l.observacao && <span className="block text-xs text-slate-500">{l.observacao}</span>}</td>
                    <td className="text-slate-400">{dataHora(l.emitida_em)}{l.emitida_por_nome && <span className="block text-xs">{l.emitida_por_nome}</span>}</td>
                    <td className={l.enviada_em ? 'text-emerald-300' : 'text-amber-300'}>{l.enviada_em ? dataHora(l.enviada_em) : 'pendente'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
};
