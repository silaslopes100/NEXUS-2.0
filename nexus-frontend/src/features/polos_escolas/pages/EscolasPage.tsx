import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useLocation, useNavigate, useSearchParams } from 'react-router-dom';
import {
  ArrowLeft,
  BookOpen,
  Building2,
  CalendarDays,
  CheckCircle2,
  Edit2,
  KeyRound,
  Loader2,
  MapPin,
  Plus,
  Search,
  UserCheck,
  Users,
  X,
} from 'lucide-react';
import { alunosApi } from '@/features/alunos/api';
import { cliqueEmControle, estadoVoltar, rotaFichaAluno } from '@/features/alunos/fichaAluno';
import { EscolaEditModal } from '@/features/polos_escolas/components/EscolaEditModal';
import { PoloEditModal } from '@/features/polos_escolas/components/PoloEditModal';
import { SecretarioEscolaFields } from '@/features/polos_escolas/components/SecretarioEscolaFields';
import { polosEscolasApi } from '@/features/polos_escolas/api';
import { textoDocInternacional } from '@/lib/documentos';
import { PaisSelect } from '@/components/forms/PaisSelect';
import { rotuloCampoEndereco } from '@/lib/paises';
import { useCepAddress } from '@/features/polos_escolas/useCepAddress';
import {
  EscolaCreatePayload,
  EscolaItem,
  PoloItem,
  ResumoOperacionalEscola,
} from '@/types/polos';
import { useAuthStore } from '@/stores/authStore';

const PAGE_SIZE = 50;
const SEM_POLO = '__sem_polo__';
const initialForm: EscolaCreatePayload = {
  polo_id: '',
  nome: '',
  endereco: { logradouro: '', numero: '', complemento: '', bairro: '', cidade: '', estado: '', cep: '' },
  secretario_nome: '',
  secretario_cpf: '',
  secretario_email: '',
  secretario_senha: '',
};

type Indicador = 'alunos' | 'aulas' | 'professores' | 'turmas';
type Registro = Record<string, unknown>;

const statusClass = (status: string) =>
  status === 'ativo'
    ? 'border-emerald-500/30 bg-emerald-500/10 text-emerald-300'
    : 'border-slate-700 bg-slate-800 text-slate-400';

const IndicadorCard: React.FC<{
  label: string;
  value: number;
  icon: React.ReactNode;
  onClick?: () => void;
}> = ({ label, value, icon, onClick }) => (
  <button
    type="button"
    disabled={!onClick}
    onClick={onClick}
    className={`rounded-xl border border-slate-800 bg-slate-950/60 p-4 text-left ${
      onClick ? 'transition-colors hover:border-blue-500/50 hover:bg-slate-900' : 'cursor-default'
    }`}
  >
    <span className="flex items-center justify-between text-xs font-semibold uppercase text-slate-500">
      {label}
      <span className="text-blue-300">{icon}</span>
    </span>
    <strong className="mt-2 block text-2xl font-black text-white">{value}</strong>
  </button>
);

function mostrarValor(value: unknown): string {
  if (value === null || value === undefined || value === '') return '—';
  if (typeof value === 'string' && value.includes('T')) {
    const date = new Date(value);
    if (!Number.isNaN(date.getTime())) return date.toLocaleDateString('pt-BR');
  }
  return String(value);
}

