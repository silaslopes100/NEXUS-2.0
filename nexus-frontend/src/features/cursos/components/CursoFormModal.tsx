import React, { useEffect, useMemo, useState } from 'react';
import { ImagePlus, Loader2, Trash2, X } from 'lucide-react';
import { Calendario, cargaHorariaApi } from '@/features/carga_horaria/api';
import { ArquivoEnviado, enviarArquivoDireto, urlArquivo } from '@/lib/uploadDireto';
import {
  Curso,
  CursoCreate,
  CursoUpdate,
  cursosApi,
  cursosApiErrorMessage,
  Disciplina,
  AJUDA_MODO_VENDA,
  ModalidadeCurso,
  ModoVendaEad,
  NivelAcademico,
  ROTULO_MODO_VENDA,
  ROTA_UPLOAD_CAPA,
  ROTULO_NIVEL,
  StatusCurso,
} from '@/features/cursos/api';

const inputClass =
  'w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2.5 text-sm text-white outline-none placeholder:text-slate-500 focus:border-blue-500';

// Cursos do legado podem não ter nível; o campo vazio obriga a escolha ao editar.
type CursoForm = Omit<CursoCreate, 'nivel_academico' | 'modo_venda_ead'> & {
  nivel_academico: NivelAcademico | '';
  modo_venda_ead: ModoVendaEad;
};

const formVazio: CursoForm = {
  nome: '',
  descricao: '',
  nivel_academico: 'bacharelado',
  modalidade: 'hibrido',
  semestres: 1,
  status: 'ativo',
  calendario_id: '',
  disciplina_ids: [],
  valor_ead: null,
  modo_venda_ead: 'curso',
};

const formDoCurso = (curso: Curso): CursoForm => ({
  nome: curso.nome,
  descricao: curso.descricao ?? '',
  nivel_academico: curso.nivel_academico ?? '',
  modalidade: curso.modalidade ?? 'hibrido',
  semestres: curso.semestres ?? 3,
  calendario_id: curso.calendario_id ?? '',
  status: curso.status ?? 'ativo',
  disciplina_ids: [],
  valor_ead: curso.valor_ead ?? null,
  modo_venda_ead: curso.modo_venda_ead ?? 'curso',
});

interface CursoFormModalProps {
  /** null: cadastro de um novo curso. */
  curso: Curso | null;
  onClose: () => void;
  /** Chamado depois de salvar; `qtdDisciplinas` = disciplinas marcadas no formulário. */
  onSaved: (curso: Curso, qtdDisciplinas: number) => void;
}

