import React, { useEffect, useState } from 'react';
import {
  AlertTriangle, ArrowLeftRight, Award, BarChart3, BookOpen, Building2, CalendarDays, ClipboardCheck,
  Clock, CreditCard, GraduationCap, KeyRound, MapPin, Shield, Users as UsersIcon, Wallet,
} from 'lucide-react';
import { adminApi } from '@/features/admin/api';
import { PERMISSOES_LABELS } from '@/features/admin/components/UsuarioFormModal';
import { polosEscolasApi } from '@/features/polos_escolas/api';
import { tipoLabel, TipoTransferencia } from '@/features/transferencias/api';
<<<<<<< HEAD
import { EscolaExtra, ResumoMetricasUsuario, UsuarioFicha } from '@/types/admin';
=======
import { EscolaExtra, PapelUsuario, ResumoMetricasUsuario, UsuarioFicha } from '@/types/admin';
>>>>>>> 97711bcc462b9e0555865c4212ec66354f2d7cc8
import { EscolasExtrasPicker } from '@/features/admin/components/EscolasExtrasPicker';
import { Campo, DadoItem, MetricaCard, SecaoEditavel } from './SecaoEditavel';
import { MODALIDADE, fmtBRL, fmtNum, formatarData, inputCls, ouNull, rotuloStatus, statusBadge, vazio } from './fichaUtils';

type Opcao = { id: string; nome: string };

/** Polos (uma vez) e escolas do polo escolhido, para os selects das seções. */
function usePolosEscolas(ativo: boolean, poloId: string) {
  const [polos, setPolos] = useState<Opcao[]>([]);
  const [escolas, setEscolas] = useState<Opcao[]>([]);
  useEffect(() => {
    if (!ativo || polos.length) return;
    polosEscolasApi.listarPolos({ limit: 200 }).then((r) => setPolos(r?.items ?? [])).catch(() => setPolos([]));
  }, [ativo, polos.length]);
  useEffect(() => {
    if (!ativo || !poloId) {
      setEscolas([]);
      return;
    }
    let vivo = true;
    polosEscolasApi.listarEscolasDoPolo(poloId)
      .then((r) => vivo && setEscolas(r?.items ?? []))
      .catch(() => vivo && setEscolas([]));
    return () => {
      vivo = false;
    };
  }, [ativo, poloId]);
  return { polos, escolas };
}

