import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowLeft } from 'lucide-react';
import { CabecalhoPublico } from '@/features/ead_vendas/components/CabecalhoPublico';
import { useMarca } from '@/stores/instalacaoStore';
import { LandingConteudo, landingApi } from './api';

const ATUALIZADA_EM = '16 de dezembro de 2026';

const Secao: React.FC<{ titulo: string; children: React.ReactNode }> = ({ titulo, children }) => (
  <section className="space-y-3">
    <h2 className="font-display text-xl font-semibold tracking-tight text-white">{titulo}</h2>
    {children}
  </section>
);

const Lista: React.FC<{ itens: React.ReactNode[] }> = ({ itens }) => (
  <ul className="list-disc space-y-2 pl-5 marker:text-nexus-yellow">{itens.map((item, i) => <li key={i}>{item}</li>)}</ul>
);

/** Política de Privacidade pública. O texto descreve o que o sistema coleta: atualize junto com novas coletas. */
export const PrivacidadePage: React.FC = () => {
  const marca = useMarca();
  const instituicao = marca.instituicao || marca.nome;
  const [contato, setContato] = useState<LandingConteudo['contato'] | null>(null);

  useEffect(() => {
    document.title = `Política de Privacidade · ${marca.nome_curto}`;
  }, [marca.nome_curto]);
  useEffect(() => {
    window.scrollTo({ top: 0, behavior: 'instant' }); // quem vem do rodapé chegaria no fim da página
    landingApi.obter().then((c) => setContato(c.contato)).catch(() => setContato(null));
  }, []);

  const email = contato?.email.trim();
  const telefone = contato?.whatsapp.trim() || contato?.telefone.trim();

  return (
    <div className="min-h-screen bg-nexus-page text-slate-100">
      <CabecalhoPublico />
      <main className="mx-auto max-w-3xl space-y-10 px-4 py-12 leading-relaxed text-slate-300 sm:py-16">
        <header>
          <Link to="/inicio" className="inline-flex min-h-11 items-center gap-1 text-sm text-slate-400 hover:text-white"><ArrowLeft size={14} /> Página inicial</Link>
          <h1 className="mt-4 font-display text-3xl font-semibold tracking-tight text-white sm:text-5xl">Política de Privacidade</h1>
          <p className="mt-3 text-sm text-slate-400">Atualizada em {ATUALIZADA_EM}</p>
          <p className="mt-6 text-lg">
            Esta política explica como {instituicao} trata os dados pessoais de quem visita o site e usa a plataforma {marca.nome},
            de acordo com a Lei Geral de Proteção de Dados (LGPD, Lei 13.709/2018). {instituicao} é responsável pelas decisões
            sobre esses dados.
          </p>
        </header>

        <Secao titulo="Quais dados coletamos">
          <Lista itens={[
            <><b>Cadastro:</b> nome, CPF ou documento internacional, data de nascimento, celular, e-mail e senha. A secretaria pode completar a ficha com dados como RG, estado civil e endereço.</>,
            <><b>Vida acadêmica:</b> matrículas, aulas assistidas, presenças, avaliações, notas e certificados.</>,
            <><b>Compras:</b> pedidos, situação dos pagamentos e endereço de entrega dos livros.</>,
            <><b>Uso da plataforma:</b> mensagens, publicações e arquivos que você envia.</>,
            <><b>Segurança:</b> registros de acesso, como endereço IP, data e hora.</>,
          ]} />
        </Secao>

        <Secao titulo="Para que usamos">
          <Lista itens={[
            'Fazer sua matrícula, dar acesso às aulas e emitir notas e certificados.',
            'Cobrar, confirmar pagamentos e entregar materiais.',
            'Responder seus contatos e enviar avisos sobre o curso e a sua conta.',
            'Proteger as contas e evitar fraudes.',
            'Cumprir obrigações legais, fiscais e educacionais.',
          ]} />
          <p>
            As bases legais são a execução do contrato com você, o cumprimento de obrigações legais, o legítimo interesse em manter
            a plataforma segura e, quando for o caso, o seu consentimento.
          </p>
        </Secao>

        <Secao titulo="Com quem compartilhamos">
          <p>Não vendemos seus dados. Compartilhamos só o necessário com:</p>
          <Lista itens={[
            'Polos, escolas e professores ligados ao seu curso.',
            'Empresas que processam os pagamentos.',
            'Fornecedores de hospedagem, armazenamento de arquivos e envio de e-mails.',
            'Correios e transportadoras, para a entrega de livros.',
            'Autoridades públicas, quando a lei exigir.',
          ]} />
          <p>Alguns fornecedores de tecnologia podem guardar dados fora do Brasil.</p>
          <p>O que você publica no feed pode ser visto por outros usuários, e a equipe pode destacar publicações na página inicial.</p>
        </Secao>

        <Secao titulo="Cookies e conteúdo de terceiros">
          <p>
            Guardamos no seu navegador apenas o necessário para o site funcionar, como o tema claro ou escuro, as configurações da
            página e a sua escolha sobre cookies. Não usamos cookies de publicidade.
          </p>
          <p>
            Na página inicial, vídeos do YouTube e do Vimeo só tocam dentro do site se você aceitar; sem o aceite, eles abrem no site
            de origem. Dentro da plataforma, as aulas e publicações podem incluir vídeos desses serviços. As fontes de texto são
            carregadas do Google. Esses serviços recebem dados técnicos, como o seu endereço IP, e seguem políticas próprias.
          </p>
          <p>Você pode mudar sua escolha em “Preferências de cookies”, no rodapé da página inicial.</p>
        </Secao>

        <Secao titulo="Por quanto tempo guardamos">
          <p>
            Mantemos os dados enquanto você tiver vínculo conosco e, depois disso, pelo prazo necessário para cumprir a lei, comprovar
            sua vida acadêmica e exercer direitos. Registros acadêmicos podem ser mantidos para a emissão de históricos e certificados.
          </p>
        </Secao>

        <Secao titulo="Como protegemos">
          <p>
            O acesso aos dados depende do perfil de cada usuário, e as senhas são guardadas de forma que ninguém consiga lê-las.
            Nenhum sistema é totalmente imune a falhas; se houver um incidente com risco relevante, avisaremos as pessoas afetadas e a
            Autoridade Nacional de Proteção de Dados (ANPD).
          </p>
        </Secao>

        <Secao titulo="Crianças e adolescentes">
          <p>Os dados de menores de idade são tratados no seu melhor interesse. No caso de crianças, um dos pais ou o responsável legal deve autorizar o cadastro.</p>
        </Secao>

        <Secao titulo="Seus direitos">
          <p>
            Você pode pedir a confirmação do tratamento, o acesso, a correção, a portabilidade ou a exclusão dos seus dados, saber com
            quem foram compartilhados e retirar um consentimento. Alguns dados podem precisar ser mantidos por obrigação legal. Você
            também pode reclamar à ANPD.
          </p>
        </Secao>

        <Secao titulo="Fale conosco">
          <p>
            Para exercer seus direitos ou tirar dúvidas, {email || telefone ? <>fale com {instituicao}:</> : <>procure a secretaria de {instituicao}.</>}
          </p>
          {(email || telefone) && (
            <Lista itens={[
              ...(email ? [<a href={`mailto:${email}`} className="break-all font-semibold text-nexus-yellow hover:underline">{email}</a>] : []),
              ...(telefone ? [telefone] : []),
            ]} />
          )}
          <p>Se esta política mudar, publicaremos a nova versão nesta página, com a data de atualização.</p>
        </Secao>
      </main>
    </div>
  );
};