/** Formulário de cadastro/edição de curso, usado na listagem e na página de detalhe. */
export const CursoFormModal: React.FC<CursoFormModalProps> = ({ curso: editing, onClose, onSaved }) => {
  const [form, setForm] = useState<CursoForm>(() => (editing ? formDoCurso(editing) : formVazio));
  const [capa, setCapa] = useState<ArquivoEnviado | null>(null);
  const [capaRemovida, setCapaRemovida] = useState(false);
  const [enviandoCapa, setEnviandoCapa] = useState<number | null>(null);
  const [erroCapa, setErroCapa] = useState('');
  const [isSaving, setIsSaving] = useState(false);
  const [formError, setFormError] = useState('');
  const [disciplinasDisponiveis, setDisciplinasDisponiveis] = useState<Disciplina[]>([]);
  const [disciplinasCarregadas, setDisciplinasCarregadas] = useState(false);
  const [disciplinasLoading, setDisciplinasLoading] = useState(true);
  const [disciplinasError, setDisciplinasError] = useState('');
  const [buscaDisciplina, setBuscaDisciplina] = useState('');
  const [calendarios, setCalendarios] = useState<Calendario[]>([]);
  const [nomesCursos, setNomesCursos] = useState<Map<string, string>>(new Map());
<<<<<<< HEAD
=======
  // Calendário próprio de cada módulo (vazio: segue o do curso); só existe com o curso já salvo.
  const [calModulos, setCalModulos] = useState<Record<number, string>>({});
>>>>>>> 97711bcc462b9e0555865c4212ec66354f2d7cc8

  useEffect(() => {
    let active = true;
    cursosApi
      .listarDisciplinas()
      .then((items) => {
        if (!active) return;
        setDisciplinasDisponiveis(items);
        setDisciplinasCarregadas(true);
        if (editing) {
          setForm((current) => ({
            ...current,
            disciplina_ids: items.filter((item) => item.curso_id === editing.id).map((item) => item.id),
          }));
        }
      })
      .catch((err: unknown) => {
        if (active) setDisciplinasError(cursosApiErrorMessage(err, 'Não foi possível carregar as disciplinas.'));
      })
      .finally(() => {
        if (active) setDisciplinasLoading(false);
      });
    cargaHorariaApi.listarCalendarios().then((c) => active && setCalendarios(c)).catch(() => active && setCalendarios([]));
<<<<<<< HEAD
=======
    if (editing) {
      cargaHorariaApi.calendariosDosModulos(editing.id)
        .then((r) => active && setCalModulos(Object.fromEntries(r.modulos.filter((m) => m.calendario_id).map((m) => [m.modulo, m.calendario_id as string]))))
        .catch(() => undefined);
    }
>>>>>>> 97711bcc462b9e0555865c4212ec66354f2d7cc8
    // Nomes dos cursos para mostrar onde cada disciplina está vinculada hoje.
    cursosApi
      .listar()
      .then((lista) => active && setNomesCursos(new Map(lista.map((c) => [c.id, c.nome]))))
      .catch(() => undefined);
    return () => {
      active = false;
    };
  }, [editing]);

  const disciplinasFiltradas = useMemo(() => {
    const termo = buscaDisciplina.trim().toLocaleLowerCase('pt-BR');
    return disciplinasDisponiveis.filter((disciplina) =>
      disciplina.nome.toLocaleLowerCase('pt-BR').includes(termo)
    );
  }, [buscaDisciplina, disciplinasDisponiveis]);

  // RN02: prévia da carga do curso = soma das disciplinas ativas selecionadas.
  const cargaSelecionada = useMemo(() => {
    const marcadas = disciplinasDisponiveis.filter((d) => form.disciplina_ids.includes(d.id) && d.ativo !== false);
    return {
      carga: marcadas.reduce((soma, d) => soma + (d.carga_horaria || 0), 0),
      aulas: marcadas.reduce((soma, d) => soma + (d.qtd_aulas_prevista || 0), 0),
    };
  }, [disciplinasDisponiveis, form.disciplina_ids]);

  const fechar = () => {
    if (!isSaving) onClose();
  };

  const capaAtual = capa?.url ?? (capaRemovida ? null : editing?.capa_url);

  const enviarCapa = async (arquivo?: File) => {
    if (!arquivo) return;
    setErroCapa('');
    if (!/^image\/(jpeg|png|webp)$/.test(arquivo.type)) return setErroCapa('Use uma imagem JPG, PNG ou WebP.');
    if (arquivo.size > 5 * 1024 * 1024) return setErroCapa('A capa pode ter no máximo 5 MB.');
    setEnviandoCapa(0);
    try {
      setCapa(await enviarArquivoDireto(ROTA_UPLOAD_CAPA, arquivo, arquivo.name, setEnviandoCapa));
    } catch (err) {
      setErroCapa(cursosApiErrorMessage(err, 'Não foi possível enviar a capa.'));
    } finally {
      setEnviandoCapa(null);
    }
  };

  const salvar = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setIsSaving(true);
    setFormError('');
    const dados = {
      ...form,
      nome: form.nome.trim(),
      descricao: form.descricao.trim(),
      nivel_academico: form.nivel_academico as NivelAcademico,
      calendario_id: form.calendario_id || null,
      // Só curso livre por preço único usa o preço do curso; nos demais casos ele não se aplica.
      valor_ead: form.nivel_academico === 'curso_livre' && form.modo_venda_ead === 'curso' ? form.valor_ead ?? null : null,
      modo_venda_ead: form.modo_venda_ead,
      ...(capa && { capa }),
    };
    try {
      if (editing) {
        // Sem a lista carregada, omitir os ids evita desvincular as disciplinas do curso.
        const payload: CursoUpdate = {
          ...dados,
          ...(!disciplinasCarregadas && { disciplina_ids: undefined }),
          ...(capaRemovida && !capa && { remover_capa: true }),
        };
<<<<<<< HEAD
        onSaved(await cursosApi.atualizar(editing.id, payload), form.disciplina_ids.length);
=======
        const salvo = await cursosApi.atualizar(editing.id, payload);
        await cargaHorariaApi.salvarCalendariosDosModulos(editing.id, Array.from({ length: form.semestres }, (_, i) => (
          { modulo: i + 1, calendario_id: calModulos[i + 1] || null }
        ))).catch((err: unknown) => { throw new Error(`O curso foi salvo, mas os calendários dos módulos não: ${cursosApiErrorMessage(err, 'tente novamente.')}`); });
        onSaved(salvo, form.disciplina_ids.length);
>>>>>>> 97711bcc462b9e0555865c4212ec66354f2d7cc8
      } else {
        onSaved(await cursosApi.criar(dados), form.disciplina_ids.length);
      }
    } catch (err) {
      setFormError(
<<<<<<< HEAD
        cursosApiErrorMessage(err, editing ? 'Não foi possível atualizar o curso.' : 'Não foi possível cadastrar o curso.')
=======
        err instanceof Error && err.message.startsWith('O curso foi salvo')
          ? err.message
          : cursosApiErrorMessage(err, editing ? 'Não foi possível atualizar o curso.' : 'Não foi possível cadastrar o curso.')
>>>>>>> 97711bcc462b9e0555865c4212ec66354f2d7cc8
      );
      setIsSaving(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center overflow-y-auto bg-black/70 p-4"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) fechar();
      }}
    >
      <form
        onSubmit={salvar}
        className="glass my-auto max-h-[90vh] w-full max-w-2xl space-y-5 overflow-y-auto rounded-2xl border border-slate-700 bg-slate-900 p-5 shadow-2xl sm:p-7"
      >
        <header className="flex items-start justify-between gap-4">
          <div>
            <p className="text-xs font-bold uppercase tracking-wider text-blue-300">Gestão curricular</p>
            <h2 className="mt-1 text-xl font-bold text-white">{editing ? 'Editar curso' : 'Cadastrar curso'}</h2>
            <p className="mt-1 text-sm text-slate-400">Preencha os dados obrigatórios do curso.</p>
          </div>
          <button
            type="button"
            aria-label="Fechar formulário"
            disabled={isSaving}
            onClick={fechar}
            className="rounded-lg p-2 text-slate-400 hover:bg-slate-800 hover:text-white disabled:opacity-50"
          >
            <X size={20} />
          </button>
        </header>

        {formError && (
          <div role="alert" className="rounded-xl border border-red-500/30 bg-red-500/10 p-3 text-sm text-red-200">
            {formError}
          </div>
        )}

        <div className="grid gap-4 sm:grid-cols-2">
          <label className="space-y-1.5 text-sm text-slate-300 sm:col-span-2">
            <span>Nome *</span>
            <input
              autoFocus
              required
              minLength={2}
              maxLength={255}
              className={inputClass}
              value={form.nome}
              onChange={(event) => setForm({ ...form, nome: event.target.value })}
            />
          </label>

          <label className="space-y-1.5 text-sm text-slate-300 sm:col-span-2">
            <span>Descrição *</span>
            <textarea
              required
              rows={3}
              className={inputClass}
              value={form.descricao}
              onChange={(event) => setForm({ ...form, descricao: event.target.value })}
            />
          </label>

          <div className="space-y-1.5 text-sm text-slate-300 sm:col-span-2">
            <span>Capa</span>
            <div className="flex flex-wrap items-center gap-3">
              {capaAtual && (
                <img src={urlArquivo(capaAtual)} alt="Capa do curso" className="aspect-video w-48 rounded-xl border border-slate-700 object-cover" />
              )}
              <label className={`inline-flex min-h-10 cursor-pointer items-center gap-2 rounded-xl border border-slate-700 px-3 text-sm font-semibold text-slate-300 focus-within:border-blue-500 hover:bg-slate-800 ${enviandoCapa !== null || isSaving ? 'pointer-events-none opacity-50' : ''}`}>
                {enviandoCapa !== null ? <Loader2 size={16} className="animate-spin" /> : <ImagePlus size={16} />}
                {enviandoCapa !== null ? `Enviando… ${Math.round(enviandoCapa)}%` : capaAtual ? 'Trocar capa' : 'Adicionar capa'}
                <input
                  type="file"
                  accept="image/jpeg,image/png,image/webp"
                  className="sr-only"
                  disabled={enviandoCapa !== null || isSaving}
                  onChange={(event) => {
                    const arquivo = event.target.files?.[0];
                    event.target.value = '';
                    void enviarCapa(arquivo);
                  }}
                />
              </label>
              {capaAtual && enviandoCapa === null && (
                <button
                  type="button"
                  disabled={isSaving}
                  onClick={() => {
                    setCapa(null);
                    setCapaRemovida(true);
                  }}
                  className="inline-flex min-h-10 items-center gap-2 rounded-xl border border-red-500/40 px-3 text-sm font-semibold text-red-300 disabled:opacity-50"
                >
                  <Trash2 size={16} /> Remover capa
                </button>
              )}
            </div>
            {erroCapa && <span role="alert" className="block text-xs text-red-300">{erroCapa}</span>}
            <span className="block text-xs text-slate-500">
              Opcional. JPG, PNG ou WebP de até 5 MB, de preferência 1280×720. Aparece na página inicial e na página do curso.
            </span>
          </div>

          <label className="space-y-1.5 text-sm text-slate-300">
            <span>Nível acadêmico *</span>
            <select
              required
              className={inputClass}
              value={form.nivel_academico}
              onChange={(event) => setForm({ ...form, nivel_academico: event.target.value as NivelAcademico })}
            >
              {form.nivel_academico === '' && (
                <option value="" disabled>
                  Selecione
                </option>
              )}
              {Object.entries(ROTULO_NIVEL).map(([value, label]) => (
                <option key={value} value={value}>{label}</option>
              ))}
            </select>
          </label>

          {form.nivel_academico === 'curso_livre' && (
            <label className="space-y-1.5 text-sm text-slate-300 sm:col-span-2">
              <span>Forma de venda</span>
              <select
                className={inputClass}
                value={form.modo_venda_ead}
                onChange={(event) => setForm({ ...form, modo_venda_ead: event.target.value as ModoVendaEad })}
              >
                {Object.entries(ROTULO_MODO_VENDA).map(([value, label]) => (
                  <option key={value} value={value}>{label}</option>
                ))}
              </select>
              <span className="block text-xs text-slate-500">{AJUDA_MODO_VENDA[form.modo_venda_ead]}</span>
            </label>
          )}

          {form.nivel_academico === 'curso_livre' && form.modo_venda_ead === 'curso' && (
            <label className="space-y-1.5 text-sm text-slate-300 sm:col-span-2">
              <span>Preço do curso (R$)</span>
              <input
                type="number"
                min={0.01}
                max={999999.99}
                step={0.01}
                className={inputClass}
                placeholder="Ex.: 199,90"
                value={form.valor_ead ?? ''}
                onChange={(event) => setForm({ ...form, valor_ead: event.target.value === '' ? null : Number(event.target.value) })}
              />
              <span className="block text-xs text-slate-500">
                Uma compra libera todas as disciplinas. Vazio: o curso não fica à venda.
              </span>
            </label>
          )}

          <label className="space-y-1.5 text-sm text-slate-300">
            <span>Modalidade *</span>
            <select
              required
              className={inputClass}
              value={form.modalidade}
              onChange={(event) => setForm({ ...form, modalidade: event.target.value as ModalidadeCurso })}
            >
              <option value="hibrido">Híbrido</option>
              <option value="presencial">Presencial</option>
              <option value="ead">EAD (Online)</option>
              {editing?.modalidade === 'polo' && <option value="polo">Polo (legado)</option>}
            </select>
          </label>

          <label className="space-y-1.5 text-sm text-slate-300">
            <span>Calendário Acadêmico</span>
            <select
              className={inputClass}
              value={form.calendario_id ?? ''}
              onChange={(event) => setForm({ ...form, calendario_id: event.target.value })}
            >
              <option value="">Sem calendário</option>
              {calendarios.map((c) => (
                <option key={c.id} value={c.id} disabled={!c.ativo && c.id !== form.calendario_id}>
                  {c.nome}{c.ativo ? '' : ' (inativo)'}
                </option>
              ))}
            </select>
            <span className="block text-xs text-slate-500">
              {form.calendario_id
                ? 'O curso segue as datas e regras deste calendário.'
                : 'Sem calendário vinculado, não é possível criar turmas para este curso.'}
            </span>
          </label>

          <div className="space-y-1.5 text-sm text-slate-300">
            <span>Carga horária total</span>
            <p className="rounded-xl border border-slate-800 bg-slate-950/60 px-3 py-2 text-white">
              {cargaSelecionada.carga} h · {cargaSelecionada.aulas} aula(s) previstas
            </p>
            <span className="block text-xs text-slate-500">Soma das disciplinas ativas (calculada automaticamente).</span>
          </div>

          <label className="space-y-1.5 text-sm text-slate-300">
<<<<<<< HEAD
            <span>Semestres *</span>
=======
            <span>Módulos *</span>
>>>>>>> 97711bcc462b9e0555865c4212ec66354f2d7cc8
            <input
              required
              type="number"
              min={1}
              step={1}
              className={inputClass}
              value={form.semestres}
              onChange={(event) => setForm({ ...form, semestres: Number(event.target.value) })}
            />
          </label>

<<<<<<< HEAD
=======
          {editing && form.semestres > 1 && (
            <fieldset className="space-y-2 text-sm text-slate-300 sm:col-span-2">
              <legend className="mb-1">Calendário de cada módulo</legend>
              {Array.from({ length: Math.min(form.semestres, 50) }, (_, i) => i + 1).map((modulo) => (
                <label key={modulo} className="flex items-center gap-3">
                  <span className="w-20 shrink-0 text-xs text-slate-400">Módulo {modulo}</span>
                  <select
                    className={inputClass}
                    value={calModulos[modulo] ?? ''}
                    onChange={(event) => setCalModulos({ ...calModulos, [modulo]: event.target.value })}
                  >
                    <option value="">Segue o calendário do curso</option>
                    {calendarios.map((c) => (
                      <option key={c.id} value={c.id} disabled={!c.ativo && c.id !== calModulos[modulo]}>
                        {c.nome}{c.ativo ? '' : ' (inativo)'}
                      </option>
                    ))}
                  </select>
                </label>
              ))}
              <span className="block text-xs text-slate-500">
                A turma segue o calendário do módulo em que está; o cronograma lista só as disciplinas desse módulo.
              </span>
            </fieldset>
          )}

>>>>>>> 97711bcc462b9e0555865c4212ec66354f2d7cc8
          <label className="space-y-1.5 text-sm text-slate-300">
            <span>Status *</span>
            <select
              required
              className={inputClass}
              value={form.status}
              onChange={(event) => setForm({ ...form, status: event.target.value as StatusCurso })}
            >
              <option value="ativo">Ativo</option>
              <option value="cancelado">Cancelado</option>
              {editing?.status === 'inativo' && <option value="inativo">Inativo (legado)</option>}
            </select>
          </label>

          <div className="space-y-3 sm:col-span-2">
            <div className="flex items-center justify-between gap-3">
              <div>
                <h3 className="text-sm font-semibold text-slate-200">Disciplinas</h3>
                <p className="text-xs text-slate-500">Opcional · {form.disciplina_ids.length} selecionada(s)</p>
              </div>
              <input
                aria-label="Buscar disciplina para vincular"
                className={`${inputClass} max-w-xs`}
                placeholder="Buscar disciplina"
                value={buscaDisciplina}
                onChange={(event) => setBuscaDisciplina(event.target.value)}
              />
            </div>
            <p className="rounded-lg border border-amber-500/20 bg-amber-500/5 p-3 text-xs text-amber-200">
              Uma disciplina vinculada a outro curso será transferida para este curso ao salvar.
              {editing && ' Desmarcar uma disciplina remove o vínculo dela com este curso.'}
            </p>
            {disciplinasError && (
              <div role="alert" className="rounded-xl border border-red-500/30 bg-red-500/10 p-3 text-sm text-red-200">
                {disciplinasError}
                {editing && ' Os vínculos atuais serão mantidos ao salvar.'}
              </div>
            )}
            {disciplinasLoading ? (
              <div className="flex justify-center rounded-xl border border-slate-800 py-6 text-blue-400">
                <Loader2 className="animate-spin" />
              </div>
            ) : (
              <div className="max-h-48 space-y-1 overflow-y-auto rounded-xl border border-slate-800 bg-slate-950/60 p-2">
                {disciplinasFiltradas.map((disciplina) => {
                  const selected = form.disciplina_ids.includes(disciplina.id);
                  const cursoAtual = disciplina.curso_id ? nomesCursos.get(disciplina.curso_id) : undefined;
                  return (
                    <label
                      key={disciplina.id}
                      className="flex cursor-pointer items-start gap-3 rounded-lg p-2.5 hover:bg-slate-800/70"
                    >
                      <input
                        type="checkbox"
                        checked={selected}
                        onChange={() =>
                          setForm((current) => ({
                            ...current,
                            disciplina_ids: selected
                              ? current.disciplina_ids.filter((id) => id !== disciplina.id)
                              : [...current.disciplina_ids, disciplina.id],
                          }))
                        }
                        className="mt-0.5 h-4 w-4 rounded border-slate-600 bg-slate-900 text-blue-600"
                      />
                      <span className="min-w-0 text-sm text-slate-200">
                        <span className="block font-medium">{disciplina.nome}</span>
                        <span className="block text-xs text-slate-500">
                          {disciplina.curso_id ? `Vinculada a: ${cursoAtual ?? 'outro curso'}` : 'Sem curso vinculado'}
                          {disciplina.semestre != null ? ` · Semestre ${disciplina.semestre}` : ''}
                        </span>
                      </span>
                    </label>
                  );
                })}
                {disciplinasFiltradas.length === 0 && (
                  <p className="p-4 text-center text-sm text-slate-500">
                    {disciplinasDisponiveis.length ? 'Nenhuma disciplina corresponde à busca.' : 'Nenhuma disciplina cadastrada.'}
                  </p>
                )}
              </div>
            )}
          </div>
        </div>

        <footer className="flex flex-col-reverse justify-end gap-2 border-t border-slate-800 pt-4 sm:flex-row">
          <button
            type="button"
            disabled={isSaving}
            onClick={fechar}
            className="rounded-xl border border-slate-700 px-4 py-2.5 text-sm font-semibold text-slate-300 hover:bg-slate-800 disabled:opacity-50"
          >
            Cancelar
          </button>
          <button
            type="submit"
            disabled={isSaving || enviandoCapa !== null}
            className="inline-flex items-center justify-center gap-2 rounded-xl bg-blue-600 px-4 py-2.5 text-sm font-semibold text-on-accent hover:bg-blue-500 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {isSaving && <Loader2 size={16} className="animate-spin" />}
            {isSaving ? 'Salvando...' : 'Salvar curso'}
          </button>
        </footer>
      </form>
    </div>
  );
};
