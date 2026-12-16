import React from 'react';
import { Link } from 'react-router-dom';
import { Instagram, Mail, MapPin, MessageCircle, Phone } from 'lucide-react';
import { NexusLogo } from '@/components/brand/NexusLogo';
import { useConsentimentoStore } from '@/stores/consentimentoStore';
import { useMarca } from '@/stores/instalacaoStore';
import type { LandingConteudo } from './api';

const soDigitos = (texto: string) => texto.replace(/\D/g, '');
/** wa.me exige o DDI: número brasileiro digitado sem o 55 ganha o 55. */
const numeroWhatsapp = (texto: string) => (soDigitos(texto).length <= 11 ? `55${soDigitos(texto)}` : soDigitos(texto));
/** "@escola", "escola" ou o endereço completo do perfil -> "escola" (vazio se não for um perfil válido). */
const perfilInstagram = (texto: string) =>
  texto.trim().match(/^(?:(?:https?:\/\/)?(?:www\.)?instagram\.com\/|@)?([\w.]{1,30})\/?(?:\?.*)?$/i)?.[1] ?? '';

const item = 'inline-flex min-h-8 items-center gap-2 hover:text-on-accent';
const icone = 'shrink-0 text-[rgb(var(--destaque))]';

const Coluna: React.FC<{ titulo: string; id?: string; className?: string; children: React.ReactNode }> = ({ titulo, id, className = '', children }) => (
  <div id={id} className={`scroll-mt-24 ${className}`}>
    <h2 className="font-semibold text-on-accent">{titulo}</h2>
    <ul className="mt-1 sm:mt-2">{children}</ul>
  </div>
);

interface Props {
  contato?: LandingConteudo['contato'];
  temContato: boolean;
  temTurmas: boolean;
  temCursos: boolean;
  temFeed: boolean;
}

/** Rodapé da página inicial: escuro nos dois temas, por isso usa cores fixas (on-accent/ink). */
export const RodapePublico: React.FC<Props> = ({ contato, temContato, temTurmas, temCursos, temFeed }) => {
  const marca = useMarca();
  const reverCookies = useConsentimentoStore((s) => s.definir);
  const instagram = perfilInstagram(contato?.instagram ?? '');
  return (
    <footer className="mt-8 bg-ink lg:mt-10 pb-safe text-sm text-on-accent/70">
      <div className="mx-auto grid max-w-6xl grid-cols-2 gap-x-8 gap-y-6 px-4 py-8 md:grid-cols-[1fr_1fr_1.5fr] lg:grid-cols-[1.5fr_1fr_1fr_1.5fr] lg:py-12">
        <div className="col-span-full lg:col-span-1">
          <NexusLogo size="sm" sobreEscuro className="!items-start" />
          <p className="mt-2 max-w-xs leading-relaxed">{marca.subtitulo}</p>
        </div>
        {(temCursos || temTurmas) && (
          <Coluna titulo="Estude">
            {temCursos && <li><a href="#cursos-livres" className={item}>Cursos</a></li>}
            {temTurmas && <li><a href="#turmas" className={item}>Turmas</a></li>}
            {temTurmas && <li><a href="#turmas" className={item}>Cadastro EAD</a></li>}
          </Coluna>
        )}
        <Coluna titulo="Acesso">
          <li><a href="#entrar" className={item}>Login</a></li>
          {temFeed && <li><Link to="/feed" className={item}>Feed</Link></li>}
        </Coluna>
        {temContato && contato && (
          <Coluna titulo="Fale conosco" id="contato" className="col-span-full md:col-span-1">
            {contato.whatsapp.trim() && (
              <li><a href={`https://wa.me/${numeroWhatsapp(contato.whatsapp)}`} target="_blank" rel="noreferrer" className={item}><MessageCircle size={16} className={icone} /> {contato.whatsapp}</a></li>
            )}
            {contato.telefone.trim() && (
              <li><a href={`tel:${soDigitos(contato.telefone)}`} className={item}><Phone size={16} className={icone} /> {contato.telefone}</a></li>
            )}
            {contato.email.trim() && (
              <li><a href={`mailto:${contato.email.trim()}`} className={`${item} break-all`}><Mail size={16} className={icone} /> {contato.email}</a></li>
            )}
            {instagram && (
              <li><a href={`https://www.instagram.com/${instagram}`} target="_blank" rel="noreferrer" className={item}><Instagram size={16} className={icone} /> @{instagram}</a></li>
            )}
            {contato.endereco.trim() && (
              <li className="flex min-h-8 items-center gap-2"><MapPin size={16} className={icone} /> {contato.endereco}</li>
            )}
          </Coluna>
        )}
      </div>
      <div className="border-t border-on-accent/10">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-6 gap-y-1 px-4 py-4 text-xs md:justify-between">
          <p>{[marca.nome, marca.instituicao].filter(Boolean).join(' · ')} — Educação a Distância</p>
          <Link to="/privacidade" className="inline-flex min-h-8 items-center underline underline-offset-4 hover:text-on-accent">Política de Privacidade</Link>
          <button type="button" onClick={() => reverCookies(null)} className="min-h-8 text-left underline underline-offset-4 hover:text-on-accent">
            Preferências de cookies
          </button>
          <p>Sistema feito por <span className="font-semibold text-on-accent">BroLabs tech</span></p>
        </div>
      </div>
    </footer>
  );
};
