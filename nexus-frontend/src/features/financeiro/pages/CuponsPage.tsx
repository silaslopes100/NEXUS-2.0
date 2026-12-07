import React, { useCallback, useEffect, useState } from 'react';
import { Loader2, Pencil, Plus, Power, RefreshCw, X } from 'lucide-react';
import { financeiroApi } from '@/features/financeiro/api';
import { Cupom, CupomPayload, erroApi, formatBRL } from '@/features/financeiro/types';

const inputClass = 'w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white outline-none focus:border-blue-500';
const labelCls = 'mb-1 block text-xs font-semibold text-slate-400';

interface FormState {
  codigo: string;
  tipo: 'percentual' | 'valor';
  valor: string;
  valido_de: string;
  valido_ate: string;
  limite_usos: string;
  uma_vez_por_aluno: boolean;
  ativo: boolean;
}

const VAZIO: FormState = {
  codigo: '', tipo: 'percentual', valor: '', valido_de: '', valido_ate: '', limite_usos: '',
  uma_vez_por_aluno: false, ativo: true,
};

const num = (v: string) => Number(String(v).replace(',', '.'));
const data = (d: string | null) => (d ? new Date(`${d}T12:00:00`).toLocaleDateString('pt-BR') : '');

const payloadDe = (c: Cupom): CupomPayload => ({
  codigo: c.codigo, tipo: c.tipo, valor: c.valor, valido_de: c.valido_de, valido_ate: c.valido_ate,
  limite_usos: c.limite_usos, uma_vez_por_aluno: c.uma_vez_por_aluno, ativo: c.ativo,
});

