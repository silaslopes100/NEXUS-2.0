import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { EyeOff, FolderOpen, Loader2, Pencil, Plus, Trash2 } from 'lucide-react';
import { apiErrorMessage, professoresApi } from '@/features/professores/api';
import { ConteudoMaterialForm } from '@/features/professores/components/ConteudoMaterialForm';
import { PresencaVinculo } from '@/features/presencas/api';
import { formatarData } from '@/features/turmas/api';
import { ProfessorMaterialResumo } from '@/types/professor';
import { MaterialItem } from './AulaComponentes';

const campo =
  'w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2.5 text-sm text-white outline-none focus:border-emerald-400';

const nomeVinculo = (v: PresencaVinculo) => `${v.disciplina_nome || 'Disciplina'} — ${v.turma_nome || 'Turma'}`;

/**
 * Materiais avulsos da turma (sem aula): apostilas, listas, links que o professor quer deixar
 * disponíveis para os alunos em "Materiais de Sala de Aula". Os materiais das atas ficam em cada aula.
 */
export const MateriaisTurmaPanel: React.FC<{ vinculos: PresencaVinculo[]; vinculoInicial?: string }> = ({
  vinculos,
  vinculoInicial,
}) => {
  const [vinculoId, setVinculoId] = useState(vinculoInicial || vinculos[0]?.id || '');
  const [materiais, setMateriais] = useState<ProfessorMaterialResumo[]>([]);
  const [carregando, setCarregando] = useState(false);
  const [erro, setErro] = useState('');
  const [form, setForm] = useState<{ item?: ProfessorMaterialResumo } | null>(null);
  const [excluindo, setExcluindo] = useState<string | null>(null);

  useEffect(() => {
    if (vinculoInicial) setVinculoId(vinculoInicial);
  }, [vinculoInicial]);
  useEffect(() => {
    if (!vinculoId && vinculos[0]) setVinculoId(vinculos[0].id);
  }, [vinculos, vinculoId]);

  const carregar = useCallback(async () => {
    setCarregando(true);
    setErro('');
    try {
      const { items } = await professoresApi.meusConteudos();
      setMateriais(items.flatMap((d) => d.materiais).filter((m) => !m.aula_id));
    } catch (error) {
      setErro(apiErrorMessage(error, 'Não foi possível carregar os materiais da turma.'));
    } finally {
      setCarregando(false);
    }
  }, []);

  useEffect(() => {
    void carregar();
  }, [carregar]);

  const daTurma = useMemo(() => materiais.filter((m) => m.professor_disciplina_id === vinculoId), [materiais, vinculoId]);

  // Turma e Disciplina em selects separados; o par define o vínculo (professor_disciplina_id).
  const vinculoAtual = vinculos.find((v) => v.id === vinculoId);
  const turmaId = vinculoAtual?.turma_id ?? '';
  const turmas = useMemo(() => {
    const mapa = new Map<string, string>();
    vinculos.forEach((v) => !mapa.has(v.turma_id) && mapa.set(v.turma_id, v.turma_nome || 'Turma'));
    return Array.from(mapa, ([id, nome]) => ({ id, nome })).sort((a, b) => a.nome.localeCompare(b.nome, 'pt-BR'));
  }, [vinculos]);
  const disciplinasDaTurma = useMemo(
    () =>
      vinculos
        .filter((v) => v.turma_id === turmaId)
        .sort((a, b) => (a.disciplina_nome || '').localeCompare(b.disciplina_nome || '', 'pt-BR')),
    [vinculos, turmaId],
  );
  const trocarTurma = (novaTurma: string) => {
    const primeira = vinculos
      .filter((v) => v.turma_id === novaTurma)
      .sort((a, b) => (a.disciplina_nome || '').localeCompare(b.disciplina_nome || '', 'pt-BR'))[0];
    setVinculoId(primeira?.id ?? '');
  };

  const excluir = async (m: ProfessorMaterialResumo) => {
    if (!window.confirm(`Excluir "${m.descricao || m.arquivo_nome || 'material'}"? Os alunos deixam de ver.`)) return;
    setExcluindo(m.id);
    try {
      await professoresApi.excluirMaterial(m.id);
      await carregar();
    } catch (error) {
      setErro(apiErrorMessage(error, 'Não foi possível excluir o material.'));
    } finally {
      setExcluindo(null);
    }
  };

  if (vinculos.length === 0) return null;

  return (
    <section className="glass rounded-2xl border border-slate-800 bg-slate-900/80 p-5 shadow-md">
      <div className="mb-4 flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <h2 className="flex items-center gap-2 text-base font-bold text-white">
            <FolderOpen className="h-5 w-5 text-emerald-300" /> Materiais para a turma
          </h2>
          <p className="mt-0.5 text-xs text-slate-400">
            Apostilas, listas e links que não pertencem a uma aula específica. Visíveis apenas para os alunos da turma
            selecionada, em &quot;Materiais de Sala de Aula&quot;, junto com os materiais anexados às atas.
          </p>
        </div>
        <button
          type="button"
          onClick={() => setForm({})}
          disabled={!vinculoAtual}
          className="inline-flex shrink-0 items-center gap-2 self-start rounded-xl border border-emerald-500/40 bg-emerald-500/10 px-4 py-2 text-sm font-semibold text-emerald-200 hover:bg-emerald-500/20 disabled:opacity-50"
        >
          <Plus className="h-4 w-4" /> Publicar material para a turma
        </button>
      </div>

      <div className="mb-3 grid gap-3 sm:grid-cols-2">
        <label className="flex flex-col gap-1 text-xs text-slate-400">
          Turma
          <select value={turmaId} onChange={(e) => trocarTurma(e.target.value)} className={campo}>
            {!turmaId && <option value="">Selecione a turma</option>}
            {turmas.map((t) => (
              <option key={t.id} value={t.id}>{t.nome}</option>
            ))}
          </select>
        </label>
        <label className="flex flex-col gap-1 text-xs text-slate-400">
          Disciplina
          <select value={vinculoId} onChange={(e) => setVinculoId(e.target.value)} disabled={!turmaId} className={`${campo} disabled:opacity-50`}>
            {!vinculoId && <option value="">Selecione a disciplina</option>}
            {disciplinasDaTurma.map((v) => (
              <option key={v.id} value={v.id}>{v.disciplina_nome || 'Disciplina'}</option>
            ))}
          </select>
        </label>
      </div>

      {erro && <p role="alert" className="mb-3 rounded-lg border border-red-500/30 bg-red-500/10 p-3 text-sm text-red-200">{erro}</p>}

      {carregando ? (
        <p className="flex items-center gap-2 py-4 text-sm text-slate-400"><Loader2 className="h-4 w-4 animate-spin" /> Carregando...</p>
      ) : daTurma.length === 0 ? (
        <p className="rounded-xl border border-dashed border-slate-800 p-4 text-center text-sm text-slate-500">
          {vinculoAtual
            ? `Nenhum material avulso publicado para ${nomeVinculo(vinculoAtual)}.`
            : 'Selecione a turma e a disciplina.'}
        </p>
      ) : (
        <ul className="space-y-2">
          {daTurma.map((m) => (
            <MaterialItem
              key={m.id}
              material={m}
              onErro={setErro}
              acoes={
                <>
                  {m.data_aula && <span className="hidden text-xs text-slate-500 sm:inline">{formatarData(m.data_aula)}</span>}
                  {m.expira_em && <span className="hidden text-xs text-slate-500 sm:inline">até {formatarData(m.expira_em)}</span>}
                  {m.visivel_aluno === false && <EyeOff className="h-4 w-4 text-slate-500" aria-label="Oculto para alunos" />}
                  <button type="button" onClick={() => setForm({ item: m })} aria-label={`Editar ${m.descricao || 'material'}`} className="text-slate-400 hover:text-white">
                    <Pencil className="h-4 w-4" />
                  </button>
                  <button type="button" onClick={() => void excluir(m)} disabled={excluindo === m.id} aria-label={`Excluir ${m.descricao || 'material'}`} className="text-red-300 hover:text-red-200 disabled:opacity-50">
                    {excluindo === m.id ? <Loader2 className="h-4 w-4 animate-spin" /> : <Trash2 className="h-4 w-4" />}
                  </button>
                </>
              }
            />
          ))}
        </ul>
      )}

      {form && (
        <ConteudoMaterialForm
          context={{ kind: 'material', vinculoId: form.item?.professor_disciplina_id || vinculoId, item: form.item }}
          onCancel={() => setForm(null)}
          onSaved={async () => {
            setForm(null);
            await carregar();
          }}
        />
      )}
    </section>
  );
};
