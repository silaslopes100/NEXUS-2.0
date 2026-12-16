import React from 'react';

/**
 * Moldura de aparelho feita só com CSS: iPhone no celular, iPad no tablet e MacBook a partir de 1280 px.
 * O conteúdo é montado uma vez; só a moldura muda. A altura fica em até 80% da área visível, para o
 * visitante sempre ter onde rolar a página fora do aparelho.
 */
export const MolduraAparelho: React.FC<{ children: React.ReactNode }> = ({ children }) => (
  <div className="mx-auto w-full max-w-[22rem] md:w-[min(100%,60svh)] md:max-w-none lg:w-[min(100%,106svh)] xl:w-[min(100%,135svh)]">
    <div className="relative h-[min(44rem,80svh)] rounded-[3rem] bg-[#0b0b0d] p-2.5 shadow-2xl ring-1 ring-[#4a4a50] md:aspect-[3/4] md:h-auto md:rounded-[2rem] md:p-5 lg:aspect-[4/3] xl:mx-[5%] xl:aspect-[16/10] xl:rounded-b-none xl:rounded-t-3xl xl:p-4">
      {/* Ilha do iPhone; no iPad e no MacBook, a câmera na borda. */}
      <span aria-hidden="true"
        className="absolute left-1/2 top-5 z-10 h-6 w-24 -translate-x-1/2 rounded-full bg-[#0b0b0d] md:top-2 md:h-1.5 md:w-1.5 md:bg-[#3a3a42] xl:top-[5px]" />
      <div className="h-full overflow-hidden rounded-[2.4rem] bg-nexus-page md:rounded-2xl xl:rounded-lg">{children}</div>
    </div>
    {/* Base do MacBook */}
    <div aria-hidden="true" className="relative hidden h-5 rounded-b-2xl rounded-t-sm bg-gradient-to-b from-[#d9dade] to-[#8f9197] shadow-xl xl:block">
      <span className="absolute left-1/2 top-0 h-2 w-32 -translate-x-1/2 rounded-b-lg bg-[#85878d]" />
    </div>
  </div>
);