<<<<<<< HEAD
const SelectsUnidade: React.FC<{
  poloId: string; escolaId: string; onChange: (polo: string, escola: string) => void; ativo: boolean;
}> = ({ poloId, escolaId, onChange, ativo }) => {
=======
export const SelectsUnidade: React.FC<{
  poloId: string; escolaId: string; onChange: (polo: string, escola: string) => void; ativo: boolean;
  semEscola?: boolean;
}> = ({ poloId, escolaId, onChange, ativo, semEscola }) => {
>>>>>>> 97711bcc462b9e0555865c4212ec66354f2d7cc8
  const { polos, escolas } = usePolosEscolas(ativo, poloId);
  return (
    <>
      <Campo label="Polo">
        <select className={inputCls} value={poloId} onChange={(e) => onChange(e.target.value, '')}>
          <option value="">Sem polo</option>
          {polos.map((p) => <option key={p.id} value={p.id}>{p.nome}</option>)}
        </select>
      </Campo>
<<<<<<< HEAD
      <Campo label="Escola">
=======
      {!semEscola && <Campo label="Escola">
>>>>>>> 97711bcc462b9e0555865c4212ec66354f2d7cc8
        <select className={inputCls} value={escolaId} disabled={!poloId} onChange={(e) => onChange(poloId, e.target.value)}>
          <option value="">Sem escola</option>
          {escolas.map((e) => <option key={e.id} value={e.id}>{e.nome}</option>)}
        </select>
<<<<<<< HEAD
      </Campo>
=======
      </Campo>}
>>>>>>> 97711bcc462b9e0555865c4212ec66354f2d7cc8
    </>
  );
};

// ---------- Acesso & permissões ----------

const SecaoAcesso: React.FC<{ ficha: UsuarioFicha; aoSalvar: (m: string) => void }> = ({ ficha, aoSalvar }) => {
  const [editando, setEditando] = useState(false);
  const [f, setF] = useState({
    perfil_nome: '', polo_id: '', escola_id: '', permissoes: [] as string[], escolas_extras: [] as EscolaExtra[],
  });
  const ehPolo = (perfil: string) => perfil === 'polo' || perfil === 'coordenador_polo';
  const [perfis, setPerfis] = useState<string[]>([]);
  const [chaves, setChaves] = useState<string[]>(Object.keys(PERMISSOES_LABELS));

  useEffect(() => {
    if (!editando || perfis.length) return;
    adminApi.listPerfis().then((r) => setPerfis(r.map((p) => p.nome))).catch(() => setPerfis([]));
    adminApi.listPermissoes().then((r) => r.length && setChaves(r.map((p) => p.chave).sort())).catch(() => undefined);
  }, [editando, perfis.length]);

  const alternar = (chave: string) =>
    setF((a) => ({
      ...a,
      permissoes: a.permissoes.includes(chave) ? a.permissoes.filter((p) => p !== chave) : [...a.permissoes, chave],
    }));

  return (
    <SecaoEditavel
      titulo="Acesso & permissões"
      icone={<KeyRound className="w-4 h-4" />}
      aoEditar={() => {
        setF({
          perfil_nome: ficha.perfil_nome || '', polo_id: ficha.polo_id || '', escola_id: ficha.escola_id || '',
          permissoes: [...(ficha.permissoes || [])], escolas_extras: [...(ficha.escolas_extras || [])],
        });
        setEditando(true);
      }}
      aoSalvar={async () => {
        await adminApi.salvarSecaoFicha(ficha.id, 'acesso', {
          perfil_nome: f.perfil_nome, polo_id: ouNull(f.polo_id), escola_id: ouNull(f.escola_id),
          permissoes: f.permissoes,
          escolas_extras: ehPolo(f.perfil_nome) ? f.escolas_extras.map((e) => e.id) : [],
        });
        setEditando(false);
        aoSalvar('Acesso e permissões atualizados.');
      }}
      leitura={
        <div className="space-y-3">
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <DadoItem icon={<Shield className="w-3 h-3" />} label="Perfil" value={<span className="capitalize">{vazio(ficha.perfil_nome)}</span>} />
            <DadoItem icon={<MapPin className="w-3 h-3" />} label="Polo" value={vazio(ficha.polo_nome)} />
            <DadoItem icon={<Building2 className="w-3 h-3" />} label="Escola" value={vazio(ficha.escola_nome)} />
          </div>
          {(ficha.escolas_extras || []).length > 0 && (
            <div>
              <p className="text-[11px] font-semibold text-slate-400 mb-1">Também acessa como Escola</p>
              <EscolasExtrasPicker value={ficha.escolas_extras || []} onChange={() => undefined} disabled />
            </div>
          )}
          <div className="flex flex-wrap gap-1.5">
            {(ficha.permissoes || []).length === 0 && <span className="text-xs text-slate-500">Sem permissões extras.</span>}
            {(ficha.permissoes || []).map((p) => (
              <span key={p} className="px-2 py-0.5 rounded-full text-[11px] bg-slate-800 border border-slate-700 text-slate-300">
                {PERMISSOES_LABELS[p]?.label ?? p}
              </span>
            ))}
          </div>
          <p className="text-[11px] text-slate-500">
            Para inativar ou bloquear o acesso, use o botão “Inativar” no topo da ficha.
          </p>
        </div>
      }
      edicao={
        <div className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <Campo label="Perfil" obrigatorio>
              <select className={inputCls} value={f.perfil_nome} onChange={(e) => setF({ ...f, perfil_nome: e.target.value })}>
                {!perfis.includes(f.perfil_nome) && f.perfil_nome && <option value={f.perfil_nome}>{f.perfil_nome}</option>}
                {perfis.map((p) => <option key={p} value={p} className="capitalize">{p}</option>)}
              </select>
            </Campo>
            <SelectsUnidade ativo={editando} poloId={f.polo_id} escolaId={f.escola_id}
              onChange={(polo_id, escola_id) => setF({ ...f, polo_id, escola_id })} />
          </div>
          {ehPolo(f.perfil_nome) && (
            <div className="space-y-1">
              <p className="text-xs font-semibold text-slate-300">Também acessa como Escola</p>
              <EscolasExtrasPicker value={f.escolas_extras} onChange={(escolas_extras) => setF({ ...f, escolas_extras })} />
            </div>
          )}
          <fieldset>
            <legend className="text-xs font-semibold text-slate-300 mb-2">Permissões</legend>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2">
              {chaves.map((chave) => (
                <label key={chave} className="flex items-start gap-2 p-2 rounded-lg bg-slate-950/60 border border-slate-800 cursor-pointer">
                  <input type="checkbox" className="mt-0.5 accent-yellow-400" checked={f.permissoes.includes(chave)} onChange={() => alternar(chave)} />
                  <span>
                    <span className="block text-xs font-semibold text-white">{PERMISSOES_LABELS[chave]?.label ?? chave}</span>
                    {PERMISSOES_LABELS[chave]?.desc && <span className="block text-[11px] text-slate-500">{PERMISSOES_LABELS[chave].desc}</span>}
                  </span>
                </label>
              ))}
            </div>
          </fieldset>
        </div>
      }
    />
  );
};

<<<<<<< HEAD
=======
// ---------- Papéis (multiperfil) ----------

const PAPEIS_ADICIONAIS = ['admin', 'polo', 'escola'] as const;
const PAPEIS_EXCLUSIVOS = ['aluno', 'financeiro', 'logistica'];
type RascunhoPapel = { perfil_nome: string; polo_id: string; escola_id: string };

const rotuloPapel = (p: PapelUsuario) =>
  [p.perfil_nome, p.escola_nome || p.polo_nome].filter(Boolean).join(' · ');

const SecaoPapeis: React.FC<{ ficha: UsuarioFicha; aoSalvar: (m: string) => void }> = ({ ficha, aoSalvar }) => {
  const [papeis, setPapeis] = useState<PapelUsuario[] | null>(null);
  const [rascunho, setRascunho] = useState<RascunhoPapel[]>([]);
  const [editando, setEditando] = useState(false);
  const [erro, setErro] = useState(false);
  const exclusivo = PAPEIS_EXCLUSIVOS.includes(ficha.perfil_nome || '');

  useEffect(() => {
    let vivo = true;
    adminApi.listarPapeis(ficha.id).then((p) => vivo && setPapeis(p)).catch(() => vivo && setErro(true));
    return () => {
      vivo = false;
    };
  }, [ficha.id, ficha.atualizado_em]);

  if (erro) return null; // sem a API de papéis (migração 054 pendente) a seção some
  const atual = (papeis ?? []).filter((p) => !p.principal);

  const mudar = (i: number, parte: Partial<RascunhoPapel>) =>
    setRascunho((r) => r.map((x, j) => (j === i ? { ...x, ...parte } : x)));

  return (
    <SecaoEditavel
      titulo="Papéis adicionais"
      icone={<Shield className="w-4 h-4" />}
      aoEditar={exclusivo ? undefined : () => {
        setRascunho((papeis ?? []).filter((p) => p.origem === 'manual').map((p) => ({
          perfil_nome: p.perfil_nome, polo_id: p.polo_id || '', escola_id: p.escola_id || '',
        })));
        setEditando(true);
      }}
      aoSalvar={exclusivo ? undefined : async () => {
        const novos = await adminApi.salvarPapeis(ficha.id, rascunho.map((r) => ({
          perfil_nome: r.perfil_nome,
          polo_id: r.perfil_nome === 'polo' ? ouNull(r.polo_id) : null,
          escola_id: r.perfil_nome === 'escola' ? ouNull(r.escola_id) : null,
        })));
        setPapeis(novos);
        setEditando(false);
        aoSalvar('Papéis atualizados.');
      }}
      leitura={
        <div className="space-y-2">
          {papeis === null ? <span className="text-xs text-slate-500">Carregando…</span> : atual.length === 0 ? (
            <span className="text-xs text-slate-500">Nenhum papel além do perfil principal.</span>
          ) : (
            <div className="flex flex-wrap gap-1.5">
              {atual.map((p, i) => (
                <span key={i} className="px-2 py-0.5 rounded-full text-[11px] bg-slate-800 border border-slate-700 text-slate-300 capitalize">
                  {rotuloPapel(p)}{p.origem === 'legado' && <span className="normal-case text-slate-500"> (automático)</span>}
                </span>
              ))}
            </div>
          )}
          <p className="text-[11px] text-slate-500">
            {exclusivo
              ? `O perfil ${ficha.perfil_nome} não pode ser combinado com outros papéis.`
              : 'Professor vem do Corpo Docente e escolas extras do polo vêm de “Acesso & permissões”; aqui entram administrador, polo e escola adicionais. A pessoa alterna entre os papéis no menu lateral.'}
          </p>
        </div>
      }
      edicao={
        <div className="space-y-3">
          {rascunho.map((r, i) => (
            <div key={i} className="grid grid-cols-1 sm:grid-cols-[1fr_1fr_1fr_auto] gap-3 items-end">
              <Campo label="Papel">
                <select className={inputCls} value={r.perfil_nome}
                  onChange={(e) => mudar(i, { perfil_nome: e.target.value, polo_id: '', escola_id: '' })}>
                  {PAPEIS_ADICIONAIS.map((p) => <option key={p} value={p} className="capitalize">{p}</option>)}
                </select>
              </Campo>
              {r.perfil_nome === 'admin' ? <div className="sm:col-span-2" /> : (
                <SelectsUnidade ativo={editando} poloId={r.polo_id} escolaId={r.escola_id}
                  semEscola={r.perfil_nome === 'polo'}
                  onChange={(polo_id, escola_id) => mudar(i, { polo_id, escola_id })} />
              )}
              {r.perfil_nome === 'polo' && <div />}
              <button type="button" onClick={() => setRascunho((x) => x.filter((_, j) => j !== i))}
                className="px-3 py-2 text-xs text-red-300 hover:text-red-200">Remover</button>
            </div>
          ))}
          <button type="button" onClick={() => setRascunho((x) => [...x, { perfil_nome: 'escola', polo_id: '', escola_id: '' }])}
            className="px-3 py-1.5 bg-slate-800 hover:bg-slate-700 text-slate-200 font-semibold text-xs rounded-lg">
            Adicionar papel
          </button>
        </div>
      }
    />
  );
};

>>>>>>> 97711bcc462b9e0555865c4212ec66354f2d7cc8
// ---------- Vínculo de aluno ----------

const SecaoAluno: React.FC<{
  ficha: UsuarioFicha; resumo: ResumoMetricasUsuario | null; aoSalvar: (m: string) => void;
  aoSolicitarTransferencia: () => void;
}> = ({ ficha, resumo, aoSalvar, aoSolicitarTransferencia }) => {
  const aluno = ficha.aluno!;
  const m = resumo?.aluno;
  const [f, setF] = useState({ numero_matricula: '', data_nascimento: '' });
  const pendente = aluno.transferencia_pendente;
  const freq = m?.frequencia_pct;
  return (
    <SecaoEditavel
      titulo="Vínculo de aluno"
      icone={<GraduationCap className="w-4 h-4" />}
      aoEditar={() => setF({
        numero_matricula: aluno.numero_matricula || '',
        data_nascimento: aluno.data_nascimento || ficha.dados.data_nascimento || '',
      })}
      aoSalvar={async () => {
        await adminApi.salvarSecaoFicha(ficha.id, 'vinculo-aluno', {
          numero_matricula: f.numero_matricula.trim(), data_nascimento: ouNull(f.data_nascimento),
        });
        aoSalvar('Vínculo de aluno atualizado.');
      }}
      acoesExtras={
        !pendente && aluno.status === 'ativo' ? (
          <button
            type="button"
            onClick={aoSolicitarTransferencia}
            className="px-3 py-1.5 bg-slate-800 hover:bg-slate-700 text-slate-200 font-semibold text-xs rounded-lg flex items-center gap-1.5"
          >
            <ArrowLeftRight className="w-3.5 h-3.5" /> Solicitar transferência
          </button>
        ) : null
      }
      aviso={
        pendente ? (
          <p role="status" className="mb-4 flex items-start gap-2 text-xs text-amber-200 bg-amber-500/10 border border-amber-500/30 rounded-xl p-3">
            <ArrowLeftRight className="w-4 h-4 shrink-0" />
            <span>
              Transferência pendente: <strong>{tipoLabel[pendente.tipo as TipoTransferencia] ?? pendente.tipo}</strong>
              {pendente.escola_destino_nome || pendente.polo_destino_nome
                ? ` para ${[pendente.polo_destino_nome, pendente.escola_destino_nome].filter(Boolean).join(' · ')}`
                : ''}
              {pendente.criado_em ? `, aberta em ${formatarData(pendente.criado_em)}` : ''}. Aguardando análise em Transferências.
            </span>
          </p>
        ) : null
      }
      leitura={
        <div className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            <DadoItem icon={<CreditCard className="w-3 h-3" />} label="Nº de matrícula" value={vazio(aluno.numero_matricula)} />
            <DadoItem icon={<BookOpen className="w-3 h-3" />} label="Modalidade" value={aluno.modalidade ? MODALIDADE[aluno.modalidade] ?? aluno.modalidade : '—'} />
            <DadoItem label="Situação" value={
              <span className={`px-2 py-0.5 rounded-full text-[11px] border ${statusBadge(aluno.status)}`}>{rotuloStatus(aluno.status)}</span>
            } />
            <DadoItem icon={<CalendarDays className="w-3 h-3" />} label="Nascimento" value={formatarData(aluno.data_nascimento)} />
            <DadoItem icon={<MapPin className="w-3 h-3" />} label="Polo" value={vazio(aluno.polo_nome)} />
            <DadoItem icon={<Building2 className="w-3 h-3" />} label="Escola" value={vazio(aluno.escola_nome)} />
          </div>
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
            <MetricaCard icon={<UsersIcon className="w-4 h-4" />} label="Turmas" value={m ? m.turmas_total : '—'} />
            <MetricaCard
              icon={<BarChart3 className="w-4 h-4" />}
              label={m?.media_notas != null ? `Média de notas (${m.total_notas} avaliações)` : 'Média de notas'}
              value={m?.media_notas != null ? fmtNum(m.media_notas, 1) : '—'}
              accent="text-blue-400"
            />
            <MetricaCard
              icon={<ClipboardCheck className="w-4 h-4" />}
              label={`Frequência (RN07${m?.frequencia_minima_pct != null ? `, mínimo ${fmtNum(m.frequencia_minima_pct)}%` : ''})`}
              value={freq != null ? `${fmtNum(freq, 1)}%` : '—'}
              accent="text-emerald-400"
              selo={m?.frequencia_em_risco ? (
                <span className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded-full text-[10px] font-bold bg-red-500/15 border border-red-500/30 text-red-300">
                  <AlertTriangle className="w-3 h-3" aria-hidden /> Em risco
                </span>
              ) : null}
            />
            <MetricaCard icon={<Award className="w-4 h-4" />} label="Certificados" value={m ? m.certificados_total : '—'} accent="text-amber-400" />
          </div>
        </div>
      }
      edicao={
        <div className="space-y-3">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <Campo label="Nº de matrícula" obrigatorio>
              <input className={inputCls} required maxLength={50} value={f.numero_matricula}
                onChange={(e) => setF({ ...f, numero_matricula: e.target.value })} />
            </Campo>
            <Campo label="Data de nascimento">
              <input type="date" className={inputCls} max={new Date().toISOString().slice(0, 10)} value={f.data_nascimento}
                onChange={(e) => setF({ ...f, data_nascimento: e.target.value })} />
            </Campo>
          </div>
          <p className="text-[11px] text-slate-500">
            Polo, escola e modalidade mudam pelo fluxo de transferência (botão “Solicitar transferência”).
          </p>
        </div>
      }
    />
  );
};

// ---------- Vínculo de professor ----------

const SecaoProfessor: React.FC<{ ficha: UsuarioFicha; resumo: ResumoMetricasUsuario | null; aoSalvar: (m: string) => void }> = ({
  ficha, resumo, aoSalvar,
}) => {
  const prof = ficha.professor!;
  const m = resumo?.professor;
  const [editando, setEditando] = useState(false);
  const [f, setF] = useState({
    polo_id: '', escola_id: '', valor_hora_aula: '', chave_pix: '',
    status: 'ativo' as 'ativo' | 'inativo', tipo: 'polo' as 'polo' | 'ead',
  });
  return (
    <SecaoEditavel
      titulo="Vínculo de professor"
      icone={<BookOpen className="w-4 h-4" />}
      aoEditar={() => {
        setF({
          polo_id: prof.polo_id || '', escola_id: prof.escola_id || '',
          valor_hora_aula: prof.valor_hora_aula != null ? String(prof.valor_hora_aula) : '',
          chave_pix: prof.chave_pix || '', status: prof.status === 'inativo' ? 'inativo' : 'ativo',
          tipo: prof.tipo === 'ead' ? 'ead' : 'polo',
        });
        setEditando(true);
      }}
      aoSalvar={async () => {
        const valor = f.valor_hora_aula.replace(',', '.').trim();
        await adminApi.salvarSecaoFicha(ficha.id, 'vinculo-professor', {
          polo_id: ouNull(f.polo_id), escola_id: ouNull(f.escola_id),
          valor_hora_aula: valor ? Number(valor) : null, chave_pix: ouNull(f.chave_pix), status: f.status,
          tipo: f.tipo,
        });
        setEditando(false);
        aoSalvar('Vínculo de professor atualizado.');
      }}
      leitura={
        <div className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
            <DadoItem icon={<MapPin className="w-3 h-3" />} label="Polo" value={vazio(prof.polo_nome)} />
            <DadoItem icon={<Building2 className="w-3 h-3" />} label="Escola" value={vazio(prof.escola_nome)} />
            <DadoItem icon={<Wallet className="w-3 h-3" />} label="Hora-aula" value={fmtBRL(prof.valor_hora_aula)} />
            <DadoItem label="Chave PIX" value={vazio(prof.chave_pix)} />
            <DadoItem label="Tipo" value={prof.tipo === 'ead' ? 'EAD (edita o AVA)' : 'Polo (presencial)'} />
            <DadoItem label="Situação" value={
              <span className={`px-2 py-0.5 rounded-full text-[11px] border ${statusBadge(prof.status)}`}>{rotuloStatus(prof.status)}</span>
            } />
          </div>
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
            <MetricaCard icon={<UsersIcon className="w-4 h-4" />} label="Turmas" value={m ? m.turmas_total : '—'} />
            <MetricaCard icon={<BookOpen className="w-4 h-4" />} label="Disciplinas" value={m ? m.disciplinas_total : '—'} accent="text-blue-400" />
            <MetricaCard icon={<ClipboardCheck className="w-4 h-4" />} label="Aulas registradas" value={m ? m.aulas_registradas : '—'} accent="text-emerald-400" />
            <MetricaCard
              icon={<Clock className="w-4 h-4" />}
              label="Horas ministradas / previstas"
              value={m ? `${fmtNum(m.horas_ministradas, 1)}h / ${fmtNum(m.horas_previstas, 1)}h` : '—'}
              accent="text-amber-400"
            />
          </div>
          <div>
            <h3 className="text-xs font-bold text-slate-300 mb-2">Turmas e disciplinas vinculadas</h3>
            {prof.vinculos.length === 0 ? (
              <p className="text-xs text-slate-500">Nenhuma disciplina vinculada em Turmas.</p>
            ) : (
              <div className="overflow-x-auto rounded-xl border border-slate-800">
                <table className="w-full text-xs">
                  <thead className="bg-slate-950/80 text-slate-400 text-left">
                    <tr>
                      <th className="px-3 py-2 font-semibold">Turma</th>
                      <th className="px-3 py-2 font-semibold">Disciplina</th>
                      <th className="px-3 py-2 font-semibold text-right">Carga</th>
                      <th className="px-3 py-2 font-semibold text-right">Aulas (ministradas/previstas)</th>
                      <th className="px-3 py-2 font-semibold text-right">Horas ministradas</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800">
                    {prof.vinculos.map((v) => (
                      <tr key={v.professor_disciplina_id} className={v.ativo ? '' : 'opacity-60'}>
                        <td className="px-3 py-2 text-slate-200">{vazio(v.turma_nome)}</td>
                        <td className="px-3 py-2 text-white font-semibold">{vazio(v.disciplina_nome)}</td>
                        <td className="px-3 py-2 text-right text-slate-300 tabular-nums">{v.carga_horaria != null ? `${fmtNum(v.carga_horaria)}h` : '—'}</td>
                        <td className="px-3 py-2 text-right text-slate-300 tabular-nums">{v.aulas_ministradas}/{v.aulas_previstas ?? '—'}</td>
                        <td className="px-3 py-2 text-right text-slate-300 tabular-nums">{fmtNum(v.horas_ministradas, 1)}h</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      }
      edicao={
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
          <SelectsUnidade ativo={editando} poloId={f.polo_id} escolaId={f.escola_id}
            onChange={(polo_id, escola_id) => setF({ ...f, polo_id, escola_id })} />
          <Campo label="Valor da hora-aula (R$)">
            <input className={inputCls} inputMode="decimal" placeholder="0,00" value={f.valor_hora_aula}
              onChange={(e) => setF({ ...f, valor_hora_aula: e.target.value.replace(/[^\d.,]/g, '') })} />
          </Campo>
          <Campo label="Chave PIX">
            <input className={inputCls} maxLength={255} value={f.chave_pix} onChange={(e) => setF({ ...f, chave_pix: e.target.value })} />
          </Campo>
          <Campo label="Tipo de professor">
            <select className={inputCls} value={f.tipo} onChange={(e) => setF({ ...f, tipo: e.target.value as 'polo' | 'ead' })}>
              <option value="polo">Polo (presencial)</option>
              <option value="ead">EAD (edita o AVA)</option>
            </select>
          </Campo>
          <Campo label="Situação no Corpo Docente">
            <select className={inputCls} value={f.status} onChange={(e) => setF({ ...f, status: e.target.value as 'ativo' | 'inativo' })}>
              <option value="ativo">Ativo</option>
              <option value="inativo">Inativo</option>
            </select>
          </Campo>
        </div>
      }
    />
  );
};

// ---------- Resumo da unidade (perfis polo/escola) ----------

const SecaoUnidade: React.FC<{ ficha: UsuarioFicha; resumo: ResumoMetricasUsuario }> = ({ ficha, resumo }) => {
  const u = resumo.unidade!;
  return (
    <SecaoEditavel
      titulo={`Unidade gerida (${ficha.escola_nome || ficha.polo_nome || '—'})`}
      icone={<UsersIcon className="w-4 h-4" />}
      leitura={
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3">
          <MetricaCard icon={<Building2 className="w-4 h-4" />} label="Escolas" value={u.escolas} />
          <MetricaCard icon={<UsersIcon className="w-4 h-4" />} label="Alunos ativos" value={u.alunos} accent="text-blue-400" />
          <MetricaCard icon={<BookOpen className="w-4 h-4" />} label="Professores" value={u.professores} accent="text-emerald-400" />
          <MetricaCard icon={<ClipboardCheck className="w-4 h-4" />} label="Aulas" value={u.aulas} accent="text-amber-400" />
          <MetricaCard icon={<GraduationCap className="w-4 h-4" />} label="Turmas" value={u.turmas} accent="text-purple-400" />
        </div>
      }
    />
  );
};

export const SecoesVinculo: React.FC<{
  ficha: UsuarioFicha;
  resumo: ResumoMetricasUsuario | null;
  aoSalvar: (m: string) => void;
  aoSolicitarTransferencia: () => void;
}> = ({ ficha, resumo, aoSalvar, aoSolicitarTransferencia }) => (
  <>
    <SecaoAcesso ficha={ficha} aoSalvar={aoSalvar} />
<<<<<<< HEAD
=======
    <SecaoPapeis ficha={ficha} aoSalvar={aoSalvar} />
>>>>>>> 97711bcc462b9e0555865c4212ec66354f2d7cc8
    {ficha.aluno && (
      <SecaoAluno ficha={ficha} resumo={resumo} aoSalvar={aoSalvar} aoSolicitarTransferencia={aoSolicitarTransferencia} />
    )}
    {ficha.professor && <SecaoProfessor ficha={ficha} resumo={resumo} aoSalvar={aoSalvar} />}
    {resumo?.unidade && <SecaoUnidade ficha={ficha} resumo={resumo} />}
  </>
);
