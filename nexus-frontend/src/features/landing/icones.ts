import { Award, BookOpen, CalendarDays, CreditCard, Laptop, type LucideIcon, Star, Trophy, Users } from 'lucide-react';
import type { IconeLanding } from './api';

export const ICONES_LANDING: Record<IconeLanding, { icone: LucideIcon; rotulo: string }> = {
  usuarios: { icone: Users, rotulo: 'Pessoas' },
  calendario: { icone: CalendarDays, rotulo: 'Calendário' },
  pagamento: { icone: CreditCard, rotulo: 'Pagamento' },
  trofeu: { icone: Trophy, rotulo: 'Troféu' },
  livro: { icone: BookOpen, rotulo: 'Livro' },
  online: { icone: Laptop, rotulo: 'Online' },
  certificado: { icone: Award, rotulo: 'Certificado' },
  estrela: { icone: Star, rotulo: 'Estrela' },
};
