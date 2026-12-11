import { apiClient } from '@/api/client';
import type { ArquivoEnviado } from '@/lib/uploadDireto';

export type IconeLanding = 'usuarios' | 'calendario' | 'pagamento' | 'trofeu' | 'livro' | 'online' | 'certificado' | 'estrela';

export interface PassoLanding {
  icone: IconeLanding;
  titulo: string;
  texto: string;
}

/** Conteúdo da página inicial, editado pelo Admin (Parâmetros & Configurações › Página inicial). */
export interface LandingConteudo {
  destaque: {
    selo: string;
    titulo: string;
    titulo_destaque: string;
    subtitulo: string;
    botao: string;
    /** Fotos de fundo do topo, em carrossel (máx. 10). */
    imagens: ArquivoEnviado[];
  };
  mostrar_passos: boolean;
  passos: PassoLanding[];
  turmas: { mostrar: boolean; titulo: string; subtitulo: string };
  /** Posts do feed marcados para a página inicial. */
  novidades: { mostrar: boolean; titulo: string; subtitulo: string };
  sobre: { mostrar: boolean; titulo: string; texto: string };
  contato: { email: string; telefone: string; whatsapp: string; endereco: string };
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
  salvar: (conteudo: LandingConteudo) => apiClient.put<LandingConteudo>('/admin/landing', conteudo).then((r) => r.data),
};
