import React, { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, CheckCircle2, Layers, Loader2, Plus } from 'lucide-react';
import { erroApi } from '@/features/chat/api';
import { Capitulo, avaAdminApi as avaApi } from '@/features/ava/api';
import { useAuthStore } from '@/stores/authStore';
import { AulaAoVivo, aoVivoApi, baseAoVivo } from '../api';

const campo = 'mt-1 w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white';

/**
 * Inclui a aula ao vivo finalizada no AVA da disciplina: nova aula no módulo escolhido, com o vídeo
 * da live no YouTube. Admin e professor EAD (a rota fica sob RequireProfessorEad).
 */
export const IncluirAvaPage: React.FC = () => {
  const { id = '' } = useParams();
  const navigate = useNavigate();
  const ehAdmin = useAuthStore((s) => s.hasRole(['admin']));
  const base = baseAoVivo(ehAdmin);
  const editorAva = ehAdmin ? '/admin/ava' : '/professor/ava';

  const [aula, setAula] = useState<AulaAoVivo | null>(null);
  const [capitulos, setCapitulos] = useState<Capitulo[] | null>(null);
  const [capituloId, setCapituloId] = useState('');
  const [novoModulo, setNovoModulo] = useState('');
  const [titulo, setTitulo] = useState('');
  const [youtubeUrl, setYoutubeUrl] = useState('');
  const [publicado, setPublicado] = useState(true);
  const [salvando, setSalvando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const [incluida, setIncluida] = useState<string | null>(null);

  useEffect(() => {
    aoVivoApi
      .obter(id)
      .then(async (a) => {
        setAula(a);
        setTitulo(a.titulo);
        setYoutubeUrl(a.youtube_url ?? '');
        if (a.ava_aula_id) setIncluida(a.disciplina_id);
        const estrutura = await avaApi.estrutura(a.disciplina_id);
        setCapitulos(estrutura.capitulos);
        setCapituloId(estrutura.capitulos[estrutura.capitulos.length - 1]?.id ?? '');
      })
      .catch((e) => setErro(erroApi(e, 'Não foi possível carregar a aula.')));
  }, [id]);

  const criarModulo = async () => {
    if (!aula || !novoModulo.trim()) return;
    setErro(null);
    try {
      const cap = await avaApi.criarCapitulo(aula.disciplina_id, { titulo: novoModulo.trim(), publicado: true });
      setCapitulos((atual) => [...(atual ?? []), cap]);
      setCapituloId(cap.id);
      setNovoModulo('');
    } catch (e) {
      setErro(erroApi(e, 'Não foi possível criar o módulo.'));
    }
  };

  const incluir = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!aula || !capituloId || !titulo.trim()) return;
    setSalvando(true);
    setErro(null);
    try {
      const r = await aoVivoApi.incluirAva(aula.id, {
        capitulo_id: capituloId,
        titulo: titulo.trim(),
        youtube_url: youtubeUrl.trim() || undefined,
        publicado,
      });
      setIncluida(r.disciplina_id);
    } catch (err) {
      setErro(erroApi(err, 'Não foi possível incluir a aula no AVA.'));
    } finally {
      setSalvando(false);
    }
  };

  return (
    <div className="mx-auto max-w-3xl space-y-6 p-4 md:p-6">
      <div className="flex items-center gap-3">
        <button
          type="button"
          onClick={() => navigate(-1)}
          className="rounded-lg p-2 text-slate-300 hover:bg-slate-800"
          aria-label="Voltar"
        >
          <ArrowLeft className="h-5 w-5" />
        </button>
        <div>
          <h1 className="flex items-center gap-2 text-2xl font-bold text-white">
            <Layers className="h-6 w-6 text-emerald-400" /> Incluir no AVA
          </h1>
          {aula && (
            <p className="text-sm text-slate-400">
              {aula.titulo} · {aula.disciplina_nome}
            </p>
          )}
        </div>
      </div>

      {erro && <div className="rounded-xl border border-red-900 bg-red-950/50 px-4 py-3 text-sm text-red-300">{erro}</div>}

      {!aula && !erro ? (
        <Loader2 className="h-6 w-6 animate-spin text-slate-400" />
      ) : incluida ? (
        <section className="rounded-2xl border border-emerald-800/60 bg-emerald-950/30 p-6">
          <p className="flex items-center gap-2 font-semibold text-emerald-200">
            <CheckCircle2 className="h-5 w-5" /> A aula está no AVA de {aula?.disciplina_nome}.
          </p>
          <div className="mt-4 flex flex-wrap gap-3">
            <Link
              to={`${editorAva}/disciplinas/${incluida}`}
              className="rounded-xl bg-emerald-500 px-4 py-2 text-sm font-bold text-slate-950 hover:bg-emerald-400"
            >
              Abrir no editor do AVA
            </Link>
            <Link to={base} className="rounded-xl border border-slate-700 px-4 py-2 text-sm text-slate-200 hover:bg-slate-800">
              Voltar para Aulas ao vivo
            </Link>
          </div>
        </section>
      ) : aula && aula.status !== 'encerrada' ? (
        <p className="rounded-2xl border border-slate-800 bg-slate-900/80 p-6 text-sm text-slate-300">
          Finalize a aula ao vivo no estúdio antes de incluí-la no AVA.
        </p>
      ) : (
        aula && (
          <form onSubmit={incluir} className="space-y-4 rounded-2xl border border-slate-800 bg-slate-900/80 p-5">
            <label className="block text-sm text-slate-300">
              Módulo do AVA
              <select className={campo} value={capituloId} onChange={(e) => setCapituloId(e.target.value)} required>
                <option value="">{capitulos === null ? 'Carregando…' : capitulos.length ? 'Escolha o módulo' : 'Nenhum módulo: crie abaixo'}</option>
                {capitulos?.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.ordem}. {c.titulo}
                    {c.publicado ? '' : ' (rascunho)'}
                  </option>
                ))}
              </select>
            </label>
            <div className="flex gap-2">
              <input
                className={`${campo} mt-0`}
                value={novoModulo}
                maxLength={200}
                onChange={(e) => setNovoModulo(e.target.value)}
                placeholder="Ou crie um módulo novo (ex.: Aulas ao vivo)"
              />
              <button
                type="button"
                onClick={() => void criarModulo()}
                disabled={!novoModulo.trim()}
                className="inline-flex shrink-0 items-center gap-1 rounded-xl border border-slate-700 px-3 text-sm text-slate-200 hover:bg-slate-800 disabled:opacity-50"
              >
                <Plus className="h-4 w-4" /> Criar
              </button>
            </div>
            <label className="block text-sm text-slate-300">
              Título da aula no AVA
              <input className={campo} value={titulo} maxLength={200} onChange={(e) => setTitulo(e.target.value)} required />
            </label>
            <label className="block text-sm text-slate-300">
              Link do vídeo no YouTube
              <input
                className={campo}
                value={youtubeUrl}
                maxLength={500}
                onChange={(e) => setYoutubeUrl(e.target.value)}
                placeholder="https://youtube.com/live/..."
                required
              />
              <span className="mt-1 block text-xs text-slate-500">
                O YouTube mantém a gravação da live no mesmo link. Troque se tiver publicado uma versão editada.
              </span>
            </label>
            <label className="flex items-center gap-2 text-sm text-slate-300">
              <input type="checkbox" checked={publicado} onChange={(e) => setPublicado(e.target.checked)} />
              Publicar agora para os alunos (desmarcado: entra como rascunho)
            </label>
            <button
              type="submit"
              disabled={salvando || !capituloId || !titulo.trim() || !youtubeUrl.trim()}
              className="inline-flex items-center gap-2 rounded-xl bg-emerald-500 px-4 py-2.5 text-sm font-bold text-slate-950 hover:bg-emerald-400 disabled:opacity-50"
            >
              {salvando ? <Loader2 className="h-4 w-4 animate-spin" /> : <Layers className="h-4 w-4" />} Incluir no AVA
            </button>
          </form>
        )
      )}
    </div>
  );
};
