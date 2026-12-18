import React, { useState } from 'react';
import { BarChart3, Table2 } from 'lucide-react';
import { PropsGraficoMensal, TabelaMensal, corSerie, formatoInteiro, rotuloMes } from './GraficoBarrasMensal';

/**
 * Linhas mensais suaves: a primeira série contínua, as demais tracejadas (comparação).
 * Mesmas props e mesma alternativa em tabela do GraficoBarrasMensal.
 */
export const LinhaSuave: React.FC<PropsGraficoMensal> = ({
  titulo, subtitulo, series, dados, formatar = formatoInteiro, detalhe, vazio = 'Sem dados no período.',
  embutido = false, className = '',
}) => {
  const [hover, setHover] = useState<number | null>(null);
  const [tabela, setTabela] = useState(false);
  const valor = (i: number, chave: string) => Number(dados[i]?.[chave] || 0);

  const largura = 720;
  const altura = 220;
  const margem = { top: 20, right: 16, bottom: 28, left: 16 };
  const plotH = altura - margem.top - margem.bottom;
  const max = Math.max(1, ...dados.flatMap((_, i) => series.map((s) => valor(i, s.chave))));
  const passo = (largura - margem.left - margem.right) / Math.max(dados.length - 1, 1);
  const x = (i: number) => margem.left + passo * i;
  const y = (v: number) => margem.top + plotH * (1 - v / max);
  // Curva com controles no meio de cada intervalo: suave e sem passar do valor real.
  const caminho = (chave: string) => dados.map((_, i) => {
    if (i === 0) return `M${x(0)},${y(valor(0, chave))}`;
    const meio = (x(i - 1) + x(i)) / 2;
    return `C${meio},${y(valor(i - 1, chave))} ${meio},${y(valor(i, chave))} ${x(i)},${y(valor(i, chave))}`;
  }).join(' ');
  const semDados = !dados.length || dados.every((_, i) => series.every((s) => valor(i, s.chave) === 0));

  return (
    <section className={`${embutido ? '' : 'h-full rounded-3xl border border-slate-800/70 bg-slate-900 p-6 shadow-sm'} ${className}`}>
      <div className="mb-3 flex items-start justify-between gap-3">
        <div>
          <h2 className="text-lg font-bold text-white">{titulo}</h2>
          {subtitulo && <p className="text-xs text-slate-500">{subtitulo}</p>}
        </div>
        <button type="button" onClick={() => setTabela(!tabela)}
          className="inline-flex shrink-0 items-center gap-1 rounded-full bg-slate-800 px-3 py-1.5 text-xs font-semibold text-slate-200 hover:bg-slate-700">
          {tabela ? <BarChart3 size={14} /> : <Table2 size={14} />} {tabela ? 'Ver gráfico' : 'Ver tabela'}
        </button>
      </div>

      {series.length > 1 && !tabela && (
        <ul className="mb-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-400">
          {series.map((s, i) => (
            <li key={s.chave} className="flex items-center gap-1.5">
              <span className={`h-0.5 w-4 ${i ? 'border-t-2 border-dashed' : ''}`} style={i ? { borderColor: corSerie(i) } : { background: corSerie(i), height: 2 }} />
              {s.rotulo}
            </li>
          ))}
        </ul>
      )}

      {semDados ? (
        <p className="py-12 text-center text-sm text-slate-500">{vazio}</p>
      ) : tabela ? (
        <TabelaMensal series={series} dados={dados} formatar={formatar} detalhe={detalhe} />
      ) : (
        <div className="relative">
          <svg viewBox={`0 0 ${largura} ${altura}`} className="h-56 w-full" role="img" aria-label={titulo}>
            {[0.25, 0.5, 0.75, 1].map((f) => (
              <line key={f} x1={margem.left} x2={largura - margem.right} y1={margem.top + plotH * (1 - f)} y2={margem.top + plotH * (1 - f)}
                stroke="currentColor" className="text-slate-800" strokeDasharray="2 6" />
            ))}
            {hover !== null && <line x1={x(hover)} x2={x(hover)} y1={margem.top} y2={margem.top + plotH} stroke="currentColor" className="text-slate-700" />}
            {series.map((s, j) => (
              <path key={s.chave} d={caminho(s.chave)} fill="none" strokeWidth={j ? 2.5 : 3.5} strokeLinecap="round"
                strokeDasharray={j ? '8 8' : undefined} style={{ stroke: corSerie(j) }} />
            ))}
            {dados.map((l, i) => {
              const mostrarRotulo = dados.length <= 12 || i % Math.ceil(dados.length / 12) === 0;
              return (
                <g key={l.mes} onMouseEnter={() => setHover(i)} onMouseLeave={() => setHover(null)}>
                  <rect x={x(i) - passo / 2} y={0} width={passo} height={altura} fill="transparent" />
                  {hover === i && series.map((s, j) => (
                    <circle key={s.chave} cx={x(i)} cy={y(valor(i, s.chave))} r={6} strokeWidth={3}
                      className="stroke-slate-900" style={{ fill: corSerie(j) }} />
                  ))}
                  {mostrarRotulo && <text x={x(i)} y={altura - 8} textAnchor="middle" className="fill-slate-500 text-[11px]">{rotuloMes(l.mes)}</text>}
                </g>
              );
            })}
          </svg>
          {hover !== null && dados[hover] && (
            <div className="pointer-events-none absolute top-0 z-10 rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-xs shadow-xl"
              style={{ left: `${Math.min(75, Math.max(0, (hover / Math.max(dados.length - 1, 1)) * 100 - 10))}%` }}>
              <p className="font-semibold text-white">{rotuloMes(dados[hover].mes)}</p>
              {series.map((s, j) => (
                <p key={s.chave} className="flex items-center gap-1.5 text-slate-300">
                  {series.length > 1 && <span className="h-2 w-2 rounded-full" style={{ background: corSerie(j) }} />}
                  {s.rotulo}: <span className="text-white">{formatar(valor(hover, s.chave))}</span>
                </p>
              ))}
              {detalhe && detalhe(dados[hover]) && <p className="text-slate-400">{detalhe(dados[hover])}</p>}
            </div>
          )}
        </div>
      )}
    </section>
  );
};
