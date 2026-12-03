import React, { useCallback, useEffect, useState } from 'react';
import { Loader2, Trash2, UserPlus, X } from 'lucide-react';
import { apiErrorMessage } from '@/features/alunos/api';
import { AlunoFormModal } from '@/features/alunos/components/AlunoFormModal';
import { AlunoTurma, Turma, turmasApi } from '@/features/turmas/api';
import { inputCls } from '@/features/turmas/components/TurmaFormModal';

interface TurmaAlunosPanelProps {
  turma: Turma;
  onClose?: (houveAlteracao: boolean) => void;
  /** Dentro da página de detalhe (sem moldura de modal). */
  embutido?: boolean;
  /** Turma concluída/cancelada: só a lista. */
  somenteLeitura?: boolean;
  onAlterado?: () => void;
}

export const TurmaAlunosPanel: React.FC<TurmaAlunosPanelProps> = ({
  turma, onClose, embutido = false, somenteLeitura = false, onAlterado,
}) => {
  const [alunos, setAlunos] = useState<AlunoTurma[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [busca, setBusca] = useState('');
  const [disponiveis, setDisponiveis] = useState<AlunoTurma[]>([]);
  const [buscando, setBuscando] = useState(false);
  const [versao, setVersao] = useState(0);
  const [processandoId, setProcessandoId] = useState<string | null>(null);
  const [confirmandoId, setConfirmandoId] = useState<string | null>(null);
  const [alterado, setAlterado] = useState(false);
  const [erro, setErro] = useState('');
  const [cadastrandoAluno, setCadastrandoAluno] = useState(false);
  // Seleção mantida entre buscas: dá para buscar, marcar, buscar de novo e marcar mais.
  const [selecionados, setSelecionados] = useState<Map<string, AlunoTurma>>(new Map());
  const [matriculando, setMatriculando] = useState(false);
  const [aviso, setAviso] = useState('');

  useEffect(() => {
    let ativo = true;
    setLoading(true);
    turmasApi
      .listarAlunos(turma.id)
      .then((pagina) => {
        if (!ativo) return;
        setAlunos(pagina.items);
        setTotal(pagina.total);
      })
      .catch((e) => ativo && setErro(apiErrorMessage(e, 'Erro ao carregar alunos da turma.')))
      .finally(() => ativo && setLoading(false));
    return () => {
      ativo = false;
    };
  }, [turma.id, versao]);

  useEffect(() => {
    let ativo = true;
    setBuscando(true);
    const timer = window.setTimeout(() => {
      turmasApi
        .buscarAlunosDisponiveis(turma.id, busca.trim())
        .then((itens) => ativo && setDisponiveis(itens))
        .catch((e) => ativo && setErro(apiErrorMessage(e, 'Erro ao buscar alunos.')))
        .finally(() => ativo && setBuscando(false));
    }, 300);
    return () => {
      ativo = false;
      window.clearTimeout(timer);
    };
  }, [turma.id, busca, versao]);

  const executar = useCallback(
    async (alunoId: string, acao: () => Promise<void>, mensagemErro: string) => {
      setProcessandoId(alunoId);
      setErro('');
      setAviso('');
      try {
        await acao();
        setAlterado(true);
        setConfirmandoId(null);
        setVersao((atual) => atual + 1);
        onAlterado?.();
      } catch (e) {
        setErro(apiErrorMessage(e, mensagemErro));
      } finally {
        setProcessandoId(null);
      }
    },
    [onAlterado]
  );

  const alternar = (aluno: AlunoTurma) =>
    setSelecionados((atual) => {
      const novo = new Map(atual);
      if (novo.has(aluno.aluno_id)) novo.delete(aluno.aluno_id); else novo.set(aluno.aluno_id, aluno);
      return novo;
    });

  const todosVisiveisMarcados = disponiveis.length > 0 && disponiveis.every((a) => selecionados.has(a.aluno_id));
  const alternarVisiveis = () =>
    setSelecionados((atual) => {
      const novo = new Map(atual);
      disponiveis.forEach((a) => (todosVisiveisMarcados ? novo.delete(a.aluno_id) : novo.set(a.aluno_id, a)));
      return novo;
    });

  const matricularSelecionados = async () => {
    if (selecionados.size === 0) return;
    setMatriculando(true);
    setErro('');
    setAviso('');
    try {
      const r = await turmasApi.matricularAlunos(turma.id, [...selecionados.keys()]);
      setAviso(
        `${r.matriculados} aluno(s) matriculado(s)` + (r.ja_matriculados ? `; ${r.ja_matriculados} já estava(m) na turma.` : '.')
      );
      setSelecionados(new Map());
      setAlterado(true);
      setVersao((atual) => atual + 1);
      onAlterado?.();
    } catch (e) {
      setErro(apiErrorMessage(e, 'Não foi possível matricular os alunos.'));
    } finally {
      setMatriculando(false);
    }
  };

  const remover = (alunoId: string) =>
    void executar(alunoId, () => turmasApi.removerAluno(turma.id, alunoId), 'Não foi possível remover o aluno.');

  const fechar = () => onClose?.(alterado);
  const vagas = (turma as Turma & { vagas?: number | null }).vagas;

  const conteudo = (
    <>
        {erro && (
          <div role="alert" className="rounded-xl border border-red-500/30 bg-red-500/10 p-3 text-sm text-red-200">
            {erro}
          </div>
        )}
        {aviso && !erro && (
          <div role="status" className="rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-3 text-sm text-emerald-200">
            {aviso}
          </div>
        )}

        {!somenteLeitura && (
        <div className="space-y-2">
          {vagas ? (
            <p className={`text-xs ${total >= vagas ? 'text-amber-300' : 'text-slate-500'}`}>
              {total} de {vagas} vagas ocupadas{total >= vagas ? ' — turma lotada' : ''}.
            </p>
          ) : null}
          <label className="block space-y-1.5 text-sm text-slate-300">
            <span>Matricular alunos</span>
            <input
              className={inputCls}
              placeholder="Buscar por nome ou matrícula"
              value={busca}
              onChange={(e) => setBusca(e.target.value)}
            />
          </label>
          <div className="overflow-hidden rounded-xl border border-slate-800">
            {!buscando && disponiveis.length > 0 && (
              <label className="flex cursor-pointer items-center gap-3 border-b border-slate-800 bg-slate-950/60 px-3 py-2 text-xs font-semibold text-slate-400">
                <input
                  type="checkbox"
                  className="h-4 w-4 accent-blue-500"
                  checked={todosVisiveisMarcados}
                  onChange={alternarVisiveis}
                />
                Selecionar todos os {disponiveis.length} da lista
              </label>
            )}
            <ul className="max-h-60 divide-y divide-slate-800 overflow-y-auto">
              {buscando && (
                <li className="p-3 text-center">
                  <Loader2 className="mx-auto animate-spin text-slate-400" size={16} />
                </li>
              )}
              {!buscando && disponiveis.length === 0 && (
                <li className="p-3 text-center text-sm text-slate-500">Nenhum aluno disponível. Usuários ainda sem cadastro acadêmico podem ser vinculados abaixo.</li>
              )}
              {!buscando &&
                disponiveis.map((aluno) => (
                  <li key={aluno.aluno_id}>
                    <label className={`flex cursor-pointer items-center gap-3 p-3 text-sm hover:bg-slate-800/40 ${selecionados.has(aluno.aluno_id) ? 'bg-blue-500/10' : ''}`}>
                      <input
                        type="checkbox"
                        className="h-4 w-4 shrink-0 accent-blue-500"
                        checked={selecionados.has(aluno.aluno_id)}
                        onChange={() => alternar(aluno)}
                      />
                      <span className="min-w-0">
                        <span className="block truncate font-semibold text-white">{aluno.nome || aluno.email}</span>
                        <span className="block truncate text-xs text-slate-500">{aluno.numero_matricula || 'Sem matrícula'}</span>
                      </span>
                    </label>
                  </li>
                ))}
            </ul>
          </div>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="text-xs text-slate-400">
              {selecionados.size === 0
                ? 'Marque os alunos e matricule todos de uma vez. A seleção é mantida entre buscas.'
                : `${selecionados.size} aluno(s) selecionado(s)`}
              {vagas && selecionados.size > Math.max(vagas - total, 0) ? (
                <span className="ml-1 text-amber-300">— só restam {Math.max(vagas - total, 0)} vaga(s).</span>
              ) : null}
            </span>
            <span className="flex gap-2">
              {selecionados.size > 0 && (
                <button
                  type="button"
                  disabled={matriculando}
                  onClick={() => setSelecionados(new Map())}
                  className="rounded-lg border border-slate-700 px-3 py-1.5 text-xs font-semibold text-slate-300 hover:bg-slate-800 disabled:opacity-60"
                >
                  Limpar seleção
                </button>
              )}
              <button
                type="button"
                disabled={selecionados.size === 0 || matriculando}
                onClick={() => void matricularSelecionados()}
                className="flex items-center gap-1.5 rounded-lg bg-blue-600 px-3 py-1.5 text-xs font-semibold text-on-accent hover:bg-blue-500 disabled:opacity-50"
              >
                {matriculando ? <Loader2 size={14} className="animate-spin" /> : <UserPlus size={14} />}
                Matricular selecionados{selecionados.size ? ` (${selecionados.size})` : ''}
              </button>
            </span>
          </div>
          {turma.polo_id && (
            <button type="button" onClick={() => setCadastrandoAluno(true)} className="text-sm text-blue-300 hover:text-blue-200">
              Vincular usuário aluno existente
            </button>
          )}
          {turma.polo_id && <p className="text-xs text-slate-500">Após vincular a conta, selecione o aluno para matriculá-lo na turma.</p>}
        </div>
        )}

        <div className="space-y-2">
          <h3 className="text-sm font-semibold text-slate-300">Matriculados ({total})</h3>
          <ul className="max-h-72 divide-y divide-slate-800 overflow-y-auto rounded-xl border border-slate-800">
            {loading && (
              <li className="p-4 text-center">
                <Loader2 className="mx-auto animate-spin text-slate-400" size={18} />
              </li>
            )}
            {!loading && alunos.length === 0 && (
              <li className="p-4 text-center text-sm text-slate-500">Nenhum aluno matriculado.</li>
            )}
            {!loading &&
              alunos.map((aluno) => (
                <li key={aluno.aluno_id} className="flex items-center justify-between gap-3 p-3 text-sm">
                  <span className="min-w-0">
                    <span className="block truncate font-semibold text-white">{aluno.nome || aluno.email || aluno.aluno_id}</span>
                    <span className="block truncate text-xs text-slate-500">{aluno.numero_matricula || 'Sem matrícula'}</span>
                  </span>
                  {somenteLeitura ? null : confirmandoId === aluno.aluno_id ? (
                    <span className="flex shrink-0 gap-2">
                      <button
                        type="button"
                        disabled={processandoId !== null}
                        onClick={() => remover(aluno.aluno_id)}
                        className="rounded-lg bg-red-600 px-3 py-1.5 text-xs font-semibold text-on-accent hover:bg-red-500 disabled:opacity-60"
                      >
                        Confirmar
                      </button>
                      <button
                        type="button"
                        disabled={processandoId !== null}
                        onClick={() => setConfirmandoId(null)}
                        className="rounded-lg border border-slate-700 px-3 py-1.5 text-xs font-semibold text-slate-300 hover:bg-slate-800 disabled:opacity-60"
                      >
                        Cancelar
                      </button>
                    </span>
                  ) : (
                    <button
                      type="button"
                      aria-label={`Remover ${aluno.nome || 'aluno'} da turma`}
                      onClick={() => setConfirmandoId(aluno.aluno_id)}
                      className="shrink-0 rounded-lg border border-red-500/30 p-2 text-red-300 hover:bg-red-500/10"
                    >
                      <Trash2 size={14} />
                    </button>
                  )}
                </li>
              ))}
          </ul>
          {total > alunos.length && !loading && (
            <p className="text-xs text-slate-500">Exibindo os primeiros {alunos.length} alunos.</p>
          )}
        </div>
    </>
  );

  const cadastro = cadastrandoAluno && turma.polo_id && (
        <AlunoFormModal
          poloId={turma.polo_id}
          escolas={[]}
          escolaFixaId={turma.escola_id}
          inicialExistente
          onClose={() => setCadastrandoAluno(false)}
          onSuccess={() => { setCadastrandoAluno(false); setBusca(''); setVersao((atual) => atual + 1); }}
        />
  );

  if (embutido) {
    return (
      <div className="space-y-5">
        {conteudo}
        {cadastro}
      </div>
    );
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center overflow-y-auto bg-black/70 p-4"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) fechar();
      }}
    >
      <section
        role="dialog"
        aria-modal="true"
        aria-labelledby="turma-alunos-titulo"
        className="glass my-auto w-full max-w-3xl space-y-5 rounded-2xl border border-slate-700 bg-slate-900 p-5 shadow-2xl sm:p-7"
      >
        <header className="flex items-start justify-between gap-4">
          <div>
            <p className="text-xs font-bold uppercase tracking-wider text-blue-300">Alunos da turma</p>
            <h2 id="turma-alunos-titulo" className="mt-1 text-xl font-bold text-white">
              {turma.nome}
            </h2>
          </div>
          <button
            type="button"
            aria-label="Fechar"
            onClick={fechar}
            className="rounded-lg p-2 text-slate-400 hover:bg-slate-800 hover:text-white"
          >
            <X size={20} />
          </button>
        </header>
        {conteudo}
      </section>
      {cadastro}
    </div>
  );
};
