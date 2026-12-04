import React, { useState } from 'react';
import { AlertTriangle, CheckCircle2, Loader2, Youtube } from 'lucide-react';
import { erroApi } from '@/features/chat/api';
import { CanalYoutube, aoVivoApi } from '../api';

interface Props {
  canal: CanalYoutube | null;
  ehAdmin: boolean;
  onMudou: () => void;
}

/** Canal do YouTube da escola: o admin conecta/desconecta; o professor vê se dá para agendar. */
export const CanalYoutubeCard: React.FC<Props> = ({ canal, ehAdmin, onMudou }) => {
  const [ocupado, setOcupado] = useState(false);
  const [erro, setErro] = useState<string | null>(null);

  if (!canal) return null;
  // Sem credenciais do Google no servidor: só o admin precisa saber.
  if (!canal.configurado && !ehAdmin) return null;

  const conectar = async () => {
    setOcupado(true);
    setErro(null);
    try {
      window.location.assign(await aoVivoApi.conectarYoutube());
    } catch (e) {
      setErro(erroApi(e, 'Não foi possível iniciar a conexão com o YouTube.'));
      setOcupado(false);
    }
  };

  const desconectar = async () => {
    if (!window.confirm('Desconectar o canal do YouTube? As aulas já agendadas continuam no YouTube, mas o NEXUS deixa de editá-las.')) return;
    setOcupado(true);
    setErro(null);
    try {
      await aoVivoApi.desconectarYoutube();
      onMudou();
    } catch (e) {
      setErro(erroApi(e));
    } finally {
      setOcupado(false);
    }
  };

  const botao =
    'inline-flex items-center gap-2 rounded-xl border border-slate-700 bg-slate-800 px-3 py-1.5 text-sm font-semibold text-white hover:bg-slate-700 disabled:opacity-50';

  return (
    <section className="flex flex-wrap items-center gap-3 rounded-2xl border border-slate-800 bg-slate-900/80 p-4">
      {canal.conectado && canal.canal_imagem ? (
        <img src={canal.canal_imagem} alt="" className="h-10 w-10 rounded-full" referrerPolicy="no-referrer" />
      ) : (
        <Youtube className="h-10 w-10 text-red-500" />
      )}
      <div className="min-w-0 flex-1">
        {!canal.configurado ? (
          <>
            <p className="font-semibold text-white">Agendamento no YouTube desativado</p>
            <p className="text-xs text-slate-400">
              Configure YOUTUBE_CLIENT_ID, YOUTUBE_CLIENT_SECRET e YOUTUBE_TOKEN_KEY no servidor da API para conectar o canal
              da escola.
            </p>
          </>
        ) : canal.conectado ? (
          <>
            <p className="flex items-center gap-2 font-semibold text-white">
              {canal.erro ? (
                <AlertTriangle className="h-4 w-4 text-amber-400" />
              ) : (
                <CheckCircle2 className="h-4 w-4 text-emerald-400" />
              )}
              Canal do YouTube: {canal.canal_titulo || canal.canal_id}
            </p>
            <p className={`text-xs ${canal.erro ? 'text-amber-300' : 'text-slate-400'}`}>
              {canal.erro || 'As aulas podem ser agendadas neste canal, com capa e descrição.'}
            </p>
          </>
        ) : (
          <>
            <p className="font-semibold text-white">Nenhum canal do YouTube conectado</p>
            <p className="text-xs text-slate-400">
              {ehAdmin
                ? 'Conecte o canal da escola para agendar as lives com capa e descrição direto daqui.'
                : 'Peça ao administrador para conectar o canal da escola. Até lá, use a chave de transmissão manualmente no estúdio.'}
            </p>
          </>
        )}
        {erro && <p className="mt-1 text-xs text-red-400">{erro}</p>}
      </div>
      {ehAdmin && canal.configurado && (
        <div className="flex gap-2">
          {(!canal.conectado || canal.erro) && (
            <button type="button" className={botao} disabled={ocupado} onClick={() => void conectar()}>
              {ocupado ? <Loader2 className="h-4 w-4 animate-spin" /> : <Youtube className="h-4 w-4 text-red-500" />}
              {canal.conectado ? 'Reconectar' : 'Conectar canal'}
            </button>
          )}
          {canal.conectado && (
            <button type="button" className={botao} disabled={ocupado} onClick={() => void desconectar()}>
              Desconectar
            </button>
          )}
        </div>
      )}
    </section>
  );
};
