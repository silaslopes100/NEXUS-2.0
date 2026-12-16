import React from 'react';

/** Título das seções da página inicial, com o subtítulo sempre abaixo, na mesma borda esquerda. */
export const TituloSecao: React.FC<{ titulo: string; subtitulo?: string }> = ({ titulo, subtitulo }) => (
  <div className="min-w-0">
    <h2 className="font-display text-3xl font-semibold tracking-tight text-white sm:text-4xl">{titulo}</h2>
    {subtitulo && <p className="mt-3 max-w-2xl text-slate-400">{subtitulo}</p>}
  </div>
);
