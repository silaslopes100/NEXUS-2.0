import React, { useEffect, useState } from 'react';
import { NavLink, useLocation, useNavigate } from 'react-router-dom';
import { dashboardDoPerfil, normalizeUserRole, useAuthStore } from '@/stores/authStore';
import { menuByRole, MenuItem, MenuGroup } from '@/components/navigation/menuConfig';
import { NexusLogo, useIconeDaMarca } from '@/components/brand/NexusLogo';
import { rotaDisponivel } from '@/lib/modulos';
import { useMarca, useModuloAtivoFn } from '@/stores/instalacaoStore';
import { UserRole } from '@/types/auth';
import { opcoesDePerfil, OpcaoPerfil } from '@/lib/perfisAtivos';
import {
  LogOut,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  BookOpen,
  School,
  ArrowLeftRight,
  GraduationCap,
} from 'lucide-react';
import { authApi } from '@/features/auth/api';
import { UsuarioAvatarProprio } from '@/components/layout/UsuarioAvatarProprio';
import { estagiosApi } from '@/features/estagios/api';
import { feedApi } from '@/features/comunicacao/api';

const INTERVALO_CONTADORES_MS = 60_000;

/**
 * Contadores numéricos do menu (por caminho): solicitações de estágio em análise (Admin),
 * avaliações de estágio ainda não vistas (Aluno) e comentários do feed aguardando moderação
 * (Admin: todos; demais publicadores: os das próprias publicações). Atualiza a cada 60 s e no evento
 * `nexus:contadores-menu`, disparado pelas telas depois de uma ação.
 */
const useContadoresMenu = (perfil: UserRole, comAreaAluno: boolean, ativo: boolean) => {
  const [contadores, setContadores] = useState<Record<string, number>>({});
  useEffect(() => {
    if (!ativo) return;
    let vivo = true;
    const atualizar = () => {
      if (document.hidden) return;
      if (perfil === 'admin') {
        estagiosApi.resumoAdmin()
          .then((r) => vivo && setContadores((c) => ({ ...c, '/admin/estagios': r.pendentes })))
          .catch(() => undefined);
      }
      // Moderação do Feed: só o Admin.
      if (perfil === 'admin') {
        feedApi.resumoModeracao()
          .then((r) => vivo && setContadores((c) => ({ ...c, '/admin/feed/moderacao': r.pendentes })))
          .catch(() => undefined);
      }
      if (perfil === 'aluno' || comAreaAluno) {
        estagiosApi.resumoAluno()
          .then((r) => vivo && setContadores((c) => ({ ...c, '/aluno/estagio': r.pendentes })))
          .catch(() => undefined);
      }
    };
    atualizar();
    const id = window.setInterval(atualizar, INTERVALO_CONTADORES_MS);
    window.addEventListener('nexus:contadores-menu', atualizar);
    return () => {
      vivo = false;
      window.clearInterval(id);
      window.removeEventListener('nexus:contadores-menu', atualizar);
    };
  }, [perfil, comAreaAluno, ativo]);
  return contadores;
};

interface SidebarProps {
  isMobileOpen?: boolean;
  onCloseMobile?: () => void;
  /** Menu recolhido no desktop (o estado mora no AppLayout, que ajusta o espaçamento do conteúdo). */
  recolhido?: boolean;
  onAlternarRecolhido?: () => void;
}

