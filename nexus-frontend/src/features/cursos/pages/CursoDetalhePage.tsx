import React, { useEffect, useState } from 'react';
import { Link, useLocation, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { AlertCircle, AlertTriangle, ArrowLeft, Edit2, Loader2, Trash2 } from 'lucide-react';
import {
  Curso,
  cursosApi,
  cursosApiErrorMessage,
  Disciplina,
  ROTULO_MODALIDADE_CURSO,
  ROTULO_NIVEL,
  ROTULO_STATUS_CURSO,
  Turma,
} from '@/features/cursos/api';
import { CursoFormModal } from '@/features/cursos/components/CursoFormModal';
import { formatarData, ROTULO_MODALIDADE } from '@/features/turmas/api';
import { baseTurmas, SeloSituacao } from '@/features/turmas/pages/TurmasPage';
import { normalizeUserRole, useAuthStore } from '@/stores/authStore';

type Aba = 'dados' | 'disciplinas' | 'turmas';

const Dado: React.FC<{ label: string; children: React.ReactNode }> = ({ label, children }) => (
  <div className="min-w-0 rounded-xl border border-slate-800 bg-slate-950/60 p-3">
    <p className="text-[10px] uppercase tracking-wider text-slate-500">{label}</p>
    <div className="mt-1 break-words text-sm font-semibold text-white">{children}</div>
  </div>
);

const COR_STATUS: Record<string, string> = {
  ativo: 'border-emerald-500/40 bg-emerald-500/10 text-emerald-200',
  cancelado: 'border-red-500/40 bg-red-500/10 text-red-200',
  inativo: 'border-slate-600 bg-slate-800 text-slate-300',
};

export const CursoDetalhePage: React.FC = () => {
  const { cursoId } = useParams<{ cursoId: string }>();
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const [params, setParams] = useSearchParams();
  const { user, perfil } = useAuthStore();
  const role = normalizeUserRole(perfil?.nome ?? user?.perfil?.nome);
  const isAdmin = role === 'admin';
  // /admin/cursos, /polo/cursos ou /escola/cursos, conforme a rota atual.
  const base = `${pathname.split('/cursos')[0]}/cursos`;
  const baseTurma = baseTurmas(role);

  const [curso, setCurso] = useState<Curso | null>(null);
  const [disciplinas, setDisciplinas] = useState<Disciplina[]>([]);
  const [turmas, setTurmas] = useState<Turma[]>([]);
  const [erro, setErro] = useState('');
  const [erroVinculos, setErroVinculos] = useState('');
  const [confirmandoExclusao, setConfirmandoExclusao] = useState(false);
  const [excluindo, setExcluindo] = useState(false);
  const [editando, setEditando] = useState(false);
  const [aviso, setAviso] = useState('');
  const [versao, setVersao] = useState(0);

  useEffect(() => {
    if (!cursoId) return;
    let ativo = true;
    cursosApi
      .obter(cursoId)
      .then((c) => ativo && setCurso(c))
      .catch((e) => ativo && setErro(cursosApiErrorMessage(e, 'Curso não encontrado.')));
    cursosApi
      .detalhesCurso(cursoId)
      .then((d) => {
        if (!ativo) return;
        setDisciplinas(d.disciplinas);
        setTurmas(d.turmas);
      })
      .catch((e) => ativo && setErroVinculos(cursosApiErrorMessage(e, 'Não foi possível carregar disciplinas e turmas.')));
    return () => {
      ativo = false;
    };
  }, [cursoId, versao]);

  const abas: { id: Aba; rotulo: string }[] = [
    { id: 'dados', rotulo: 'Dados' },
    { id: 'disciplinas', rotulo: `Disciplinas (${disciplinas.length})` },
    { id: 'turmas', rotulo: `Turmas (${turmas.length})` },
  ];
  const abaParam = params.get('aba') as Aba | null;
  const aba: Aba = abas.some((a) => a.id === abaParam) ? (abaParam as Aba) : 'dados';
  const trocarAba = (nova: Aba) => {
    const p = new URLSearchParams(params);
    if (nova === 'dados') p.delete('aba'); else p.set('aba', nova);
    setParams(p, { replace: true });
  };

  if (erro && !curso) {
    return (
      <div className="mx-auto max-w-xl space-y-4 py-16 text-center">
        <AlertCircle className="mx-auto h-10 w-10 text-red-400" />
        <p className="text-sm text-slate-300">{erro}</p>
        <Link to={base} className="text-sm font-semibold text-blue-400">Voltar para os cursos</Link>
      </div>
    );
  }
  if (!curso) {
    return <div className="flex justify-center py-24"><Loader2 className="h-8 w-8 animate-spin text-nexus-yellow" /></div>;
  }

  const excluir = async () => {
    setExcluindo(true);
    try {
      await cursosApi.excluir(curso.id);
      navigate(base);
    } catch (e) {
      setErro(cursosApiErrorMessage(e, 'Não foi possível excluir o curso. Verifique se há vínculos acadêmicos.'));
      setConfirmandoExclusao(false);
      setExcluindo(false);
    }
  };

  const status = curso.status ?? 'ativo';

  return (
    <div className="space-y-6">
      <header className="glass space-y-4 rounded-2xl border border-slate-800 bg-slate-900/80 p-5 sm:p-6">
        <Link to={base} className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-400 hover:text-nexus-yellow">
          <ArrowLeft className="h-3.5 w-3.5" /> Voltar para os cursos
        </Link>
        <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
          <div className="min-w-0">
            <p className="text-xs text-slate-400">
              {curso.nivel_academico ? ROTULO_NIVEL[curso.nivel_academico] : 'Nível não informado'}
              {' · '}
              {ROTULO_MODALIDADE_CURSO[curso.modalidade ?? 'hibrido']}
            </p>
            <h1 className="mt-1 break-words text-2xl font-extrabold text-white">{curso.nome}</h1>
            <span className={`mt-2 inline-flex rounded-full border px-2 py-0.5 text-[11px] font-semibold ${COR_STATUS[status] ?? COR_STATUS.inativo}`}>
              {ROTULO_STATUS_CURSO[status] ?? status}
            </span>
          </div>
          {isAdmin && (
            <div className="flex flex-wrap gap-2">
              <button type="button" onClick={() => { setAviso(''); setEditando(true); }}
                className="flex items-center gap-1.5 rounded-xl bg-nexus-yellow px-4 py-2 text-xs font-bold text-ink hover:bg-nexus-yellow-hover">
                <Edit2 className="h-3.5 w-3.5" /> Editar curso
              </button>
              <button type="button" onClick={() => setConfirmandoExclusao(true)} aria-label="Excluir curso" title="Excluir curso"
                className="rounded-xl bg-slate-800 p-2 text-slate-400 hover:bg-red-500/15 hover:text-red-400">
                <Trash2 className="h-4 w-4" />
              </button>
            </div>
          )}
        </div>
        {!curso.calendario_id && (
          <p role="status" className="flex items-start gap-2 rounded-xl border border-amber-500/30 bg-amber-500/10 p-3 text-xs text-amber-200">
            <AlertTriangle className="h-4 w-4 shrink-0" aria-hidden />
            Curso sem Calendário Acadêmico: não é possível criar turmas até vincular um calendário.
          </p>
        )}
        {erro && (
          <p role="alert" className="rounded-xl border border-red-500/30 bg-red-500/10 p-3 text-sm text-red-200">{erro}</p>
        )}
        {aviso && !erro && (
          <p role="status" className="rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-3 text-sm text-emerald-200">{aviso}</p>
        )}
      </header>

      <div role="tablist" aria-label="Seções do curso" className="-mx-1 flex gap-1 overflow-x-auto border-b border-slate-800 px-1">
        {abas.map((a) => (
          <button
            key={a.id}
            type="button"
            role="tab"
            id={`aba-curso-${a.id}`}
            aria-selected={aba === a.id}
            aria-controls={`painel-curso-${a.id}`}
            onClick={() => trocarAba(a.id)}
            className={`-mb-px whitespace-nowrap border-b-2 px-4 py-2.5 text-xs font-bold transition-colors ${
              aba === a.id ? 'border-nexus-yellow text-white' : 'border-transparent text-slate-400 hover:text-slate-200'
            }`}
          >
            {a.rotulo}
          </button>
        ))}
      </div>

      <div role="tabpanel" id={`painel-curso-${aba}`} aria-labelledby={`aba-curso-${aba}`} className="space-y-4">
        {erroVinculos && aba !== 'dados' && (
          <p role="alert" className="rounded-xl border border-red-500/30 bg-red-500/10 p-3 text-sm text-red-200">{erroVinculos}</p>
        )}

        {aba === 'dados' && (
          <>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
              <Dado label="Calendário Acadêmico">
                {curso.calendario_id ? (
                  isAdmin ? (
                    <Link to="/admin/calendarios" className="text-blue-300 hover:text-blue-200">
                      {curso.calendario_nome || 'Ver calendário'}
                    </Link>
                  ) : (
                    curso.calendario_nome || '—'
                  )
                ) : (
                  <span className="text-amber-300">Sem calendário</span>
                )}
              </Dado>
              <Dado label="Carga horária total">{curso.carga_horaria_total ?? 0} h</Dado>
              <Dado label="Aulas previstas">{curso.aulas_previstas_total ?? 0}</Dado>
              <Dado label="Semestres">{curso.semestres ?? '—'}</Dado>
              <Dado label="Disciplinas">{disciplinas.length}</Dado>
              <Dado label="Turmas">{turmas.length}</Dado>
              <Dado label="Alunos nas turmas">{turmas.reduce((soma, t) => soma + (t.total_alunos ?? 0), 0)}</Dado>
            </div>
            <section className="glass rounded-2xl border border-slate-800 bg-slate-900/80 p-5">
              <h2 className="text-xs font-bold uppercase tracking-wider text-slate-500">Descrição</h2>
              <p className="mt-2 whitespace-pre-line text-sm text-slate-300">{curso.descricao || 'Sem descrição.'}</p>
            </section>
          </>
        )}

        {aba === 'disciplinas' && (
          <div className="glass overflow-x-auto rounded-2xl border border-slate-800 bg-slate-900/80">
            <table className="w-full min-w-[640px] text-left text-sm">
              <thead className="border-b border-slate-800 text-xs uppercase text-slate-500">
                <tr>
                  <th className="p-4">Disciplina</th>
                  <th className="p-4 text-center">Semestre</th>
                  <th className="p-4 text-right">Carga horária</th>
                  <th className="p-4 text-right">Aulas previstas</th>
                  <th className="p-4">Situação</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800 text-slate-300">
                {disciplinas.map((d) => (
                  <tr key={d.id}>
                    <td className="p-4 font-semibold text-white">
                      {isAdmin ? <Link to={`/admin/disciplinas/${d.id}`} className="hover:text-nexus-yellow">{d.nome}</Link> : d.nome}
                      {d.eh_extra_grade && <span className="ml-2 text-xs font-normal text-slate-500">extra grade</span>}
                    </td>
                    <td className="p-4 text-center tabular-nums">{d.semestre ?? '—'}</td>
                    <td className="p-4 text-right tabular-nums">{d.carga_horaria ?? 0} h</td>
                    <td className="p-4 text-right tabular-nums">{d.qtd_aulas_prevista ?? 0}</td>
                    <td className="p-4">
                      {d.ativo === false
                        ? <span className="text-xs text-slate-500">Inativa (fora da carga do curso)</span>
                        : <span className="text-xs text-emerald-300">Ativa</span>}
                    </td>
                  </tr>
                ))}
                {!erroVinculos && disciplinas.length === 0 && (
                  <tr><td colSpan={5} className="p-10 text-center text-slate-500">Nenhuma disciplina vinculada ao curso.</td></tr>
                )}
              </tbody>
            </table>
          </div>
        )}

        {aba === 'turmas' && (
          <div className="glass overflow-x-auto rounded-2xl border border-slate-800 bg-slate-900/80">
            <table className="w-full min-w-[720px] text-left text-sm">
              <thead className="border-b border-slate-800 text-xs uppercase text-slate-500">
                <tr>
                  <th className="p-4">Código</th>
                  <th className="p-4">Turma</th>
                  <th className="p-4">Período</th>
                  <th className="p-4">Situação</th>
                  <th className="p-4 text-right">Alunos</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800 text-slate-300">
                {turmas.map((t) => (
                  <tr key={t.id} className="cursor-pointer hover:bg-slate-800/40" onClick={() => navigate(`${baseTurma}/${t.id}`)}>
                    <td className="p-4 font-mono text-xs text-slate-400 whitespace-nowrap">{t.codigo || '—'}</td>
                    <td className="p-4">
                      <Link to={`${baseTurma}/${t.id}`} onClick={(e) => e.stopPropagation()} className="font-semibold text-white hover:text-nexus-yellow">
                        {t.nome}
                      </Link>
                      <span className="block text-xs text-slate-500">{ROTULO_MODALIDADE[t.modalidade ?? 'presencial']}</span>
                    </td>
                    <td className="p-4 whitespace-nowrap tabular-nums">{formatarData(t.data_inicio)} – {formatarData(t.data_fim)}</td>
                    <td className="p-4"><SeloSituacao turma={t} /></td>
                    <td className="p-4 text-right tabular-nums">{t.total_alunos ?? 0}</td>
                  </tr>
                ))}
                {!erroVinculos && turmas.length === 0 && (
                  <tr><td colSpan={5} className="p-10 text-center text-slate-500">Nenhuma turma vinculada ao curso.</td></tr>
                )}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {editando && (
        <CursoFormModal
          curso={curso}
          onClose={() => setEditando(false)}
          onSaved={() => {
            setEditando(false);
            setErro('');
            setAviso('Curso atualizado com sucesso.');
            // Recarrega curso (nome do calendário, totais) e disciplinas/turmas vinculadas.
            setVersao((v) => v + 1);
          }}
        />
      )}

      {confirmandoExclusao && (
        <div className="fixed inset-0 z-50 flex items-center justify-center overflow-y-auto bg-black/70 p-4">
          <div role="dialog" aria-modal="true" aria-labelledby="excluir-curso-titulo"
            className="glass my-auto w-full max-w-md space-y-4 rounded-2xl border border-slate-700 bg-slate-900 p-6 shadow-2xl">
            <h2 id="excluir-curso-titulo" className="flex items-center gap-2 text-lg font-bold text-white">
              <Trash2 className="h-5 w-5 text-red-400" /> Excluir curso
            </h2>
            <p className="text-sm text-slate-400">
              Excluir <strong className="text-white">{curso.nome}</strong>? Só é possível sem disciplinas, turmas,
              matrículas EAD ou certificados vinculados.
            </p>
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setConfirmandoExclusao(false)} className="rounded-xl border border-slate-700 px-4 py-2 text-sm text-slate-300">Voltar</button>
              <button type="button" onClick={() => void excluir()} disabled={excluindo}
                className="flex items-center gap-2 rounded-xl bg-red-600 px-4 py-2 text-sm font-semibold text-on-accent hover:bg-red-500 disabled:opacity-60">
                {excluindo && <Loader2 size={14} className="animate-spin" />} Excluir
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
