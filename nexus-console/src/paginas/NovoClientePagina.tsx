import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Loader2 } from 'lucide-react';
import { api, Cliente } from '@/lib/api';

/** "Instituto Aurora de Ensino" -> "instituto-aurora-de-ensino" */
export const gerarSlug = (nome: string) =>
  nome
    .normalize('NFD')
    .replace(/[̀-ͯ]/g, '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, 60);

export const NovoClientePagina: React.FC = () => {
  const navigate = useNavigate();
  const [nome, setNome] = useState('');
  const [slug, setSlug] = useState('');
  const [slugEditado, setSlugEditado] = useState(false);
  const [observacoes, setObservacoes] = useState('');
  const [erro, setErro] = useState<string | null>(null);
  const [salvando, setSalvando] = useState(false);

  const salvar = async (e: React.FormEvent) => {
    e.preventDefault();
    setErro(null);
    setSalvando(true);
    try {
      const cliente = await api.post<Cliente>('/clientes', { nome, slug, observacoes: observacoes || null });
      navigate(`/clientes/${cliente.id}/configuracao`);
    } catch (err) {
      setErro((err as Error).message);
    } finally {
      setSalvando(false);
    }
  };

  return (
    <form onSubmit={salvar} className="mx-auto max-w-xl space-y-5">
      <div>
        <h1 className="text-2xl font-bold text-white">Novo cliente</h1>
        <p className="text-sm text-slate-400">
          Depois de cadastrar, você liga a instalação do cliente e define marca, tema, edição e módulos.
        </p>
      </div>
      {erro && <p role="alert" className="rounded-lg border border-red-500/40 bg-red-500/10 p-3 text-sm text-red-200">{erro}</p>}
      <div className="cartao space-y-4">
        <div>
          <label className="rotulo" htmlFor="nome">Nome do cliente</label>
          <input id="nome" className="campo" required minLength={2} maxLength={160} value={nome}
            onChange={(e) => { setNome(e.target.value); if (!slugEditado) setSlug(gerarSlug(e.target.value)); }} />
        </div>
        <div>
          <label className="rotulo" htmlFor="slug">Identificador</label>
          <input id="slug" className="campo font-mono" required pattern="[a-z0-9][a-z0-9\-]{1,58}[a-z0-9]" value={slug}
            onChange={(e) => { setSlug(e.target.value); setSlugEditado(true); }} />
          <p className="mt-1 text-xs text-slate-500">Letras minúsculas, números e hífens. Sugestão para o INSTALACAO_ID.</p>
        </div>
        <div>
          <label className="rotulo" htmlFor="obs">Observações (contrato, contatos...)</label>
          <textarea id="obs" className="campo" rows={3} maxLength={2000} value={observacoes} onChange={(e) => setObservacoes(e.target.value)} />
        </div>
      </div>
      <div className="flex justify-end gap-2">
        <button type="button" className="botao-secundario" onClick={() => navigate('/')}>Cancelar</button>
        <button type="submit" className="botao" disabled={salvando}>
          {salvando && <Loader2 className="h-4 w-4 animate-spin" />} Cadastrar cliente
        </button>
      </div>
    </form>
  );
};
