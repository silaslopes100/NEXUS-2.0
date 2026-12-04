import {
  LayoutDashboard,
  Layers,
  Users,
  Building2,
  GraduationCap,
  BookOpen,
  FolderKanban,
  CalendarDays,
  UserCheck,
  UserRound,
  Laptop,
  Award,
  Package,
  Clock,
  Key,
  CreditCard,
  Ticket,
  Truck,
  ShieldCheck,
  ArrowLeftRight,
  MessageSquare,
  ScrollText,
  BookMarked,
  FolderOpen,
  Sliders,
  Database,
  ClipboardList,
  History,
  Scale,
  TrendingUp,
  Inbox,
  Briefcase,
  Newspaper,
  Megaphone,
  MessageSquareWarning,
  Medal,
  Trophy,
  Radio,
  LucideIcon,
  Youtube,
} from 'lucide-react';
import { UserRole } from '@/types/auth';

export interface MenuItem {
  title: string;
  path: string;
  icon: LucideIcon;
  badge?: string;
  badgeColor?: 'yellow' | 'blue' | 'emerald' | 'purple' | 'slate';
  permission?: string;
  isPlaceholder?: boolean;
  /** Contador numérico dinâmico (consultado pelo Sidebar). */
  contador?: 'estagios' | 'feed_moderacao';
  /** Só aparece para alunos EAD (AVA). */
  somenteEad?: boolean;
  /** Some para o aluno EAD (itens só do presencial: presença, material do Polo). */
  ocultarEad?: boolean;
  /** Só aparece para o professor do tipo EAD (editor do AVA). */
  somenteProfessorEad?: boolean;
}

export interface MenuGroup {
  groupTitle?: string;
  items: MenuItem[];
}

