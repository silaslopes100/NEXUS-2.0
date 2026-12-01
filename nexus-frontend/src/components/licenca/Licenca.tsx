import React from 'react';
import { AlertTriangle, Lock, RefreshCw } from 'lucide-react';
import { MarcaLogo } from '@/components/brand/NexusLogo';
import { useAuthStore } from '@/stores/authStore';
import { useInstalacaoStore, useLicenca, useMarca } from '@/stores/instalacaoStore';

/** "2026-12-31" -> "31/12/2026" (sem passar por Date, que mudaria o dia pelo fuso). */
export const dataBr = (iso?: string | null) => (iso ? iso.split('-').reverse().join('/') : '');

const plural = (n: number, um: string, varios: string) => `${n} ${n === 1 ? um : varios}`;

/** Tela que substitui a plataforma inteira quando a licença de uso está suspensa. */
export const LicencaSuspensaPage: React.FC = () => {
  const marca = useMarca();
  const licenca = useLicenca();
  const carregar = useInstalacaoStore((s) => s.carregar);
  const [conferindo, setConferindo] = React.useState(false);

  const conferir = async () => {
    setConferindo(true);
    await carregar();
    setConferindo(false);
  };

  return (
    <div className="flex min-h-screen min-h-dvh items-center justify-center bg-nexus-page px-4 py-10 text-slate-100">
      <main className="w-full max-w-md space-y-6 rounded-2xl border border-slate-800 bg-slate-900/70 p-8 text-center shadow-xl">
        <div className="flex justify-center"><MarcaLogo size="lg" /></div>
        <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-amber-500/15">
          <Lock className="h-6 w-6 text-amber-300" aria-hidden />
        </div>
        <div className="space-y-2">
          <h1 className="text-xl font-bold text-white">Acesso temporariamente suspenso</h1>
          <p className="text-sm text-slate-400">
            O acesso a {marca.nome} está suspenso por pendência na licença de uso
            {licenca?.valida_ate ? ` (vencida em ${dataBr(licenca.valida_ate)})` : ''}.
          </p>
          <p className="text-sm text-slate-400">
            Procure a administração{marca.instituicao ? ` da ${marca.instituicao}` : ' da instituição'}. Assim que a
            situação for regularizada, o acesso volta automaticamente.
          </p>
        </div>
        <button type="button" onClick={() => void conferir()} disabled={conferindo}
          className="inline-flex items-center gap-2 rounded-lg border border-slate-700 px-4 py-2 text-sm font-semibold text-slate-200 hover:bg-slate-800 disabled:opacity-60">
          <RefreshCw className={`h-4 w-4 ${conferindo ? 'animate-spin' : ''}`} aria-hidden /> Verificar novamente
        </button>
      </main>
    </div>
  );
};

/** Faixa no topo da plataforma: perto do vencimento (só administradores) e na carência (todos). */
export const AvisoLicenca: React.FC = () => {
  const licenca = useLicenca();
  const ehAdmin = useAuthStore((s) => s.hasRole('admin'));
  if (!licenca || licenca.dias_restantes === null) return null;

  if (licenca.situacao === 'aviso' && ehAdmin) {
    const dias = licenca.dias_restantes;
    return (
      <div role="status" className="flex items-center gap-2 border-b border-amber-500/30 bg-amber-500/10 px-4 py-2 text-xs text-amber-200 sm:text-sm">
        <AlertTriangle className="h-4 w-4 shrink-0" aria-hidden />
        <span>
          A licença de uso da plataforma vence {dias === 0 ? 'hoje' : `em ${plural(dias, 'dia', 'dias')}`} ({dataBr(licenca.valida_ate)}).
          Confira o pagamento para evitar a suspensão do acesso.
        </span>
      </div>
    );
  }

  if (licenca.situacao === 'carencia') {
    const hoje = new Date();
    const [a, m, d] = (licenca.suspensao_em ?? '').split('-').map(Number);
    const faltam = a ? Math.max(0, Math.round((Date.UTC(a, m - 1, d) - Date.UTC(hoje.getFullYear(), hoje.getMonth(), hoje.getDate())) / 86400000)) : null;
    return (
      <div role="alert" className="flex items-center gap-2 border-b border-red-500/40 bg-red-500/15 px-4 py-2 text-xs text-red-100 sm:text-sm">
        <AlertTriangle className="h-4 w-4 shrink-0" aria-hidden />
        <span>
          A licença de uso venceu em {dataBr(licenca.valida_ate)}.
          {faltam !== null && ` Sem a regularização, o acesso será suspenso ${faltam <= 1 ? (faltam === 0 ? 'hoje' : 'amanhã') : `em ${faltam} dias`}.`}
          {!ehAdmin && ' Procure a administração da instituição.'}
        </span>
      </div>
    );
  }
  return null;
};
