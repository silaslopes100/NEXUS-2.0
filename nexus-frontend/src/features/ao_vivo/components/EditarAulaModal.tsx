import React, { useEffect, useState } from 'react';
import { Loader2, X } from 'lucide-react';
import { erroApi } from '@/features/chat/api';
import { AulaAoVivo, EdicaoAula, aoVivoApi, doInputLocal, paraInputLocal } from '../api';
import { CamposAula, ValoresAula, valoresIniciais } from './CamposAula';
import { botao, botaoPrimario, campo } from './ui';

interface Props {
  aula: AulaAoVivo;
  onFechar: () => void;
  onSalva: (a: AulaAoVivo) => void;
}

/** Edita título, descrição, horário, visibilidade e capa. Na aula agendada, o NEXUS repassa ao YouTube. */
export const EditarAulaModal: React.FC<Props> = ({ aula, onFechar, onSalva }) => {
  const [titulo, setTitulo] = useState(aula.titulo);
  const [valores, setValores] = useState<ValoresAula>(() =>
    valoresIniciais({
      descricao: aula.descricao ?? '',
      quando: paraInputLocal(aula.agendada_para),
      visibilidade: aula.visibilidade,
      capaPrevia: aula.capa_url ?? null,
    }),
  );
  const [enviandoCapa, setEnviandoCapa] = useState(false);
  const [salvando, setSalvando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const noYoutube = !!aula.youtube_broadcast_id;

  useEffect(() => {
    const esc = (e: KeyboardEvent) => e.key === 'Escape' && !salvando && onFechar();
    window.addEventListener('keydown', esc);
    return () => window.removeEventListener('keydown', esc);
  }, [onFechar, salvando]);

  const salvar = async (e: React.FormEvent) => {
    e.preventDefault();
    const dados: EdicaoAula = {};
    if (titulo.trim() !== aula.titulo) dados.titulo = titulo.trim();
    if (valores.descricao.trim() !== (aula.descricao ?? '')) dados.descricao = valores.descricao;
    if (valores.quando !== paraInputLocal(aula.agendada_para)) {
      if (valores.quando) dados.agendada_para = doInputLocal(valores.quando);
      else dados.limpar_agendamento = true;
    }
    if (valores.visibilidade !== aula.visibilidade) dados.visibilidade = valores.visibilidade;
    if (valores.capa) dados.capa = valores.capa;
    else if (!valores.capaPrevia && aula.capa_url) dados.remover_capa = true;
    if (!Object.keys(dados).length) {
      onFechar();
      return;
    }
    setSalvando(true);
    setErro(null);
    try {
      onSalva(await aoVivoApi.atualizar(aula.id, dados));
    } catch (err) {
      setErro(erroApi(err, 'Não foi possível salvar.'));
      setSalvando(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-start justify-center overflow-y-auto bg-black/70 p-4 md:items-center"
      onMouseDown={(e) => e.target === e.currentTarget && !salvando && onFechar()}
    >
      <form
        onSubmit={salvar}
        role="dialog"
        aria-modal="true"
        aria-labelledby="editar-aula-titulo"
        className="w-full max-w-3xl space-y-4 rounded-2xl border border-slate-800 bg-slate-900 p-5 shadow-2xl"
      >
        <header className="flex items-center justify-between gap-2">
          <h2 id="editar-aula-titulo" className="text-lg font-semibold text-white">
            Editar aula
          </h2>
          <button type="button" aria-label="Fechar" className="text-slate-400 hover:text-white" onClick={onFechar}>
            <X className="h-5 w-5" />
          </button>
        </header>
        {noYoutube && (
          <p className="rounded-xl bg-slate-800/70 px-3 py-2 text-xs text-slate-300">
            Esta aula está agendada no YouTube: as mudanças são enviadas para a transmissão no canal.
          </p>
        )}
        <label className="block text-sm text-slate-300">
          Título
          <input
            className={`${campo} mt-1`}
            value={titulo}
            maxLength={200}
            onChange={(e) => setTitulo(e.target.value)}
            required
          />
          {noYoutube && titulo.length > 100 && (
            <span className="mt-1 block text-[11px] text-amber-300">O YouTube mostra só os primeiros 100 caracteres.</span>
          )}
        </label>
        <CamposAula valores={valores} onChange={setValores} onEnviando={setEnviandoCapa} comVisibilidade={noYoutube} />
        {erro && <p className="text-sm text-red-400">{erro}</p>}
        <footer className="flex justify-end gap-2">
          <button type="button" className={botao} onClick={onFechar} disabled={salvando}>
            Cancelar
          </button>
          <button type="submit" className={botaoPrimario} disabled={salvando || enviandoCapa || !titulo.trim()}>
            {salvando && <Loader2 className="h-4 w-4 animate-spin" />} Salvar
          </button>
        </footer>
      </form>
    </div>
  );
};