/** Cadastro dos cupons de desconto que o aluno EAD usa ao comprar uma disciplina. */
export const CuponsPage: React.FC = () => {
  const [items, setItems] = useState<Cupom[]>([]);
  const [loading, setLoading] = useState(true);
  const [feedback, setFeedback] = useState('');
  const [editando, setEditando] = useState<Cupom | 'novo' | null>(null);
  const [form, setForm] = useState<FormState>(VAZIO);
  const [salvando, setSalvando] = useState(false);
  const [erroForm, setErroForm] = useState('');

  const load = useCallback(async () => {
    setLoading(true);
    try {
      setItems(await financeiroApi.listCupons());
    } catch (error) {
      setFeedback(erroApi(error, 'Não foi possível carregar os cupons.'));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const abrir = (c: Cupom | 'novo') => {
    setErroForm('');
    setEditando(c);
    setForm(c === 'novo' ? VAZIO : {
      codigo: c.codigo,
      tipo: c.tipo,
      valor: String(c.valor),
      valido_de: c.valido_de || '',
      valido_ate: c.valido_ate || '',
      limite_usos: c.limite_usos ? String(c.limite_usos) : '',
      uma_vez_por_aluno: c.uma_vez_por_aluno,
      ativo: c.ativo,
    });
  };

  const salvar = async (event: React.FormEvent) => {
    event.preventDefault();
    const valor = num(form.valor);
    if (!(valor > 0) || (form.tipo === 'percentual' && valor > 100)) {
      setErroForm(form.tipo === 'percentual' ? 'O desconto vai de 0,01% a 100%.' : 'Informe um valor maior que zero.');
      return;
    }
    const limite = form.limite_usos ? Math.round(num(form.limite_usos)) : null;
    if (limite !== null && !(limite >= 1)) { setErroForm('O limite de usos deve ser 1 ou mais.'); return; }
    const payload: CupomPayload = {
      codigo: form.codigo.trim().toUpperCase(),
      tipo: form.tipo,
      valor,
      valido_de: form.valido_de || null,
      valido_ate: form.valido_ate || null,
      limite_usos: limite,
      uma_vez_por_aluno: form.uma_vez_por_aluno,
      ativo: form.ativo,
    };
    setSalvando(true);
    setErroForm('');
    try {
      await financeiroApi.salvarCupom(payload, editando === 'novo' ? undefined : editando?.id);
      setFeedback('Cupom salvo.');
      setEditando(null);
      await load();
    } catch (error) {
      setErroForm(erroApi(error, 'Não foi possível salvar o cupom.'));
    } finally {
      setSalvando(false);
    }
  };

  const alternar = async (c: Cupom) => {
    try {
      await financeiroApi.salvarCupom({ ...payloadDe(c), ativo: !c.ativo }, c.id);
      await load();
    } catch (error) {
      setFeedback(erroApi(error, 'Não foi possível alterar o cupom.'));
    }
  };

  const validade = (c: Cupom) =>
    c.valido_de && c.valido_ate ? `${data(c.valido_de)} a ${data(c.valido_ate)}`
      : c.valido_ate ? `até ${data(c.valido_ate)}`
        : c.valido_de ? `a partir de ${data(c.valido_de)}` : 'Sem prazo';

  return (
    <div className="max-w-7xl space-y-6">
      <header className="glass flex flex-col justify-between gap-4 rounded-2xl border border-slate-800 bg-gradient-to-r from-slate-900 to-blue-950/30 p-6 shadow-xl sm:flex-row sm:items-center">
        <div>
          <h1 className="text-3xl font-extrabold text-white">Cupons de Desconto</h1>
          <p className="mt-1 text-sm text-slate-400">
            O aluno EAD digita o código ao comprar uma disciplina. O desconto vale sobre o total (disciplina e livro).
          </p>
        </div>
        <button onClick={() => abrir('novo')} className="inline-flex items-center gap-2 rounded-xl bg-blue-600 px-4 py-2.5 text-sm font-semibold text-on-accent"><Plus size={16} /> Novo cupom</button>
      </header>

      {feedback && (
        <div className="flex items-center justify-between rounded-xl border border-blue-500/30 bg-blue-500/10 p-3 text-sm text-blue-200">
          <span>{feedback}</span><button onClick={() => setFeedback('')} aria-label="Fechar aviso"><X size={16} /></button>
        </div>
      )}

      <section className="glass overflow-hidden rounded-2xl border border-slate-800 bg-slate-900/80">
        <div className="flex items-center justify-between border-b border-slate-800 p-4">
          <p className="text-xs text-slate-500">{items.length} cupom(ns)</p>
          <button onClick={load} title="Recarregar" className="rounded-xl border border-slate-700 p-2 text-slate-400 hover:text-white"><RefreshCw size={16} className={loading ? 'animate-spin' : ''} /></button>
        </div>
        {loading ? <div className="flex justify-center py-16 text-blue-400"><Loader2 className="animate-spin" /></div> : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-800 text-xs uppercase text-slate-500">
                <tr><th className="p-4">Código</th><th className="p-4">Desconto</th><th className="p-4">Validade</th><th className="p-4">Usos</th><th className="p-4">Regras</th><th className="p-4" /></tr>
              </thead>
              <tbody className="divide-y divide-slate-800">
                {items.map((c) => (
                  <tr key={c.id} className={`text-slate-300 ${c.ativo ? '' : 'opacity-50'}`}>
                    <td className="p-4">
                      <p className="font-mono font-semibold text-white">{c.codigo}</p>
                      {!c.ativo && <p className="text-xs text-slate-500">Inativo</p>}
                    </td>
                    <td className="p-4 font-semibold text-white">{c.tipo === 'percentual' ? `${c.valor}%` : formatBRL(c.valor)}</td>
                    <td className="p-4 text-xs">{validade(c)}</td>
                    <td className="p-4 text-xs">{c.usos}{c.limite_usos ? ` de ${c.limite_usos}` : ''}</td>
                    <td className="p-4 text-xs">{c.uma_vez_por_aluno ? 'Uma vez por aluno' : '—'}</td>
                    <td className="p-4">
                      <div className="flex justify-end gap-1">
                        <button onClick={() => abrir(c)} title="Editar" className="rounded-lg border border-slate-700 p-1.5 text-slate-400 hover:text-white"><Pencil size={14} /></button>
                        <button onClick={() => alternar(c)} title={c.ativo ? 'Desativar' : 'Ativar'} className={`rounded-lg border p-1.5 ${c.ativo ? 'border-red-500/40 text-red-300' : 'border-emerald-500/40 text-emerald-300'}`}><Power size={14} /></button>
                      </div>
                    </td>
                  </tr>
                ))}
                {!items.length && <tr><td colSpan={6} className="p-12 text-center text-slate-500">Nenhum cupom cadastrado.</td></tr>}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {editando && (
        <div className="fixed inset-0 z-50 flex items-center justify-center overflow-y-auto bg-black/70 p-4">
          <form onSubmit={salvar} className="glass my-auto w-full max-w-xl space-y-4 rounded-2xl border border-slate-800 bg-slate-900 p-6 shadow-2xl">
            <div className="flex items-center justify-between">
              <h2 className="text-xl font-bold text-white">{editando === 'novo' ? 'Novo cupom' : 'Editar cupom'}</h2>
              <button type="button" onClick={() => setEditando(null)} className="text-slate-400" aria-label="Fechar"><X /></button>
            </div>
            {erroForm && <p className="rounded-xl border border-red-500/30 bg-red-500/10 p-3 text-sm text-red-300">{erroForm}</p>}
            <div>
              <label className={labelCls} htmlFor="cupom-codigo">Código</label>
              <input id="cupom-codigo" className={`${inputClass} font-mono uppercase`} required minLength={3} maxLength={40}
                pattern="[A-Za-z0-9_\-]+" title="Letras, números, hífen e sublinhado"
                value={form.codigo} onChange={(e) => setForm({ ...form, codigo: e.target.value.toUpperCase() })} />
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              <div>
                <label className={labelCls} htmlFor="cupom-tipo">Tipo de desconto</label>
                <select id="cupom-tipo" className={inputClass} value={form.tipo} onChange={(e) => setForm({ ...form, tipo: e.target.value as FormState['tipo'] })}>
                  <option value="percentual">Percentual (%)</option>
                  <option value="valor">Valor fixo (R$)</option>
                </select>
              </div>
              <div>
                <label className={labelCls} htmlFor="cupom-valor">{form.tipo === 'percentual' ? 'Desconto (%)' : 'Desconto (R$)'}</label>
                <input id="cupom-valor" className={inputClass} required inputMode="decimal" value={form.valor} onChange={(e) => setForm({ ...form, valor: e.target.value })} />
              </div>
            </div>
            <div className="grid gap-3 sm:grid-cols-3">
              <div>
                <label className={labelCls} htmlFor="cupom-de">Válido de</label>
                <input id="cupom-de" type="date" className={inputClass} value={form.valido_de} onChange={(e) => setForm({ ...form, valido_de: e.target.value })} />
              </div>
              <div>
                <label className={labelCls} htmlFor="cupom-ate">Válido até</label>
                <input id="cupom-ate" type="date" className={inputClass} min={form.valido_de || undefined} value={form.valido_ate} onChange={(e) => setForm({ ...form, valido_ate: e.target.value })} />
              </div>
              <div>
                <label className={labelCls} htmlFor="cupom-limite">Limite de usos</label>
                <input id="cupom-limite" type="number" min={1} placeholder="Sem limite" className={inputClass} value={form.limite_usos} onChange={(e) => setForm({ ...form, limite_usos: e.target.value })} />
              </div>
            </div>
            <p className="text-[11px] text-slate-500">
              Contam como uso as compras com o cupom que não foram canceladas, inclusive as que aguardam pagamento.
            </p>
            <div className="flex flex-wrap gap-x-6 gap-y-2 text-sm text-slate-300">
              <label className="flex items-center gap-2">
                <input type="checkbox" checked={form.uma_vez_por_aluno} onChange={(e) => setForm({ ...form, uma_vez_por_aluno: e.target.checked })} /> Uma vez por aluno
              </label>
              <label className="flex items-center gap-2">
                <input type="checkbox" checked={form.ativo} onChange={(e) => setForm({ ...form, ativo: e.target.checked })} /> Ativo
              </label>
            </div>
            <button disabled={salvando} className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-blue-600 py-2.5 font-semibold text-on-accent disabled:opacity-50">
              {salvando && <Loader2 className="animate-spin" size={16} />} Salvar
            </button>
          </form>
        </div>
      )}
    </div>
  );
};