export const Sidebar: React.FC<SidebarProps> = ({
  isMobileOpen = false,
  onCloseMobile,
  recolhido = false,
  onAlternarRecolhido,
}) => {
  const navigate = useNavigate();
  const location = useLocation();
  const { user, perfil, logout, refreshToken, viaLicenca, setPerfilAtivo, setUser } = useAuthStore();
  // Na gaveta do celular o menu aparece sempre completo.
  const collapsed = recolhido && !isMobileOpen;

  // Gaveta aberta no celular: trava a rolagem do fundo, fecha com Esc e com um deslize para a esquerda.
  useEffect(() => {
    if (!isMobileOpen) return;
    const anterior = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    const aoTeclar = (e: KeyboardEvent) => { if (e.key === 'Escape') onCloseMobile?.(); };
    window.addEventListener('keydown', aoTeclar);
    return () => {
      document.body.style.overflow = anterior;
      window.removeEventListener('keydown', aoTeclar);
    };
  }, [isMobileOpen, onCloseMobile]);
  const [toqueX, setToqueX] = useState<number | null>(null);
  const [areaAlunoAberta, setAreaAlunoAberta] = useState(() =>
    location.pathname.startsWith('/aluno/')
  );
  const [areaEscolaAberta, setAreaEscolaAberta] = useState(() =>
    location.pathname.startsWith('/escola/')
  );
  const [areaProfessorAberta, setAreaProfessorAberta] = useState(false);

  const activeRole: UserRole =
    normalizeUserRole(perfil?.nome || user?.perfil?.nome) || 'aluno';

  // Entrou pelo número da licença: só a prova e as notas (sem perfil, compras etc.).
  const ROTAS_LICENCA = ['/aluno/disciplinas', '/aluno/historico'];
  // Itens do AVA (somenteEad) só aparecem para o aluno EAD.
  const alunoEad = !!user?.aluno_ead && !user?.tambem_aluno;
  // Editor do AVA (somenteProfessorEad) só para o professor EAD.
  const professorEad = user?.professor_tipo === 'ead';
  // Itens de módulos não contratados nesta instalação somem do menu.
  const moduloAtivo = useModuloAtivoFn();
  const marca = useMarca();
  const iconeMarca = useIconeDaMarca();
  const menuBase: MenuGroup[] = (menuByRole[activeRole] || menuByRole.aluno)
    .map((group) => ({
      ...group,
      items: group.items.filter(
        (item) =>
          (!item.somenteEad || alunoEad) &&
          !(item.ocultarEad && alunoEad) &&
          (!item.somenteProfessorEad || professorEad) &&
          !(item.ocultarProfessorEad && professorEad) &&
          rotaDisponivel(item.path, moduloAtivo),
      ),
    }))
    .filter((group) => group.items.length > 0);
  const menuGroups: MenuGroup[] = viaLicenca
    ? menuBase
        .map((group) => ({ ...group, items: group.items.filter((item) => ROTAS_LICENCA.includes(item.path)) }))
        .filter((group) => group.items.length > 0)
    : menuBase;

  // Chat e Mural já existem nos menus de Polo e Escola; aqui entram só as telas próprias do aluno.
  const itensAreaAluno: MenuItem[] = user?.tambem_aluno
    ? menuByRole.aluno.flatMap((group) => group.items).filter((item) => item.path.startsWith('/aluno/') && !item.somenteEad && rotaDisponivel(item.path, moduloAtivo))
    : [];

  // Usuário Polo que também atua como Escola: um atalho para o painel de cada escola extra.
  const escolasExtras = user?.tambem_escola && !viaLicenca ? user.escolas_extras ?? [] : [];

  // Usuário com mais de um perfil (polo, escola, professor, admin): alterna o perfil ativo. O backend só
  // aceita um papel que o usuário possui e passa a valer o polo/escola dele.
  const opcoesPerfil = viaLicenca ? [] : opcoesDePerfil(user);
  const [trocandoPerfil, setTrocandoPerfil] = useState(false);
  const alternarPerfil = async (opcao: OpcaoPerfil, destino?: string) => {
    const anterior = useAuthStore.getState().perfilAtivo;
    setTrocandoPerfil(true);
    setPerfilAtivo(opcao.chave);
    try {
      const me = await authApi.getMe();
      setUser(me);
      onCloseMobile?.();
      navigate(destino ?? dashboardDoPerfil(me.perfil?.nome), { replace: true });
    } catch {
      setPerfilAtivo(anterior);
    } finally {
      setTrocandoPerfil(false);
    }
  };

  // Polo/Escola/Admin que também é professor: as telas do docente numa seção do próprio menu. O clique troca
  // o perfil ativo para professor (as telas só filtram pelas turmas dele nesse perfil) e abre a tela escolhida.
  // Itens só do professor EAD ficam de fora: o tipo do professor só é conhecido dentro do modo professor.
  const opcaoProfessor = activeRole !== 'professor' ? opcoesPerfil.find((o) => o.chave === 'professor') : undefined;
  const itensAreaProfessor: MenuItem[] = opcaoProfessor
    ? menuByRole.professor
        .flatMap((group) => group.items)
        .filter((item) => item.path.startsWith('/professor/') && !item.somenteProfessorEad && rotaDisponivel(item.path, moduloAtivo))
    : [];
  // Com a seção visível, o botão "Entrar como Professor" seria repetido.
  const opcoesTroca = itensAreaProfessor.length ? opcoesPerfil.filter((o) => o !== opcaoProfessor) : opcoesPerfil;

  const contadores = useContadoresMenu(activeRole, !!user?.tambem_aluno, !!user && !viaLicenca);

  const handleLogout = async () => {
    try {
      await authApi.logout(refreshToken);
    } catch (e) {
      // Limpeza local mesmo se a requisição falhar
    }
    // Vai para a página inicial antes de limpar a sessão: assim os guards não guardam a tela atual como
    // "rota pretendida" (o próximo usuário, de outro perfil, cairia nela com "Acesso Não Autorizado").
    navigate('/inicio', { replace: true, state: null });
    logout();
  };

  const renderBadge = (item: MenuItem) => {
    const total = item.contador ? contadores[item.path] || 0 : 0;
    if (total > 0) {
      return (
        <span className="min-w-[20px] rounded-full bg-amber-500 px-1.5 py-0.5 text-center text-[10px] font-bold text-slate-950">
          {total > 99 ? '99+' : total}
        </span>
      );
    }
    if (!item.badge) return null;
    const colorClasses = {
      yellow: 'bg-nexus-yellow/20 text-nexus-yellow border-nexus-yellow/30',
      blue: 'bg-blue-500/20 text-blue-400 border-blue-500/30',
      emerald: 'bg-emerald-500/20 text-emerald-400 border-emerald-500/30',
      purple: 'bg-purple-500/20 text-purple-300 border-purple-500/30',
      slate: 'bg-slate-800 text-slate-400 border-slate-700',
    };
    const c = item.badgeColor ? colorClasses[item.badgeColor] : colorClasses.slate;
    return (
      <span className={`text-[10px] font-semibold px-2 py-0.5 rounded-full border ${c}`}>
        {item.badge}
      </span>
    );
  };

  const renderMenuItem = (item: MenuItem) => {
    const Icon = item.icon;
    return (
      <NavLink
        key={item.path}
        to={item.path}
        onClick={onCloseMobile}
        className={({ isActive }) =>
          `group flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm font-medium transition-all duration-150 relative ${
            isActive
              ? 'bg-nexus-blue/15 text-white border border-nexus-blue/40 shadow-sm'
              : 'text-slate-400 hover:text-slate-100 hover:bg-slate-900/80 border border-transparent'
          } ${collapsed ? 'justify-center px-0' : ''}`
        }
        title={collapsed ? item.title : undefined}
      >
        {({ isActive }) => (
          <>
            {isActive && (
              <div className="absolute left-0 top-1.5 bottom-1.5 w-1 bg-nexus-yellow rounded-r-full" />
            )}
            {collapsed && item.contador && (contadores[item.path] || 0) > 0 && (
              <span className="absolute right-3 top-1.5 h-2 w-2 rounded-full bg-amber-400" />
            )}
            <Icon
              className={`w-4 h-4 shrink-0 transition-colors ${
                isActive
                  ? 'text-nexus-yellow'
                  : 'text-slate-400 group-hover:text-slate-200'
              }`}
            />
            {!collapsed && (
              <div className="flex-1 flex items-center justify-between overflow-hidden">
                <span className="truncate">{item.title}</span>
                {renderBadge(item)}
              </div>
            )}
          </>
        )}
      </NavLink>
    );
  };

  return (
    <>
      {/* Mobile Backdrop */}
      {isMobileOpen && (
        <div
          onClick={onCloseMobile}
          className="fixed inset-0 bg-black/70 backdrop-blur-sm z-40 lg:hidden"
        />
      )}

      {/* Sidebar Container */}
      <aside
        onTouchStart={(e) => isMobileOpen && setToqueX(e.touches[0].clientX)}
        onTouchEnd={(e) => {
          if (toqueX !== null && toqueX - e.changedTouches[0].clientX > 60) onCloseMobile?.();
          setToqueX(null);
        }}
        className={`fixed top-0 left-0 bottom-0 z-50 flex max-w-[85vw] flex-col glass-panel border-r border-slate-800/80 pb-safe pt-safe transition-all duration-300 ease-in-out ${
          collapsed ? 'w-20' : 'w-72'
        } ${
          isMobileOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'
        }`}
      >
        {/* Top Header & Brand */}
        <div className="h-20 flex items-center justify-between px-5 border-b border-slate-800/80 bg-slate-950/40">
          {!collapsed ? (
            <div className="flex items-center gap-2 overflow-hidden">
              <NexusLogo size="sm" />
            </div>
          ) : (
            <div className="w-full flex justify-center">
              <img src={iconeMarca} alt={marca.nome_curto} draggable={false} className="h-9 w-9 rounded-lg" />
            </div>
          )}

          <button
            onClick={() => onAlternarRecolhido?.()}
            className="hidden lg:flex p-1.5 rounded-lg bg-slate-900 border border-slate-800 text-slate-400 hover:text-white hover:bg-slate-800 transition-colors"
            title={collapsed ? 'Expandir menu' : 'Recolher menu'}
          >
            {collapsed ? <ChevronRight className="w-4 h-4" /> : <ChevronLeft className="w-4 h-4" />}
          </button>
        </div>

        {/* Navigation Menu List */}
        <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-6 custom-scrollbar">
          {menuGroups.map((group, gIdx) => (
            <div key={gIdx} className="space-y-1">
              {group.groupTitle && !collapsed && (
                <div className="px-3 pb-1 text-[11px] font-bold uppercase tracking-wider text-slate-500">
                  {group.groupTitle}
                </div>
              )}

              {group.items.map(renderMenuItem)}
            </div>
          ))}

          {escolasExtras.length > 0 && (
            <div className="space-y-1 border-t border-slate-800/80 pt-4">
              <button
                type="button"
                aria-expanded={areaEscolaAberta}
                title={collapsed ? 'Área da Escola' : undefined}
                onClick={() => setAreaEscolaAberta((aberta) => !aberta)}
                className={`flex w-full items-center gap-3 rounded-xl border border-emerald-500/30 bg-emerald-500/10 px-3.5 py-2.5 text-sm font-semibold text-emerald-300 transition-colors hover:bg-emerald-500/20 ${
                  collapsed ? 'justify-center px-0' : ''
                }`}
              >
                <School className="w-4 h-4 shrink-0" />
                {!collapsed && (
                  <>
                    <span className="flex-1 truncate text-left">Área da Escola</span>
                    <ChevronDown
                      className={`w-4 h-4 shrink-0 transition-transform ${areaEscolaAberta ? 'rotate-180' : ''}`}
                    />
                  </>
                )}
              </button>
              {areaEscolaAberta &&
                escolasExtras.map((escola, i) => {
                  const ativa =
                    location.pathname === '/escola/dashboard' &&
                    (new URLSearchParams(location.search).get('escola') === escola.id ||
                      (!new URLSearchParams(location.search).get('escola') && i === 0));
                  return (
                    <NavLink
                      key={escola.id}
                      to={`/escola/dashboard?escola=${escola.id}`}
                      onClick={onCloseMobile}
                      title={collapsed ? escola.nome || 'Escola' : undefined}
                      className={`group flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm font-medium transition-all duration-150 ${
                        ativa
                          ? 'bg-nexus-blue/15 text-white border border-nexus-blue/40 shadow-sm'
                          : 'text-slate-400 hover:text-slate-100 hover:bg-slate-900/80 border border-transparent'
                      } ${collapsed ? 'justify-center px-0' : ''}`}
                    >
                      <School className="w-4 h-4 shrink-0" />
                      {!collapsed && <span className="truncate">{escola.nome || 'Escola'}</span>}
                    </NavLink>
                  );
                })}
            </div>
          )}

          {opcaoProfessor && itensAreaProfessor.length > 0 && (
            <div className="space-y-1 border-t border-slate-800/80 pt-4">
              <button
                type="button"
                aria-expanded={areaProfessorAberta}
                title={collapsed ? 'Área do Professor' : undefined}
                onClick={() => setAreaProfessorAberta((aberta) => !aberta)}
                className={`flex w-full items-center gap-3 rounded-xl border border-violet-500/30 bg-violet-500/10 px-3.5 py-2.5 text-sm font-semibold text-violet-300 transition-colors hover:bg-violet-500/20 ${
                  collapsed ? 'justify-center px-0' : ''
                }`}
              >
                <GraduationCap className="w-4 h-4 shrink-0" />
                {!collapsed && (
                  <>
                    <span className="flex-1 truncate text-left">Área do Professor</span>
                    <ChevronDown
                      className={`w-4 h-4 shrink-0 transition-transform ${areaProfessorAberta ? 'rotate-180' : ''}`}
                    />
                  </>
                )}
              </button>
              {areaProfessorAberta &&
                itensAreaProfessor.map((item) => {
                  const Icon = item.icon;
                  return (
                    <button
                      key={item.path}
                      type="button"
                      disabled={trocandoPerfil}
                      title={collapsed ? item.title : undefined}
                      onClick={() => alternarPerfil(opcaoProfessor, item.path)}
                      className={`group flex w-full items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm font-medium text-slate-400 hover:text-slate-100 hover:bg-slate-900/80 border border-transparent transition-all duration-150 disabled:opacity-60 ${
                        collapsed ? 'justify-center px-0' : ''
                      }`}
                    >
                      <Icon className="w-4 h-4 shrink-0 text-slate-400 group-hover:text-slate-200" />
                      {!collapsed && <span className="flex-1 truncate text-left">{item.title}</span>}
                    </button>
                  );
                })}
            </div>
          )}

          {opcoesTroca.length > 0 && (
            <div className="space-y-2 border-t border-slate-800/80 pt-4">
              {opcoesTroca.map((opcao) => (
                <button
                  key={opcao.chave ?? 'principal'}
                  type="button"
                  disabled={trocandoPerfil}
                  title={collapsed ? opcao.rotulo : undefined}
                  onClick={() => alternarPerfil(opcao)}
                  className={`flex w-full items-center gap-3 rounded-xl border border-amber-500/30 bg-amber-500/10 px-3.5 py-2.5 text-sm font-semibold text-amber-300 transition-colors hover:bg-amber-500/20 disabled:opacity-60 ${
                    collapsed ? 'justify-center px-0' : ''
                  }`}
                >
                  <ArrowLeftRight className="w-4 h-4 shrink-0" />
                  {!collapsed && <span className="flex-1 truncate text-left">{opcao.rotulo}</span>}
                </button>
              ))}
            </div>
          )}

          {itensAreaAluno.length > 0 && (
            <div className="space-y-1 border-t border-slate-800/80 pt-4">
              <button
                type="button"
                aria-expanded={areaAlunoAberta}
                title={collapsed ? 'Área do Aluno' : undefined}
                onClick={() => setAreaAlunoAberta((aberta) => !aberta)}
                className={`flex w-full items-center gap-3 rounded-xl border border-sky-500/30 bg-sky-500/10 px-3.5 py-2.5 text-sm font-semibold text-sky-300 transition-colors hover:bg-sky-500/20 ${
                  collapsed ? 'justify-center px-0' : ''
                }`}
              >
                <BookOpen className="w-4 h-4 shrink-0" />
                {!collapsed && (
                  <>
                    <span className="flex-1 truncate text-left">Área do Aluno</span>
                    <ChevronDown
                      className={`w-4 h-4 shrink-0 transition-transform ${
                        areaAlunoAberta ? 'rotate-180' : ''
                      }`}
                    />
                  </>
                )}
              </button>
              {areaAlunoAberta && itensAreaAluno.map(renderMenuItem)}
            </div>
          )}
        </nav>

        {/* Bottom Profile & Logout Footer */}
        <div className="p-3 border-t border-slate-800/80 bg-slate-950/40">
          <div
            className={`glass flex items-center gap-3 p-2.5 rounded-xl bg-slate-900/80 border border-slate-800 ${
              collapsed ? 'justify-center p-2' : ''
            }`}
          >
            <UsuarioAvatarProprio
              usuarioId={user?.id}
              fotoUrl={user?.foto_url}
              nome={user?.nome}
              className="w-9 h-9 rounded-lg bg-gradient-to-tr from-nexus-blue-deep to-nexus-blue flex items-center justify-center font-bold text-sm text-on-accent shrink-0 shadow-md"
            />

            {!collapsed && (
              <div className="flex-1 min-w-0">
                <p className="text-xs font-semibold text-white truncate">
                  {user ? `${user.nome} ${user.sobrenome || ''}`.trim() : `Usuário ${marca.nome_curto}`}
                </p>
                <p className="text-[11px] text-slate-400 truncate">
                  {user?.email || 'conectado'}
                </p>
              </div>
            )}

            <button
              onClick={handleLogout}
              className="p-1.5 text-slate-400 hover:text-red-400 hover:bg-red-500/10 rounded-lg transition-colors"
              title="Encerrar sessão"
            >
              <LogOut className="w-4 h-4" />
            </button>
          </div>
        </div>
      </aside>
    </>
  );
};
