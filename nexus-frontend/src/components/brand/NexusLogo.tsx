import React from 'react';
import nexusLogo from '@/assets/nexus-logo.png';
import nexusLogoNegativo from '@/assets/nexus-logo-negativo.png';
import { urlArquivo } from '@/lib/uploadDireto';
import { CONFIG_PADRAO, useInstalacaoStore } from '@/stores/instalacaoStore';
import { useThemeStore } from '@/stores/themeStore';

interface MarcaLogoProps {
  size?: 'sm' | 'md' | 'lg' | 'xl';
  showSubtitle?: boolean;
  className?: string;
  /** Fundo sempre escuro (ex.: rodapé público): usa a versão do tema escuro mesmo no claro. */
  sobreEscuro?: boolean;
}

const SUBTITULO_ORIGINAL = 'Plataforma Educacional Integrada 2.0';

/** Logo da instalação (enviado pelo Console). Sem logo próprio, usa a arte NEXUS só se a marca for NEXUS. */
export function useLogoDaMarca(sobreEscuro = false): { src: string | null; alt: string } {
  const theme = useThemeStore((state) => (sobreEscuro ? 'dark' : state.theme));
  const { marca, logos } = useInstalacaoStore((s) => s.config);
  const enviado = theme === 'light' ? logos.logo_negativo ?? logos.logo : logos.logo ?? logos.logo_negativo;
  if (enviado) return { src: urlArquivo(enviado), alt: marca.nome };
  if (marca.nome_curto === CONFIG_PADRAO.marca.nome_curto) {
    return { src: theme === 'light' ? nexusLogoNegativo : nexusLogo, alt: marca.nome_curto };
  }
  return { src: null, alt: marca.nome };
}

/** Ícone quadrado da instalação (menu recolhido etc.). */
export function useIconeDaMarca(): string {
  const icone = useInstalacaoStore((s) => s.config.icones['favicon-64']);
  return icone ? urlArquivo(icone) : '/icons/favicon-64.png';
}

export const MarcaLogo: React.FC<MarcaLogoProps> = ({ size = 'md', showSubtitle = false, className = '', sobreEscuro }) => {
  const marca = useInstalacaoStore((s) => s.config.marca);
  const { src, alt } = useLogoDaMarca(sobreEscuro);
  const sizeClasses = { sm: 'h-8', md: 'h-12', lg: 'h-16', xl: 'h-24' };
  const textoClasses = { sm: 'text-xl', md: 'text-2xl', lg: 'text-3xl', xl: 'text-5xl' };
  const subtitulo = marca.subtitulo === CONFIG_PADRAO.marca.subtitulo ? SUBTITULO_ORIGINAL : marca.subtitulo;

  return (
    <div className={`flex flex-col items-center select-none ${className}`}>
      {src ? (
        <img src={src} alt={alt} draggable={false} className={`${sizeClasses[size]} w-auto max-w-full object-contain`} />
      ) : (
        <span className={`${textoClasses[size]} font-display font-black leading-none tracking-tight ${sobreEscuro ? 'text-on-accent' : 'text-white'}`}>
          {marca.nome_curto}
        </span>
      )}

      {showSubtitle && subtitulo && (
        <span className="mt-2 text-xs font-semibold tracking-widest text-nexus-yellow uppercase opacity-90">
          {subtitulo}
        </span>
      )}
    </div>
  );
};

/** Nome antigo, mantido para os pontos de uso existentes. */
export const NexusLogo = MarcaLogo;