export const menuByRole: Record<UserRole, MenuGroup[]> = {
  admin: [
    {
      groupTitle: 'Visão Geral',
      items: [
        {
          title: 'Dashboard Executivo',
          path: '/admin/dashboard',
          icon: LayoutDashboard,
        },
      ],
    },
    {
      groupTitle: 'Gestão de Acesso & Rede',
      items: [
        {
          title: 'Usuários',
          path: '/admin/usuarios',
          icon: Users,
        },
        {
          title: 'Polos',
          path: '/admin/polos-escolas',
          icon: Building2,
          isPlaceholder: true,
        },
        {
          title: 'Escolas',
          path: '/admin/escolas',
          icon: Building2,
        },
        {
          title: 'Corpo Docentes',
          path: '/admin/professores',
          icon: GraduationCap,
        },
      ],
    },
    {
      groupTitle: 'Acadêmico',
      items: [
        {
          title: 'Cursos & Matrizes',
          path: '/admin/cursos',
          icon: BookOpen,
        },
        {
          title: 'Disciplinas',
          path: '/admin/disciplinas',
          icon: FolderKanban,
        },
        {
          title: 'Auditoria de Aulas',
          path: '/admin/aulas',
          icon: ClipboardList,
        },
        {
          title: 'Calendários Acadêmicos',
          path: '/admin/calendarios',
          icon: CalendarDays,
        },
        {
          title: 'Turmas & Calendários',
          path: '/admin/turmas-calendarios',
          icon: CalendarDays,
          isPlaceholder: true,
        },
        {
          title: 'Alunos & Matrículas',
          path: '/admin/alunos',
          icon: UserCheck,
          isPlaceholder: true,
        },
        {
          title: 'Conteúdo EAD (AVA)',
          path: '/admin/ava',
          icon: Laptop,
        },
        {
          title: 'Matrículas EAD',
          path: '/admin/ead/matriculas',
          icon: UserCheck,
        },
        {
          title: 'Treinamentos',
          path: '/admin/treinamentos',
          icon: GraduationCap,
        },
        {
          title: 'Presenças & Frequência',
          path: '/admin/presencas',
          icon: Clock,
        },
        {
          title: 'Central de Estágio',
          path: '/admin/estagios',
          icon: Briefcase,
          contador: 'estagios',
        },
      ],
    },
    {
      groupTitle: 'Comercial & Licenças',
      items: [
        {
          title: 'Estoque de Licenças',
          path: '/admin/licencas',
          icon: Key,
        },
        {
          title: 'Vendas',
          path: '/admin/vendas',
          icon: TrendingUp,
        },
        {
          title: 'Boletos & Pagamentos',
          path: '/admin/financeiro',
          icon: CreditCard,
          badge: 'Gateway',
          badgeColor: 'blue',
        },
        {
          title: 'Pedidos',
          path: '/admin/pedidos',
          icon: ClipboardList,
        },
        {
          title: 'Regras de Pagamento',
          path: '/admin/regras-pagamento',
          icon: Scale,
        },
        {
          title: 'Gateways de Pagamento',
          path: '/admin/gateways',
          icon: ShieldCheck,
        },
        {
          title: 'Cupons de Desconto',
          path: '/admin/cupons',
          icon: Ticket,
          isPlaceholder: true,
        },
        {
          title: 'Transferências',
          path: '/admin/transferencias',
          icon: ArrowLeftRight,
        },
      ],
    },
    {
      groupTitle: 'Logística & Livros',
      items: [
        {
          title: 'Pendentes de envio',
          path: '/admin/logistica/pendentes',
          icon: Truck,
        },
        {
          title: 'Histórico de pedidos',
          path: '/admin/logistica/historico',
          icon: History,
        },
        {
          title: 'Estoque',
          path: '/admin/estoque',
          icon: Package,
        },
      ],
    },
    {
      groupTitle: 'Governança & Auditoria',
      items: [
        {
          title: 'Auditoria & Logs',
          path: '/admin/auditoria',
          icon: ScrollText,
        },
        {
          title: 'Parâmetros & Configurações',
          path: '/admin/configuracoes',
          icon: Sliders,
        },
        {
          title: 'Execuções do ETL',
          path: '/admin/execucoes-batch',
          icon: Database,
          badge: 'NeonDB',
          badgeColor: 'blue',
        },
        {
          title: 'Chat & Mensagens',
          path: '/chat',
          icon: MessageSquare,
        },
        {
          title: 'Gestão do Chat',
          path: '/admin/chat',
          icon: ShieldCheck,
        },
        {
          title: 'Feed',
          path: '/feed',
          icon: Newspaper,
        },
        {
          title: 'Moderação do Feed',
          path: '/admin/feed/moderacao',
          icon: MessageSquareWarning,
          contador: 'feed_moderacao',
        },
        {
          title: 'Avisos (Pop-ups)',
          path: '/admin/avisos',
          icon: Megaphone,
        },
        {
          title: 'Canal do YouTube',
          path: '/admin/ao-vivo/youtube',
          icon: Youtube,
        },
      ],
    },
  ],

  // Perfis do módulo 2.4: usam as mesmas telas do admin (caminhos /admin/...),
  // liberadas por RequireRole e restritas no backend por require_area.
  financeiro: [
    {
      groupTitle: 'Financeiro',
      items: [
        { title: 'Dashboard Financeiro', path: '/financeiro/dashboard', icon: LayoutDashboard },
        { title: 'Vendas', path: '/admin/vendas', icon: TrendingUp },
        { title: 'Boletos & Pagamentos', path: '/admin/financeiro', icon: CreditCard },
        { title: 'Pedidos', path: '/admin/pedidos', icon: ClipboardList },
        { title: 'Regras de Pagamento', path: '/admin/regras-pagamento', icon: Scale },
        { title: 'Gateways de Pagamento', path: '/admin/gateways', icon: ShieldCheck },
      ],
    },
    {
      groupTitle: 'Comunicação',
      items: [
        { title: 'Chat', path: '/chat', icon: MessageSquare },
        { title: 'Feed', path: '/feed', icon: Newspaper },
        { title: 'Moderar Comentários', path: '/feed/moderacao', icon: MessageSquareWarning, contador: 'feed_moderacao' },
      ],
    },
  ],

  logistica: [
    {
      groupTitle: 'Logística & Livros',
      items: [
        { title: 'Dashboard Logística', path: '/logistica/dashboard', icon: LayoutDashboard },
        { title: 'Pendentes de envio', path: '/admin/logistica/pendentes', icon: Truck },
        { title: 'Histórico de pedidos', path: '/admin/logistica/historico', icon: History },
        { title: 'Estoque de Livros', path: '/admin/estoque', icon: Package },
      ],
    },
    {
      groupTitle: 'Comunicação',
      items: [
        { title: 'Chat', path: '/chat', icon: MessageSquare },
        { title: 'Feed', path: '/feed', icon: Newspaper },
        { title: 'Moderar Comentários', path: '/feed/moderacao', icon: MessageSquareWarning, contador: 'feed_moderacao' },
      ],
    },
  ],

  polo: [
    {
      groupTitle: 'Visão do Polo',
      items: [
        {
          title: 'Dashboard do Polo',
          path: '/polo/dashboard',
          icon: LayoutDashboard,
        },
        {
          title: 'Gestão de Escolas',
          path: '/polo/escolas/gestao',
          icon: Building2,
        },
        {
          title: 'Cursos',
          path: '/polo/cursos',
          icon: BookOpen,
        },
      ],
    },
    {
      groupTitle: 'Alunos & Turmas',
      items: [
        {
          title: 'Alunos do Polo',
          path: '/polo/alunos',
          icon: UserCheck,
          isPlaceholder: true,
        },
        {
          title: 'Turmas & Horários',
          path: '/polo/turmas',
          icon: CalendarDays,
          isPlaceholder: true,
        },
        {
          title: 'Transferências',
          path: '/polo/transferencias',
          icon: ArrowLeftRight,
        },
        {
          title: 'Presenças & Frequência',
          path: '/polo/presencas',
          icon: Clock,
        },
        {
          title: 'Central de Estágio',
          path: '/polo/estagios',
          icon: Briefcase,
        },
      ],
    },
    {
      groupTitle: 'Licenças & Pedidos',
      items: [
        {
          title: 'Minhas Licenças',
          path: '/polo/licencas',
          icon: Key,
        },
        {
          title: 'Comprar Disciplinas',
          path: '/polo/comprar-licencas',
          icon: CreditCard,
        },
        {
          title: 'Meus Pedidos',
          path: '/polo/livros',
          icon: BookMarked,
        },
        {
          title: 'Solicitações das Escolas',
          path: '/polo/solicitacoes',
          icon: Inbox,
        },
      ],
    },
    {
      groupTitle: 'Comunicação',
      items: [
        {
          title: 'Chat',
          path: '/chat',
          icon: MessageSquare,
        },
        {
          title: 'Treinamentos',
          path: '/treinamentos',
          icon: GraduationCap,
        },
        {
          title: 'Feed',
          path: '/feed',
          icon: Newspaper,
        },
        {
          title: 'Moderar Comentários',
          path: '/feed/moderacao',
          icon: MessageSquareWarning,
          contador: 'feed_moderacao',
        },
      ],
    },
  ],

  escola: [
    {
      groupTitle: 'Unidade Escolar',
      items: [
        {
          title: 'Dashboard da Escola',
          path: '/escola/dashboard',
          icon: LayoutDashboard,
        },
        {
          title: 'Cursos',
          path: '/escola/cursos',
          icon: BookOpen,
        },
        {
          title: 'Meus Alunos',
          path: '/escola/alunos',
          icon: UserCheck,
          isPlaceholder: true,
        },
        {
          title: 'Turmas & Horários',
          path: '/escola/turmas',
          icon: CalendarDays,
          isPlaceholder: true,
        },
        {
          title: 'Transferências',
          path: '/escola/transferencias',
          icon: ArrowLeftRight,
        },
        {
          title: 'Central de Estágio',
          path: '/escola/estagios',
          icon: Briefcase,
        },
        {
          title: 'Presenças & Frequência',
          path: '/escola/presencas',
          icon: Clock,
        },
        {
          title: 'Licenças Atribuídas',
          path: '/escola/licencas',
          icon: Key,
          isPlaceholder: true,
        },
        {
          title: 'Solicitar ao Polo',
          path: '/escola/solicitacoes',
          icon: Inbox,
        },
        {
          title: 'Meus Pedidos',
          path: '/escola/livros',
          icon: BookMarked,
        },
        {
          title: 'Chat Interno',
          path: '/chat',
          icon: MessageSquare,
        },
        {
          title: 'Treinamentos',
          path: '/treinamentos',
          icon: GraduationCap,
        },
        {
          title: 'Feed',
          path: '/feed',
          icon: Newspaper,
        },
        {
          title: 'Moderar Comentários',
          path: '/feed/moderacao',
          icon: MessageSquareWarning,
          contador: 'feed_moderacao',
        },
      ],
    },
  ],

  professor: [
    {
      groupTitle: 'Espaço do Docente',
      items: [
        {
          title: 'Painel do Professor',
          path: '/professor/dashboard',
          icon: LayoutDashboard,
        },
        {
          title: 'Minhas Disciplinas & Turmas',
          path: '/professor/disciplinas',
          icon: BookOpen,
          isPlaceholder: true,
        },
        {
          title: 'Meu Calendário',
          path: '/professor/calendario',
          icon: CalendarDays,
        },
        {
          title: 'Diário de Aulas',
          path: '/professor/aulas',
          icon: ClipboardList,
          badge: 'Novo',
          badgeColor: 'emerald',
        },
        {
          title: 'Aulas ao Vivo',
          path: '/professor/ao-vivo',
          icon: Radio,
          badge: 'Novo',
          badgeColor: 'emerald',
        },
        {
          title: 'Materiais para a turma',
          path: '/professor/conteudos',
          icon: FolderKanban,
        },
        {
          title: 'Material de Apoio',
          path: '/professor/material-apoio',
          icon: BookOpen,
        },
        {
          title: 'Lançamento de Notas',
          path: '/professor/notas',
          icon: Award,
        },
        {
          title: 'Chat',
          path: '/chat',
          icon: MessageSquare,
        },
        {
          title: 'Treinamentos',
          path: '/treinamentos',
          icon: GraduationCap,
        },
        {
          title: 'Feed',
          path: '/feed',
          icon: Newspaper,
        },
        {
          title: 'Moderar Comentários',
          path: '/feed/moderacao',
          icon: MessageSquareWarning,
          contador: 'feed_moderacao',
        },
      ],
    },
    {
      groupTitle: 'Professor AVA',
      items: [
        {
          title: 'Editor de Cursos AVA',
          path: '/professor/ava',
          icon: Layers,
          somenteProfessorEad: true,
        },
      ],
    },
  ],

  aluno: [
    {
      groupTitle: 'Ambiente do Aluno',
      items: [
        {
          title: 'Meu Perfil',
          path: '/aluno/perfil',
          icon: UserRound,
        },
        {
          title: 'Meu Aprendizado (Dashboard)',
          path: '/aluno/dashboard',
          icon: LayoutDashboard,
        },
        {
          title: 'Sala de Aula Virtual (AVA)',
          path: '/aluno/ava',
          icon: Laptop,
          badge: 'Aulas',
          badgeColor: 'emerald',
          somenteEad: true,
        },
        {
          title: 'Minhas Conquistas',
          path: '/aluno/ava/conquistas',
          icon: Medal,
          somenteEad: true,
        },
        {
          title: 'Ranking do Curso',
          path: '/aluno/ava/ranking',
          icon: Trophy,
          somenteEad: true,
        },
        {
          title: 'Minhas Disciplinas',
          path: '/aluno/disciplinas',
          icon: BookOpen,
        },
        {
          title: 'Aulas ao Vivo',
          path: '/aluno/ao-vivo',
          icon: Radio,
        },
        {
          title: 'Notas & Histórico Unificado',
          path: '/aluno/historico',
          icon: Award,
        },
        {
          title: 'Frequência & Presença',
          path: '/aluno/presenca',
          icon: Clock,
          ocultarEad: true,
        },
        {
          title: 'Central de Estágio',
          path: '/aluno/estagio',
          icon: Briefcase,
          contador: 'estagios',
        },
        {
          // Repositório dos materiais que os professores publicam (atas e avulsos). Aluno EAD usa o AVA.
          title: 'Materiais de Sala de Aula',
          path: '/aluno/materiais',
          icon: FolderOpen,
          ocultarEad: true,
        },
        {
          title: 'Cursos & Matrículas EAD',
          path: '/aluno/compras',
          icon: CreditCard,
          somenteEad: true,
        },
        {
          title: 'Minhas Transferências',
          path: '/aluno/transferencias',
          icon: ArrowLeftRight,
        },
        {
          title: 'Chat',
          path: '/chat',
          icon: MessageSquare,
        },
        {
          title: 'Feed',
          path: '/feed',
          icon: Newspaper,
        },
      ],
    },
  ],
};
