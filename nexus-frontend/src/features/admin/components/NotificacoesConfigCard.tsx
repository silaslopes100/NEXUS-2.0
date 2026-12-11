import React, { useEffect, useState } from 'react';
import { Bell, Loader2, Save } from 'lucide-react';
import { adminApi, EventoNotificacao } from '@/features/admin/api';

// Mesma chave lida pelo backend em app/modules/notificacoes (CHAVE_NOTIFICACOES).
const CHAVE_NOTIFICACOES = 'notificacoes.eventos';

/** Para cada tipo de notificação: aparece no sino e/ou vai por e-mail. */
export const NotificacoesConfigCard: React.FC<{ onSalvo: (msg: string, erro?: boolean) => void }> = ({ onSalvo }) => {
  const [eventos, setEventos] = useState<EventoNotificacao[] | null>(null);
  const [salvando, setSalvando] = useState(false);

  useEffect(() => {
    adminApi.getNotificacoesEventos().then(setEventos)
      .catch((e) => onSalvo(e.response?.data?.detail || 'Não foi possível carregar as notificações.', true));
  }, [onSalvo]);

  if (!eventos) return <Loader2 className="h-5 w-5 animate-spin text-slate-400" />;

  const alternar = (evento: string, canal: 'sino' | 'email') =>
    setEventos(eventos.map((e) => (e.evento === evento ? { ...e, [canal]: !e[canal] } : e)));

  const salvar = async (e: React.FormEvent) => {
    e.preventDefault();
    setSalvando(true);
    try {
      await adminApi.setConfiguracao(CHAVE_NOTIFICACOES,
        Object.fromEntries(eventos.map(({ evento, sino, email }) => [evento, { sino, email }])));
      onSalvo('Notificações salvas.');
    } catch (err: any) {
      onSalvo(err.response?.data?.detail?.toString?.() || 'Não foi possível salvar as notificações.', true);
    } finally {
      setSalvando(false);
    }
  };

  return (
    <form onSubmit={salvar} className="glass space-y-4 rounded-2xl border border-indigo-500/30 bg-slate-900/80 p-5 shadow-md">
      <div className="flex items-center justify-between gap-3">
        <div>
          <h2 className="flex items-center gap-2 text-sm font-bold text-white"><Bell className="h-4 w-4 text-indigo-300" /> Notificações</h2>
          <p className="text-xs text-slate-500">
            Escolha onde cada aviso chega. O e-mail usa o servidor acima; sem servidor configurado, ele só é registrado no log.
          </p>
        </div>
        <button disabled={salvando} className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-on-accent disabled:opacity-50">
          {salvando ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Save className="h-3.5 w-3.5" />} Salvar
        </button>
      </div>
      <table className="w-full text-xs">
        <thead>
          <tr className="text-left text-[11px] font-semibold text-slate-400">
            <th className="py-2 font-semibold">Evento</th>
            <th className="w-20 py-2 text-center font-semibold">Sino</th>
            <th className="w-20 py-2 text-center font-semibold">E-mail</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-800">
          {eventos.map((e) => (
            <tr key={e.evento}>
              <td className="py-2 text-slate-200">{e.rotulo}</td>
              {(['sino', 'email'] as const).map((canal) => (
                <td key={canal} className="py-2 text-center">
                  <input type="checkbox" className="h-4 w-4 accent-indigo-500" checked={e[canal]}
                    onChange={() => alternar(e.evento, canal)}
                    aria-label={`${e.rotulo}: ${canal === 'sino' ? 'sino' : 'e-mail'}`} />
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </form>
  );
};