export const EscolasPage: React.FC = () => {
  const navigate = useNavigate();
  const { user } = useAuthStore();
  const role = user?.perfil?.nome?.toLowerCase() || '';
  const isAdmin = role === 'admin';
  const location = useLocation();
  // Polo edita os dados do próprio polo (antes ficava na tela "Escolas Vinculadas").
  const [meuPolo, setMeuPolo] = useState<PoloItem | null>(null);
  const [carregandoPolo, setCarregandoPolo] = useState(false);
  const abrirMeuPolo = async () => {
    if (!user?.polo_id) return;
    setCarregandoPolo(true);
    try { setMeuPolo(await polosEscolasApi.obterPolo(user.polo_id)); }
    catch { setFeedback('Não foi possível carregar os dados do polo.'); }
    finally { setCarregandoPolo(false); }
  };
  const [searchParams, setSearchParams] = useSearchParams();
  const [schools, setSchools] = useState<EscolaItem[]>([]);
  const [poles, setPoles] = useState<PoloItem[]>([]);
  const [query, setQuery] = useState('');
  const [appliedQuery, setAppliedQuery] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  // ?polo_id=<id> chega dos indicadores da tela de Polos.
  const [poloFilter, setPoloFilter] = useState(() => (isAdmin ? searchParams.get('polo_id') || '' : ''));
  const [offset, setOffset] = useState(0);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [feedback, setFeedback] = useState('');
  const [createOpen, setCreateOpen] = useState(false);
  const [createError, setCreateError] = useState('');
  const [form, setForm] = useState<EscolaCreatePayload>(initialForm);
  const { changeAddress, lookup: cepLookup } = useCepAddress(
    (update) => setForm((current) => ({ ...current, endereco: update(current.endereco || {}) })),
    createOpen ? 'escola' : null,
    form.endereco?.pais,
  );
  const [selectedSchool, setSelectedSchool] = useState<EscolaItem | null>(null);
  const [summary, setSummary] = useState<ResumoOperacionalEscola | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [editingSchool, setEditingSchool] = useState<EscolaItem | null>(null);
  const [indicator, setIndicator] = useState<Indicador | null>(null);
  const [indicatorItems, setIndicatorItems] = useState<Registro[]>([]);
  const [indicatorLoading, setIndicatorLoading] = useState(false);

  const loadSchools = useCallback(async () => {
    setLoading(true);
    try {
      const result = await polosEscolasApi.listarEscolas({
        q: appliedQuery || undefined,
        status: statusFilter || undefined,
        polo_id: isAdmin
          ? (poloFilter && poloFilter !== SEM_POLO ? poloFilter : undefined)
          : user?.polo_id || undefined,
        sem_polo: isAdmin && poloFilter === SEM_POLO ? true : undefined,
        limit: PAGE_SIZE,
        offset,
      });
      setSchools(result.items || []);
      setTotal(result.total || 0);
    } catch (error) {
      const err = error as { response?: { data?: { detail?: string } } };
      setFeedback(err.response?.data?.detail || 'Não foi possível carregar as escolas.');
    } finally {
      setLoading(false);
    }
  }, [appliedQuery, isAdmin, offset, poloFilter, statusFilter, user?.polo_id]);

  useEffect(() => {
    void loadSchools();
  }, [loadSchools]);

  useEffect(() => {
    const loadPoles = isAdmin
      ? polosEscolasApi.listarPolos({ limit: 200 }).then((result) => result.items || [])
      : user?.polo_id
        ? polosEscolasApi.obterPolo(user.polo_id).then((polo) => [polo])
        : Promise.resolve([]);
    loadPoles.then((result) => {
      setPoles(result);
    }).catch((error: unknown) => {
      const err = error as { response?: { data?: { detail?: string } } };
      setFeedback(err.response?.data?.detail || 'Não foi possível carregar os polos.');
    });
  }, [isAdmin, user?.polo_id]);

  const openSchool = async (school: EscolaItem): Promise<EscolaItem | null> => {
    setSelectedSchool(school);
    setSummary(null);
    setIndicator(null);
    setDetailLoading(true);
    try {
      const [details, operationalSummary] = await Promise.all([
        polosEscolasApi.obterEscola(school.id),
        polosEscolasApi.getResumoOperacionalEscola(school.id),
      ]);
      setSelectedSchool(details);
      setSummary(operationalSummary);
      return details;
    } catch (error) {
      const err = error as { response?: { data?: { detail?: string } } };
      setFeedback(err.response?.data?.detail || 'Não foi possível carregar os dados da escola.');
      return null;
    } finally {
      setDetailLoading(false);
    }
  };

  // Ao voltar da ficha de um aluno, a URL traz ?escola=<id>&lista=alunos: reabre a escola e a lista.
  useEffect(() => {
    const escolaId = searchParams.get('escola');
    if (!escolaId) return;
    const lista = searchParams.get('lista');
    let ativo = true;
    polosEscolasApi.obterEscola(escolaId)
      .then(async (escola: EscolaItem) => {
        if (!ativo) return;
        const aberta = await openSchool(escola);
        if (ativo && aberta && lista === 'alunos') await loadIndicator('alunos', aberta);
      })
      .catch(() => {
        if (ativo) setFeedback('Não foi possível reabrir a escola.');
      });
    return () => {
      ativo = false;
    };
    // Só na montagem: depois disso a URL é limpa ao fechar o painel.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const closeSchool = () => {
    setSelectedSchool(null);
    setIndicator(null);
    if (searchParams.has('escola') || searchParams.has('lista')) {
      const proximo = new URLSearchParams(searchParams);
      proximo.delete('escola');
      proximo.delete('lista');
      setSearchParams(proximo, { replace: true });
    }
  };

  // "Voltar" da ficha do aluno: reabre esta escola com a lista de alunos.
  const estadoFichaEscola = useMemo(() => {
    const params = new URLSearchParams();
    if (isAdmin && poloFilter) params.set('polo_id', poloFilter);
    if (selectedSchool) {
      params.set('escola', selectedSchool.id);
      params.set('lista', 'alunos');
    }
    return estadoVoltar(`${location.pathname}?${params.toString()}`, 'Voltar para a escola');
  }, [isAdmin, poloFilter, selectedSchool, location.pathname]);

  const loadIndicator = async (kind: Indicador, escola: EscolaItem | null = selectedSchool) => {
    const selectedSchool = escola;
    if (!selectedSchool) return;
    setIndicator(kind);
    setIndicatorLoading(true);
    try {
      let items: Registro[] = [];
      if (kind === 'alunos') {
        if (!selectedSchool.polo_id) {
          setFeedback('Esta escola não tem polo vinculado. Vincule um polo para consultar os alunos.');
          setIndicatorItems([]);
          return;
        }
        const result = await alunosApi.listar(selectedSchool.polo_id, {
          escola_id: selectedSchool.id,
          limit: 100,
          offset: 0,
        });
        items = result.items as unknown as Registro[];
      } else if (kind === 'turmas') {
        const result = await alunosApi.listarTurmasEscola(selectedSchool.id);
        items = result.items as unknown as Registro[];
      } else if (kind === 'aulas') {
        const result = await polosEscolasApi.listarAulasEscola(selectedSchool.id, {
          limit: 100,
          offset: 0,
        });
        items = result.items as Registro[];
      } else {
        const result = await polosEscolasApi.listarProfessoresEscola(selectedSchool.id, {
          limit: 100,
          offset: 0,
        });
        items = result.items as Registro[];
      }
      setIndicatorItems(items);
    } catch (error) {
      const err = error as { response?: { data?: { detail?: string } } };
      setFeedback(err.response?.data?.detail || `Não foi possível carregar a lista de ${kind}.`);
      setIndicatorItems([]);
    } finally {
      setIndicatorLoading(false);
    }
  };

  const createSchool = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const poloId = isAdmin ? form.polo_id : user?.polo_id || '';
    if (!poloId) {
      setCreateError('Selecione um polo para cadastrar a escola.');
      return;
    }
    setCreateError('');
    setSaving(true);
    try {
      await polosEscolasApi.criarEscola(poloId, { ...form, polo_id: poloId });
      setCreateOpen(false);
      setForm({ ...initialForm, polo_id: user?.polo_id || '' });
      setFeedback('Escola cadastrada com sucesso.');
      setQuery('');
      setAppliedQuery('');
      setStatusFilter('');
      setPoloFilter('');
      setOffset(0);
      if (!appliedQuery && !statusFilter && !poloFilter && offset === 0) await loadSchools();
    } catch (error) {
      const err = error as { response?: { data?: { detail?: string } } };
      const detail = err.response?.data?.detail;
      setCreateError(typeof detail === 'string' ? detail : 'Não foi possível cadastrar a escola.');
    } finally {
      setSaving(false);
    }
  };

  const deactivateSchool = async (school: EscolaItem) => {
    if (!window.confirm(`Tornar a escola "${school.nome}" inativa? Os dados e vínculos serão preservados.`)) {
      return;
    }
    try {
      await polosEscolasApi.atualizarEscola(school.id, { status: 'inativo' });
      setFeedback('Escola desativada. Os dados e vínculos foram preservados.');
      await loadSchools();
      if (selectedSchool?.id === school.id) {
        setSelectedSchool({ ...selectedSchool, status: 'inativo' });
      }
    } catch (error) {
      const err = error as { response?: { data?: { detail?: string } } };
      setFeedback(err.response?.data?.detail || 'Não foi possível desativar a escola.');
    }
  };

  const address = selectedSchool?.endereco;
  const polesSorted = useMemo(
    () => [...poles].sort((a, b) => a.nome.localeCompare(b.nome, 'pt-BR')),
    [poles],
  );
  const poloNome = (school: EscolaItem) =>
    school.polo_nome || poles.find((polo) => polo.id === school.polo_id)?.nome || null;
  const indicatorColumns = useMemo(() => {
    if (!indicator) return [];
    const fields: Record<Indicador, Array<[string, keyof Registro]>> = {
      alunos: [['Nome', 'nome'], ['E-mail', 'email'], ['Matrícula', 'numero_matricula'], ['Status', 'status']],
      aulas: [['Data', 'data_aula'], ['Professor', 'professor_nome'], ['Conteúdo', 'conteudo'], ['Aulas previstas', 'total_aulas_previstas']],
      professores: [['Nome', 'nome'], ['E-mail', 'email'], ['Status', 'status'], ['Aulas', 'quantidade_aulas']],
      turmas: [['Turma', 'nome'], ['Alunos', 'total_alunos'], ['Início', 'data_inicio'], ['Fim', 'data_fim']],
    };
    return fields[indicator];
  }, [indicator]);

  return (
    <div className="mx-auto max-w-7xl space-y-6">
      <header className="glass flex flex-col justify-between gap-4 rounded-2xl border border-slate-800 bg-gradient-to-r from-slate-900 to-indigo-950/30 p-6 shadow-xl sm:flex-row sm:items-center">
        <div>
          <h1 className="text-3xl font-extrabold text-white">Escolas</h1>
          <p className="mt-1 text-sm text-slate-400">Cadastre, consulte e gerencie as escolas da rede.</p>
        </div>
        <div className="flex flex-wrap gap-2">
        {!isAdmin && user?.polo_id && (
          <button
            type="button"
            onClick={abrirMeuPolo}
            disabled={carregandoPolo}
            className="inline-flex items-center justify-center gap-2 rounded-xl border border-slate-700 bg-slate-900 px-4 py-2.5 text-sm font-semibold text-slate-200 hover:text-white disabled:opacity-60"
          >
            {carregandoPolo ? <Loader2 size={16} className="animate-spin" /> : <Edit2 size={16} />} Dados do polo
          </button>
        )}
        <button
          type="button"
          onClick={() => {
            setForm({ ...initialForm, polo_id: user?.polo_id || '' });
            setCreateError('');
            setCreateOpen(true);
          }}
          className="inline-flex items-center justify-center gap-2 rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-on-accent hover:bg-indigo-500"
        >
          <Plus size={16} /> Cadastrar escola
        </button>
        </div>
      </header>
      {meuPolo && (
        <PoloEditModal
          polo={meuPolo}
          onClose={() => setMeuPolo(null)}
          onSuccess={() => { setMeuPolo(null); setFeedback('Dados do polo atualizados.'); }}
        />
      )}

      {feedback && (
        <div role="status" className="flex items-center justify-between rounded-xl border border-blue-500/30 bg-blue-500/10 p-3 text-sm text-blue-200">
          <span className="flex items-center gap-2"><CheckCircle2 size={16} />{feedback}</span>
          <button type="button" onClick={() => setFeedback('')} aria-label="Fechar mensagem"><X size={16} /></button>
        </div>
      )}

      <section className="glass overflow-hidden rounded-2xl border border-slate-800 bg-slate-900/80">
        <div className="flex flex-col gap-3 border-b border-slate-800 p-4 sm:flex-row">
          <form
            className="flex flex-1 gap-2"
            onSubmit={(event) => {
              event.preventDefault();
              setOffset(0);
              setAppliedQuery(query.trim());
            }}
          >
            <div className="relative flex-1">
              <Search size={16} className="absolute left-3 top-2.5 text-slate-500" />
              <input
                value={query}
                onChange={(event) => setQuery(event.target.value)}
                placeholder="Buscar por escola ou cidade"
                className="w-full rounded-xl border border-slate-700 bg-slate-950 py-2 pl-9 pr-3 text-sm text-white outline-none focus:border-indigo-500"
              />
            </div>
            <button type="submit" className="rounded-xl bg-blue-600 px-4 text-sm font-semibold text-on-accent">Buscar</button>
          </form>
          <select
            value={statusFilter}
            onChange={(event) => { setStatusFilter(event.target.value); setOffset(0); }}
            className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
            aria-label="Filtrar por status"
          >
            <option value="">Todos os status</option>
            <option value="ativo">Ativas</option>
            <option value="inativo">Inativas</option>
          </select>
          {isAdmin && (
            <select
              value={poloFilter}
              onChange={(event) => { setPoloFilter(event.target.value); setOffset(0); }}
              className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white sm:max-w-xs"
              aria-label="Filtrar por polo"
            >
              <option value="">Todos os polos</option>
              <option value={SEM_POLO}>Sem polo vinculado</option>
              {polesSorted.map((polo) => <option key={polo.id} value={polo.id}>{polo.nome}</option>)}
            </select>
          )}
        </div>
        {loading ? (
          <div className="flex justify-center py-16 text-indigo-300"><Loader2 className="animate-spin" /></div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-800 text-xs uppercase text-slate-500">
                <tr><th className="p-4">Escola</th><th className="p-4">Polo</th><th className="p-4">Cidade</th><th className="p-4">Responsável</th><th className="p-4">Status</th><th className="p-4 text-right">Ações</th></tr>
              </thead>
              <tbody className="divide-y divide-slate-800">
                {schools.map((school) => (
                  <tr key={school.id} className="text-slate-300 hover:bg-slate-800/40">
                    <td className="p-4 font-semibold text-white">{school.nome}</td>
                    <td className="p-4">
                      {poloNome(school) || (
                        <span className="rounded-full border border-amber-500/30 bg-amber-500/10 px-2.5 py-1 text-xs text-amber-300">Sem polo</span>
                      )}
                    </td>
                    <td className="p-4">{school.endereco?.cidade || '—'}</td>
                    <td className="p-4">{school.secretario_nome || '—'}</td>
                    <td className="p-4"><span className={`rounded-full border px-2.5 py-1 text-xs ${statusClass(school.status)}`}>{school.status}</span></td>
                    <td className="p-4">
                      <div className="flex justify-end gap-2">
                        <button type="button" onClick={() => void openSchool(school)} className="rounded-lg border border-slate-700 px-3 py-1.5 text-xs text-slate-200 hover:bg-slate-800">Detalhes</button>
                        <button type="button" title="Editar escola" onClick={() => setEditingSchool(school)} className="rounded-lg border border-slate-700 p-1.5 text-slate-300 hover:bg-slate-800"><Edit2 size={15} /></button>
                        {school.status === 'ativo' && (
                          <button type="button" onClick={() => void deactivateSchool(school)} className="rounded-lg border border-red-500/30 px-3 py-1.5 text-xs text-red-300 hover:bg-red-500/10">Inativar</button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
                {!schools.length && <tr><td colSpan={6} className="p-12 text-center text-slate-500">Nenhuma escola encontrada.</td></tr>}
              </tbody>
            </table>
          </div>
        )}
        {total > PAGE_SIZE && (
          <footer className="flex items-center justify-between border-t border-slate-800 px-4 py-3 text-sm text-slate-400">
            <span>{offset + 1}–{Math.min(offset + schools.length, total)} de {total}</span>
            <div className="flex items-center gap-2">
              <button type="button" disabled={!offset} onClick={() => setOffset(Math.max(0, offset - PAGE_SIZE))} className="inline-flex items-center gap-1 rounded-lg border border-slate-700 px-3 py-1.5 disabled:opacity-40"><ArrowLeft size={14} /> Anterior</button>
              <button type="button" disabled={offset + PAGE_SIZE >= total} onClick={() => setOffset(offset + PAGE_SIZE)} className="rounded-lg border border-slate-700 px-3 py-1.5 disabled:opacity-40">Próxima</button>
            </div>
          </footer>
        )}
      </section>

      {selectedSchool && (
        <div className="fixed inset-0 z-40 flex justify-end bg-black/70" onMouseDown={(event) => {
          if (event.target === event.currentTarget) closeSchool();
        }}>
          <aside className="h-full w-full max-w-4xl overflow-y-auto border-l border-slate-800 bg-slate-900 p-5 shadow-2xl sm:p-7">
            <div className="mb-6 flex items-start justify-between gap-3">
              <div>
                <button type="button" onClick={closeSchool} className="mb-3 inline-flex items-center gap-1 text-xs text-slate-400 hover:text-white"><ArrowLeft size={14} /> Voltar à consulta</button>
                <h2 className="text-2xl font-bold text-white">{selectedSchool.nome}</h2>
                <span className={`mt-2 inline-flex rounded-full border px-2.5 py-1 text-xs ${statusClass(selectedSchool.status)}`}>{selectedSchool.status}</span>
              </div>
              <button type="button" onClick={closeSchool} aria-label="Fechar detalhes" className="rounded-lg p-2 text-slate-400 hover:bg-slate-800"><X /></button>
            </div>

            {detailLoading ? <div className="flex justify-center py-16 text-indigo-300"><Loader2 className="animate-spin" /></div> : (
              <div className="space-y-6">
                <section className="rounded-2xl border border-slate-800 bg-slate-950/50 p-4">
                  <h3 className="mb-4 flex items-center gap-2 font-semibold text-white"><Building2 size={17} className="text-indigo-300" /> Dados cadastrais</h3>
                  <div className="grid gap-3 text-sm sm:grid-cols-2 lg:grid-cols-3">
                    <div><span className="block text-xs uppercase text-slate-500">Polo</span><span className="text-slate-200">{poloNome(selectedSchool) || 'Sem polo vinculado'}</span></div>
                    <div><span className="block text-xs uppercase text-slate-500">Responsável</span><span className="text-slate-200">{selectedSchool.secretario_nome || '—'}</span></div>
                    <div><span className="block text-xs uppercase text-slate-500">{selectedSchool.secretario_cpf || !selectedSchool.secretario_doc?.doc_internacional_numero ? 'CPF' : 'Documento'}</span><span className="text-slate-200">{selectedSchool.secretario_cpf || textoDocInternacional(selectedSchool.secretario_doc) || '—'}</span></div>
                    <div><span className="block text-xs uppercase text-slate-500">E-mail</span><span className="text-slate-200">{selectedSchool.secretario_email || '—'}</span></div>
                    <div className="flex items-center gap-1 text-slate-200 sm:col-span-2"><MapPin size={14} className="text-slate-500" />{[address?.logradouro, address?.numero, address?.complemento, address?.bairro, address?.cidade, address?.estado, address?.cep].filter(Boolean).join(', ') || 'Endereço não informado'}</div>
                  </div>
                </section>

                <section>
                  <h3 className="mb-3 font-semibold text-white">Indicadores operacionais</h3>
                  {summary ? (
                    <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
                      <IndicadorCard label="Alunos" value={summary.alunos} icon={<Users size={17} />} onClick={() => void loadIndicator('alunos')} />
                      <IndicadorCard label="Aulas" value={summary.aulas} icon={<BookOpen size={17} />} onClick={() => void loadIndicator('aulas')} />
                      <IndicadorCard label="Professores" value={summary.professores} icon={<UserCheck size={17} />} onClick={() => void loadIndicator('professores')} />
                      <IndicadorCard label="Turmas" value={summary.turmas} icon={<CalendarDays size={17} />} onClick={() => void loadIndicator('turmas')} />
                      <IndicadorCard label="Licenças em estoque" value={summary.licencas_estoque} icon={<KeyRound size={17} />} />
                      <IndicadorCard label="Licenças de alunos" value={summary.licencas_alunos} icon={<Users size={17} />} />
                      <IndicadorCard label="Licenças atribuídas" value={summary.licencas_atribuidas} icon={<KeyRound size={17} />} />
                      <IndicadorCard label="Movimentações de licenças" value={summary.licencas_movimentacoes} icon={<KeyRound size={17} />} />
                      <IndicadorCard label="Pedidos de licenças" value={summary.pedidos_licencas} icon={<KeyRound size={17} />} />
                      <IndicadorCard label="Pedidos de livros" value={summary.pedidos_livros} icon={<BookOpen size={17} />} />
                    </div>
                  ) : <p className="rounded-xl border border-slate-800 p-4 text-sm text-slate-400">Os indicadores não estão disponíveis.</p>}
                </section>

                <button
                  type="button"
                  onClick={() => navigate(`${isAdmin ? '/admin' : '/polo'}/escolas/${selectedSchool.id}/licencas`)}
                  className="inline-flex items-center gap-2 rounded-xl bg-amber-600 px-4 py-2.5 text-sm font-semibold text-on-accent hover:bg-amber-500"
                >
                  <KeyRound size={16} /> Gestão de licenças da escola
                </button>

                {indicator && (
                  <section className="overflow-hidden rounded-2xl border border-slate-800 bg-slate-950/60">
                    <div className="flex items-center justify-between border-b border-slate-800 p-4">
                      <div>
                        <h3 className="font-semibold capitalize text-white">Lista de {indicator}</h3>
                        {indicator === 'alunos' && <p className="text-xs text-slate-500">Clique em um aluno para ver a ficha cadastral.</p>}
                      </div>
                      <button type="button" onClick={() => setIndicator(null)} className="rounded-lg p-1 text-slate-400 hover:bg-slate-800" aria-label="Fechar lista"><X size={18} /></button>
                    </div>
                    {indicatorLoading ? <div className="flex justify-center py-10 text-indigo-300"><Loader2 className="animate-spin" /></div> : (
                      <div className="overflow-x-auto">
                        <table className="w-full text-left text-sm">
                          <thead className="border-b border-slate-800 text-xs uppercase text-slate-500"><tr>{indicatorColumns.map(([label]) => <th key={label} className="p-3">{label}</th>)}</tr></thead>
                          <tbody className="divide-y divide-slate-800">
                            {indicatorItems.map((item, index) => {
                              // Alunos abrem a mesma ficha cadastral da tela de Alunos.
                              const ficha = indicator === 'alunos'
                                ? rotaFichaAluno(role, { id: String(item.id ?? ''), usuario_id: (item.usuario_id as string | null | undefined) ?? null })
                                : null;
                              return (
                                <tr
                                  key={String(item.id || item.aluno_id || index)}
                                  className={`text-slate-300 ${ficha ? 'cursor-pointer transition-colors hover:bg-slate-800/40' : ''}`}
                                  title={ficha ? 'Ver ficha cadastral' : undefined}
                                  onClick={ficha ? (event) => {
                                    if (cliqueEmControle(event)) return;
                                    navigate(ficha, { state: estadoFichaEscola });
                                  } : undefined}
                                >
                                  {indicatorColumns.map(([label, key], coluna) => (
                                    <td key={label} className="max-w-xs truncate p-3">
                                      {ficha && coluna === 0 ? (
                                        <Link to={ficha} state={estadoFichaEscola} className="font-semibold text-white hover:text-blue-300 hover:underline">
                                          {mostrarValor(item[key])}
                                        </Link>
                                      ) : mostrarValor(item[key])}
                                    </td>
                                  ))}
                                </tr>
                              );
                            })}
                            {!indicatorItems.length && <tr><td colSpan={indicatorColumns.length} className="p-8 text-center text-slate-500">Nenhum registro encontrado.</td></tr>}
                          </tbody>
                        </table>
                      </div>
                    )}
                  </section>
                )}
              </div>
            )}
          </aside>
        </div>
      )}

      {createOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4">
          <form onSubmit={createSchool} className="glass max-h-[90vh] w-full max-w-2xl space-y-4 overflow-y-auto rounded-2xl border border-slate-800 bg-slate-900 p-6">
            <div className="flex items-center justify-between"><h2 className="text-xl font-bold text-white">Cadastrar escola</h2><button type="button" onClick={() => setCreateOpen(false)} aria-label="Fechar"><X /></button></div>
            {createError && <p role="alert" className="text-sm text-red-300">{createError}</p>}
            <input required minLength={2} className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2.5 text-sm text-white" placeholder="Nome da escola" value={form.nome} onChange={(event) => setForm({ ...form, nome: event.target.value })} />
            {isAdmin && <select required className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2.5 text-sm text-white" value={form.polo_id} onChange={(event) => setForm({ ...form, polo_id: event.target.value, secretario_usuario_id: '' })}><option value="">Selecione o polo</option>{poles.map((polo) => <option key={polo.id} value={polo.id}>{polo.nome}</option>)}</select>}
            <div className="grid gap-3 sm:grid-cols-2">
              <PaisSelect aria-label="País" className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2.5 text-sm text-white sm:col-span-2" value={form.endereco?.pais} onChange={(pais) => changeAddress('pais', pais)} />
              {(['cep', 'logradouro', 'numero', 'complemento', 'bairro', 'cidade', 'estado'] as const).map((field) => <input key={field} className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2.5 text-sm text-white" placeholder={rotuloCampoEndereco(field, form.endereco?.pais)} value={form.endereco?.[field] || ''} onChange={(event) => changeAddress(field, event.target.value)} />)}
            </div>
            {cepLookup.message && <p role={cepLookup.status === 'error' ? 'alert' : 'status'} className={`text-xs ${cepLookup.status === 'error' ? 'text-red-300' : 'text-slate-400'}`}>{cepLookup.message}</p>}
            <SecretarioEscolaFields poloId={form.polo_id} values={form} onChange={(update) => setForm((current) => ({ ...current, ...update }))} />
            <div className="flex justify-end gap-2"><button type="button" onClick={() => setCreateOpen(false)} className="rounded-xl border border-slate-700 px-4 py-2 text-sm text-slate-300">Cancelar</button><button type="submit" disabled={saving} className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2 text-sm font-semibold text-on-accent disabled:opacity-50">{saving && <Loader2 className="animate-spin" size={15} />}Cadastrar</button></div>
          </form>
        </div>
      )}

      {editingSchool && <EscolaEditModal escola={editingSchool} polos={poles} onClose={() => setEditingSchool(null)} onSuccess={() => void loadSchools()} />}
    </div>
  );
};
