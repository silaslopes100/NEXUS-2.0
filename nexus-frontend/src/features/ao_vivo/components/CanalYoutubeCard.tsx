import React, { useEffect, useState } from 'react';
import { AlertTriangle, CheckCircle2, Loader2, Settings, Youtube } from 'lucide-react';
import { Link } from 'react-router-dom';
import { erroApi } from '@/features/chat/api';
import { CanalYoutube, aoVivoApi } from '../api';
import { ROTA_ADMIN_CANAL, ResultadoConexao, abrirPopupConexao, ouvirConexao } from '../conexaoYoutube';

export { ROTA_ADMIN_CANAL };

interface Props {
  canal: CanalYoutube | null;
  ehAdmin: boolean;
  onMudou?: () => void;
  /** Resultado da conexão feita no popup do Google. */
  onConexao?: (r: ResultadoConexao) => void;
  /** Painel admin: mostra conectar/desconectar. Fora dele, só o status (o admin ganha um atalho). */
  gerenciar?: boolean;
}

/** Canal do YouTube da escola, onde todas as aulas ao vivo são transmitidas. */
export const CanalYoutubeCard: React.FC<Props> = ({ canal, ehAdmin, onMudou, onConexao, gerenciar = false }) => {
  const [ocupado, setOcupado] = useState(false);
  const [erro, setErro] = useState<string | null>(null);

  // A volta do Google chega pelo popup; esta aba continua com a sessão do NEXUS.
  useEffect(() => {
    if (!gerenciar) return undefined;
    return ouvirConexao((r) => {
      setOcupado(false);
      if (onConexao) onConexao(r);
      else if (!r.ok) setErro(r.mensagem || 'Não foi possível conectar o canal do YouTube.');
      onMudou?.();
    });
  }, [gerenciar, onConexao, onMudou]);

  // Reserva: se nenhum aviso do popup chegar, a conexão já está salva no servidor; ao voltar para
  // esta aba, recarrega o status do canal.
  useEffect(() => {
    if (!gerenciar || !onMudou) return undefined;
    const aoFocar = () => onMudou();
    window.addEventListener('focus', aoFocar);
    return () => window.removeEventListener('focus', aoFocar);
  }, [gerenciar, onMudou]);

  if (!canal) return null;
  // Sem credenciais do Google no servidor: só o admin precisa saber.
  if (!canal.configurado && !ehAdmin) return null;

  const conectar = async () => {
    // O popup precisa abrir ainda dentro do clique; sem ele, navega na própria aba (perde a sessão).
    const popup = abrirPopupConexao();
    setOcupado(true);
    setErro(null);
    try {
      const url = await aoVivoApi.conectarYoutube(!!popup);
      if (popup) {
        popup.ir(url);
        setOcupado(false);
      } else {
        window.location.assign(url);
      }
    } catch (e) {
      popup?.fechar();
      setErro(erroApi(e, 'Não foi possível iniciar a conexão com o YouTube.'));
      setOcupado(false);
    }
  };

  const desconectar = async () => {
    if (
      !window.confirm(
        'Desconectar o canal do YouTube? Ninguém poderá transmitir aulas até um canal ser conectado de novo. As lives já agendadas continuam no YouTube.',
      )
    )
      return;
    setOcupado(true);
    setErro(null);
    try {
      await aoVivoApi.desconectarYoutube();
      onMudou?.();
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
            <p className="font-semibold text-white">Aulas ao vivo indisponíveis</p>
            <p className="text-xs text-slate-400">
              O servidor da API não tem as credenciais do Google (YOUTUBE_CLIENT_ID, YOUTUBE_CLIENT_SECRET e
              YOUTUBE_TOKEN_KEY). Sem elas não é possível conectar o canal da escola.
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
              {canal.erro || 'Todas as aulas ao vivo são agendadas e transmitidas neste canal.'}
            </p>
          </>
        ) : (
          <>
            <p className="font-semibold text-white">Nenhum canal do YouTube conectado</p>
            <p className="text-xs text-slate-400">
              {ehAdmin
                ? 'Conecte o canal da escola: as aulas ao vivo só podem ser transmitidas nele.'
                : 'As aulas ao vivo só podem ser transmitidas no canal da escola. Peça ao administrador para conectá-lo.'}
            </p>
          </>
        )}
        {erro && <p className="mt-1 text-xs text-red-400">{erro}</p>}
      </div>
      {ehAdmin && !gerenciar && (
        <Link to={ROTA_ADMIN_CANAL} className={botao}>
          <Settings className="h-4 w-4" /> Configurar canal
        </Link>
      )}
      {ehAdmin && gerenciar && canal.configurado && (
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
