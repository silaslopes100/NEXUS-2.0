import React, { useEffect, useRef, useState } from 'react';

interface Props {
  /** Segundos de espera, para blocos vizinhos entrarem em sequência. */
  atraso?: number;
  /** Só desloca, sem transparência: use em volta de painéis de vidro (a opacidade desliga o backdrop-filter). */
  semTransparencia?: boolean;
  className?: string;
  children: React.ReactNode;
}

/** O bloco vem de leve do fundo quando entra na tela, uma vez só (CSS em index.css, `.surgir`). */
export const Surgir: React.FC<Props> = ({ atraso = 0, semTransparencia, className = '', children }) => {
  const ref = useRef<HTMLDivElement>(null);
  const [visivel, setVisivel] = useState(() => typeof IntersectionObserver === 'undefined');

  useEffect(() => {
    if (visivel || !ref.current) return undefined;
    const observador = new IntersectionObserver(
      ([entrada]) => entrada.isIntersecting && setVisivel(true),
      { rootMargin: '0px 0px -8% 0px' },
    );
    observador.observe(ref.current);
    return () => observador.disconnect();
  }, [visivel]);

  return (
    <div ref={ref} style={{ transitionDelay: `${atraso}s` }}
      className={`surgir ${semTransparencia ? 'surgir-opaco' : ''} ${visivel ? 'surgir-visivel' : ''} ${className}`}>
      {children}
    </div>
  );
};
