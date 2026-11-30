import React, { useState } from 'react';
import { BookOpen, LayoutDashboard, Moon, Sun, Users } from 'lucide-react';
import type { DadosConfig } from '@/lib/api';
import { gerarEscala, hexParaRgb } from '@/lib/tema';
import { rgbParaHex } from '@/lib/contraste';

interface Props {
  marca: DadosConfig['marca'];
  tema: DadosConfig['tema'];
  logoEscuro?: string | null;
  logoClaro?: string | null;
}

/** Miniatura do NEXUS do cliente (login + menu) com as cores e o logo escolhidos, nos dois temas. */
export const PreviaTema: React.FC<Props> = ({ marca, tema, logoEscuro, logoClaro }) => {
  const [claro, setClaro] = useState(tema.padrao === 'claro');
  const escala = gerarEscala(tema.cor_primaria);
  const tom = (t: keyof typeof escala) => rgbParaHex(escala[t]);
  // No tema claro o NEXUS escurece a cor de destaque em 45% quando ela vira texto (src/lib/tema.ts).
  const destaqueTexto = claro
    ? rgbParaHex(hexParaRgb(tema.cor_destaque).map((v) => Math.round(v * 0.55)) as [number, number, number])
    : tema.cor_destaque;
  const c = claro
    ? { pagina: '#F3EFE6', cartao: '#FFFFFF', borda: '#E7E1D5', texto: '#0F172A', apagado: '#545D6B', link: tom('700'), ativo: `${tom('600')}1F` }
    : { pagina: '#0B0F19', cartao: '#0F172A', borda: '#1E293B', texto: '#FFFFFF', apagado: '#94A3B8', link: tom('400'), ativo: `${tom('600')}33` };
  const logo = claro ? logoClaro ?? logoEscuro : logoEscuro ?? logoClaro;

  const Marca = (
    <div className="flex h-8 items-center">
      {logo ? <img src={logo} alt={marca.nome} className="h-7 max-w-[140px] object-contain" />
        : <span className="text-lg font-black tracking-tight" style={{ color: c.texto }}>{marca.nome_curto || 'Marca'}</span>}
    </div>
  );

  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between">
        <span className="rotulo !mb-0">Prévia</span>
        <button type="button" onClick={() => setClaro(!claro)} className="botao-secundario !px-2 !py-1 text-xs">
          {claro ? <Moon className="h-3.5 w-3.5" /> : <Sun className="h-3.5 w-3.5" />} Ver tema {claro ? 'escuro' : 'claro'}
        </button>
      </div>
      <div className="overflow-hidden rounded-xl border border-slate-700" style={{ background: c.pagina }} data-testid="previa">
        <div className="flex min-h-[260px]">
          <aside className="hidden w-40 shrink-0 space-y-1 border-r p-3 sm:block" style={{ borderColor: c.borda, background: c.cartao }}>
            {Marca}
            {[['Dashboard', LayoutDashboard, true], ['Alunos', Users, false], ['Sala de Aula', BookOpen, false]].map(([rotulo, Icone, ativo]) => {
              const I = Icone as typeof Users;
              return (
                <div key={rotulo as string} className="flex items-center gap-2 rounded-md px-2 py-1.5 text-xs font-medium"
                  style={{ background: ativo ? c.ativo : 'transparent', color: ativo ? c.link : c.apagado }}>
                  <I className="h-3.5 w-3.5" /> {rotulo as string}
                </div>
              );
            })}
          </aside>
          <div className="flex flex-1 items-center justify-center p-4">
            <div className="w-full max-w-[240px] space-y-2 rounded-xl border p-4" style={{ background: c.cartao, borderColor: c.borda }}>
              <div className="sm:hidden">{Marca}</div>
              <p className="text-sm font-bold" style={{ color: c.texto }}>Bem-vindo</p>
              <p className="text-[11px]" style={{ color: c.apagado }}>Acesse a plataforma {marca.nome}.</p>
              <div className="h-7 rounded-md border" style={{ borderColor: c.borda }} />
              <div className="flex h-8 items-center justify-center rounded-md text-xs font-bold" style={{ background: tema.cor_destaque, color: '#0B0F19' }}>
                Entrar na Plataforma
              </div>
              <div className="flex items-center justify-between text-[11px]">
                <span style={{ color: c.link }}>Esqueci a senha</span>
                <span className="rounded px-1.5 py-0.5 font-semibold" style={{ background: tom('600'), color: '#FFFFFF' }}>Novo</span>
              </div>
              <p className="text-[11px] font-semibold" style={{ color: destaqueTexto }}>{marca.subtitulo || 'Texto de destaque'}</p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
