import React, { useEffect, useMemo, useState } from 'react';
import { BookOpen, Download, ExternalLink, FileText, FolderOpen, Loader2, Search } from 'lucide-react';
import { Banner, Carregando, Erro, Secao, Vazio } from '@/components/dashboard/DashboardUI';
import { alunosGestaoApi, MaterialSalaAula } from '@/features/alunos/api';
import { baixarArquivo } from '@/lib/download';
import { fmtData } from '@/pages/dashboard/admin/formato';

const tamanho = (bytes: number | null) => {
  if (!bytes) return null;
  return bytes >= 1024 * 1024 ? `${(bytes / 1024 / 1024).toFixed(1)} MB` : `${Math.max(1, Math.round(bytes / 1024))} KB`;
};

const mensagemErro = (e: unknown) =>
  (e as { response?: { data?: { detail?: string } } })?.response?.data?.detail || 'Não foi possível carregar os materiais.';

/**
 * Materiais de Sala de Aula (aluno presencial): o que os professores publicaram para as turmas do aluno,
 * anexado às atas do Diário de Aulas ou publicado avulso para a turma. Aluno EAD usa o AVA.
 */
export const MateriaisSalaAulaPage: React.FC = () => {
  const [materiais, setMateriais] = useState<MaterialSalaAula[] | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [busca, setBusca] = useState('');
  const [disciplina, setDisciplina] = useState('');
  const [baixando, setBaixando] = useState<string | null>(null);
  const [versao, setVersao] = useState(0);

  useEffect(() => {
    let vivo = true;
    setErro(null);
    alunosGestaoApi.materiaisSalaAula()
      .then((d) => vivo && setMateriais(d))
      .catch((e) => vivo && setErro(mensagemErro(e)));
    return () => { vivo = false; };
  }, [versao]);

  const disciplinas = useMemo(() => {
    const mapa = new Map<string, string>();
    (materiais || []).forEach((m) => mapa.set(m.disciplina_id, m.disciplina_nome));
    return [...mapa.entries()].sort((a, b) => a[1].localeCompare(b[1], 'pt-BR'));
  }, [materiais]);

  const grupos = useMemo(() => {
    const termo = busca.trim().toLowerCase();
    const filtrados = (materiais || []).filter((m) =>
      (!disciplina || m.disciplina_id === disciplina)
      && (!termo || [m.descricao, m.arquivo_nome, m.disciplina_nome, m.professor_nome, m.turma_nome]
        .some((t) => t?.toLowerCase().includes(termo))));
    const porDisciplina = new Map<string, { nome: string; itens: MaterialSalaAula[] }>();
    filtrados.forEach((m) => {
      const g = porDisciplina.get(m.disciplina_id) || { nome: m.disciplina_nome, itens: [] };
      g.itens.push(m);
      porDisciplina.set(m.disciplina_id, g);
    });
    return [...porDisciplina.values()];
  }, [materiais, busca, disciplina]);

  const baixar = async (m: MaterialSalaAula) => {
    setBaixando(m.id);
    try {
      baixarArquivo(await alunosGestaoApi.baixarMaterialSalaAula(m.id), m.arquivo_nome || m.descricao || 'material');
    } catch (e) {
      window.alert(mensagemErro(e).replace('carregar os materiais', 'baixar o arquivo'));
    } finally {
      setBaixando(null);
    }
  };

  return (
    <div className="max-w-6xl space-y-6">
      <Banner
        titulo="Materiais de Sala de Aula"
        subtitulo="Arquivos e links que seus professores disponibilizaram: materiais das aulas e conteúdos publicados para a turma."
        onRecarregar={() => setVersao((v) => v + 1)}
        carregando={!materiais && !erro}
      />

      {erro && <Erro>{erro}</Erro>}

      {materiais && materiais.length > 0 && (
        <div className="flex flex-col gap-3 sm:flex-row">
          <label className="relative flex-1">
            <span className="sr-only">Buscar material</span>
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
            <input
              value={busca}
              onChange={(e) => setBusca(e.target.value)}
              placeholder="Buscar por material, disciplina ou professor"
              className="w-full rounded-xl border border-slate-700 bg-slate-950 py-2.5 pl-9 pr-3 text-sm text-white outline-none focus:border-blue-500"
            />
          </label>
          <select
            aria-label="Filtrar por disciplina"
            value={disciplina}
            onChange={(e) => setDisciplina(e.target.value)}
            className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2.5 text-sm text-white sm:w-72"
          >
            <option value="">Todas as disciplinas</option>
            {disciplinas.map(([id, nome]) => <option key={id} value={id}>{nome}</option>)}
          </select>
        </div>
      )}

      {!materiais && !erro ? <Carregando texto="Carregando materiais..." /> : materiais && materiais.length === 0 ? (
        <Vazio>
          Ainda não há materiais. Quando seus professores publicarem arquivos ou links nas aulas, eles aparecem aqui.
        </Vazio>
      ) : materiais && grupos.length === 0 ? (
        <Vazio>Nenhum material encontrado com esse filtro.</Vazio>
      ) : (
        grupos.map((g) => (
          <Secao key={g.nome} icone={BookOpen} titulo={g.nome} subtitulo={`${g.itens.length} material(is)`}>
            <ul className="space-y-2">
              {g.itens.map((m) => (
                <li key={m.id} className="flex flex-col gap-3 rounded-xl border border-slate-800 bg-slate-950/40 p-3 sm:flex-row sm:items-center sm:justify-between">
                  <div className="flex min-w-0 items-start gap-3">
                    <span className="rounded-lg bg-slate-800 p-2 text-nexus-yellow">
                      {m.tem_arquivo ? <FileText className="h-4 w-4" /> : <ExternalLink className="h-4 w-4" />}
                    </span>
                    <div className="min-w-0">
                      <p className="break-words text-sm font-semibold text-white">{m.descricao || m.arquivo_nome || 'Material'}</p>
                      <p className="mt-0.5 text-xs text-slate-400">
                        {m.avulso ? 'Publicado para a turma' : `Aula${m.numero_aula ? ` ${m.numero_aula}` : ''}${m.data_aula ? ` de ${fmtData(m.data_aula)}` : ''}`}
                        {m.professor_nome ? ` · Prof. ${m.professor_nome}` : ''}
                        {m.turma_nome ? ` · ${m.turma_nome}` : ''}
                      </p>
                      {(m.arquivo_nome || m.expira_em) && (
                        <p className="mt-0.5 text-[11px] text-slate-500">
                          {[m.tem_arquivo && m.arquivo_nome, tamanho(m.arquivo_tamanho_bytes), m.expira_em && `disponível até ${fmtData(m.expira_em)}`]
                            .filter(Boolean).join(' · ')}
                        </p>
                      )}
                    </div>
                  </div>
                  <div className="shrink-0 self-end sm:self-auto">
                    {m.tem_arquivo ? (
                      <button
                        type="button"
                        onClick={() => void baixar(m)}
                        disabled={baixando === m.id}
                        className="inline-flex items-center gap-1.5 rounded-xl bg-nexus-yellow px-3 py-2 text-xs font-bold text-ink hover:bg-nexus-yellow-hover disabled:opacity-60"
                      >
                        {baixando === m.id ? <Loader2 className="h-4 w-4 animate-spin" /> : <Download className="h-4 w-4" />} Baixar
                      </button>
                    ) : m.arquivo_url ? (
                      <a
                        href={m.arquivo_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="inline-flex items-center gap-1.5 rounded-xl border border-slate-700 px-3 py-2 text-xs font-semibold text-slate-200 hover:bg-slate-800"
                      >
                        <ExternalLink className="h-4 w-4" /> Abrir link
                      </a>
                    ) : null}
                  </div>
                </li>
              ))}
            </ul>
          </Secao>
        ))
      )}

      {materiais && materiais.length > 0 && (
        <p className="flex items-center gap-1.5 text-xs text-slate-500">
          <FolderOpen className="h-3.5 w-3.5" /> Os materiais ficam disponíveis enquanto o professor mantiver publicados.
        </p>
      )}
    </div>
  );
};
