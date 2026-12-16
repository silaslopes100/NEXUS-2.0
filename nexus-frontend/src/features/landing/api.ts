import { apiClient } from '@/api/client';
import type { ArquivoEnviado } from '@/lib/uploadDireto';

export type IconeLanding = 'usuarios' | 'calendario' | 'pagamento' | 'trofeu' | 'livro' | 'online' | 'certificado' | 'estrela';

export interface PassoLanding {
  icone: IconeLanding;
  titulo: string;
  texto: string;
}

/** Cartão do carrossel de destaques: textos e uma mídia (arquivo enviado ou link do YouTube/Vimeo). */
export interface ItemDestaque {
  titulo: string;
  citacao: string;
  nome: string;
  cargo: string;
  arquivo?: ArquivoEnviado | null;
  link: string;
  /** Preenchidos pelo backend ao salvar o link. */
  embed_tipo?: 'youtube' | 'vimeo' | null;
  embed_id?: string | null;
}

/** Conteúdo da página inicial, editado pelo Admin (Parâmetros & Configurações › Página inicial). */
export interface LandingConteudo {
  destaque: {
    selo: string;
    titulo: string;
    titulo_destaque: string;
    subtitulo: string;
    botao: string;
    /** Botão "Acessar minha conta" do banner (ausente: aparece). */
    mostrar_entrar?: boolean;
    /** Fotos de fundo do topo, em carrossel (máx. 10). */
    imagens: ArquivoEnviado[];
  };
  mostrar_passos: boolean;
  passos: PassoLanding[];
  turmas: { mostrar: boolean; titulo: string; subtitulo: string };
  destaques?: { mostrar: boolean; titulo: string; itens: ItemDestaque[] };
  /** Posts do feed marcados para a página inicial. */
  novidades: { mostrar: boolean; titulo: string; subtitulo: string };
  sobre: { mostrar: boolean; titulo: string; texto: string };
  contato: { email: string; telefone: string; whatsapp: string; endereco: string; instagram?: string };
}

export const landingApi = {
  // Resposta sem `destaque` (ex.: HTML de um proxy mal configurado) vira erro, não tela quebrada.
  obter: () =>
    apiClient.get<LandingConteudo>('/landing').then((r) => {
      if (!r.data?.destaque) throw new Error('Resposta inválida de /landing');
      return r.data;
    }),
  /** Rota que prepara o envio direto da imagem de fundo (ver enviarArquivoDireto). */
  rotaUploadImagem: '/admin/landing/imagens/upload',
  rotaUploadDestaque: '/admin/landing/destaques/upload',
  salvar: (conteudo: LandingConteudo) => apiClient.put<LandingConteudo>('/admin/landing', conteudo).then((r) => r.data),
};
