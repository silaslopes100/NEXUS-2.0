import React, { useCallback, useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { Loader2, ShieldCheck, Youtube } from 'lucide-react';
import { erroApi } from '@/features/chat/api';
import { CanalYoutube, aoVivoApi } from '../api';
import { CanalYoutubeCard } from '../components/CanalYoutubeCard';
import { ResultadoConexao } from '../conexaoYoutube';

/** Painel admin: o canal do YouTube da escola, único destino das aulas ao vivo. */
export const CanalYoutubeAdminPage: React.FC = () => {
  const [params, setParams] = useSearchParams();
  const [canal, setCanal] = useState<CanalYoutube | null>(null);
  const [carregando, setCarregando] = useState(true);
  const [erro, setErro] = useState<string | null>(null);
  const [aviso, setAviso] = useState<string | null>(null);

  const carregar = useCallback(() => {
    setCarregando(true);
    aoVivoApi
      .canalYoutube()
      .then(setCanal)
      .catch((e) => setErro(erroApi(e, 'Não foi possível carregar o canal do YouTube.')))
      .finally(() => setCarregando(false));
  }, []);

  useEffect(carregar, [carregar]);

  const mostrarResultado = useCallback((r: ResultadoConexao) => {
    if (r.ok) {
      setErro(null);
      setAviso('Canal conectado. Os professores já podem agendar e transmitir aulas nele.');
    } else {
      setAviso(null);
      setErro(r.mensagem || 'Não foi possível conectar o canal do YouTube.');
    }
  }, []);

  // Volta do Google na própria aba (quando o popup não pôde ser usado).
  useEffect(() => {
    const resultado = params.get('youtube');
    if (!resultado) return;
    mostrarResultado({ ok: resultado === 'conectado', mensagem: params.get('mensagem') ?? undefined });
    setParams({}, { replace: true });
  }, [params, setParams, mostrarResultado]);

  return (
    <div className="mx-auto max-w-4xl space-y-6 p-4 md:p-6">
      <div>
        <h1 className="flex items-center gap-2 text-2xl font-bold text-white">
          <Youtube className="h-6 w-6 text-red-500" /> Canal do YouTube da escola
        </h1>
        <p className="mt-1 text-sm text-slate-400">
          Todas as aulas ao vivo são agendadas e transmitidas neste canal. O professor não informa chave de transmissão: o
          NEXUS cria a live no canal da escola e envia o vídeo só para ela.
        </p>
      </div>

      {erro && <div className="rounded-xl border border-red-900 bg-red-950/50 px-4 py-3 text-sm text-red-300">{erro}</div>}
      {aviso && (
        <div className="rounded-xl border border-emerald-900 bg-emerald-950/40 px-4 py-3 text-sm text-emerald-300">{aviso}</div>
      )}

      {carregando && !canal ? (
        <Loader2 className="h-6 w-6 animate-spin text-slate-400" />
      ) : (
        <CanalYoutubeCard canal={canal} ehAdmin gerenciar onMudou={carregar} onConexao={mostrarResultado} />
      )}

      <section className="space-y-3 rounded-2xl border border-slate-800 bg-slate-900/80 p-5 text-sm text-slate-300">
        <h2 className="flex items-center gap-2 text-base font-semibold text-white">
          <ShieldCheck className="h-5 w-5 text-sky-400" /> Antes de conectar
        </h2>
        <ol className="list-decimal space-y-2 pl-5">
          <li>
            No Google Cloud, ative a <strong>YouTube Data API v3</strong> e crie um cliente OAuth do tipo “Aplicativo da
            Web”. Configure o ID e o segredo no servidor da API (YOUTUBE_CLIENT_ID, YOUTUBE_CLIENT_SECRET e
            YOUTUBE_TOKEN_KEY).
          </li>
          <li>
            Cadastre no cliente OAuth esta URI de redirecionamento:
            {canal?.redirect_uri ? (
              <code className="mt-1 block break-all rounded-lg bg-slate-950 px-3 py-2 text-xs text-sky-300">
                {canal.redirect_uri}
              </code>
            ) : (
              ' {PUBLIC_API_URL}/ao-vivo/youtube/callback'
            )}
          </li>
          <li>
            No YouTube Studio do canal da escola, habilite as transmissões ao vivo (a liberação pode levar até 24 h). Para
            usar capas personalizadas, verifique o canal.
          </li>
          <li>
            Clique em <strong>Conectar canal</strong> e entre com a conta Google dona do canal (ou gerente dele).
          </li>
        </ol>
        <p className="text-xs text-slate-500">
          Enquanto o app OAuth estiver em modo “Teste” no Google, a conta precisa estar cadastrada como usuária de teste e a
          autorização vence em 7 dias. Publique o app para uso contínuo.
        </p>
      </section>
    </div>
  );
};
