import React, { useEffect, useMemo, useState } from 'react';
import {
  DndContext, DragEndEvent, KeyboardSensor, PointerSensor, closestCenter, useSensor, useSensors,
} from '@dnd-kit/core';
import { SortableContext, arrayMove, rectSortingStrategy, sortableKeyboardCoordinates, useSortable } from '@dnd-kit/sortable';
import { CSS } from '@dnd-kit/utilities';
import { Eye, EyeOff, GripVertical, LayoutGrid, Loader2, Plus, RotateCcw, Save, X } from 'lucide-react';
import { Modal } from '@/components/dashboard/DashboardUI';
import { ItemLayout, Painel, Tamanho, dashboardsApi } from '@/features/dashboards/api';

/**
 * Um bloco da dashboard. Cada página monta a lista com os dados que já carrega: quem não pode ver
 * um bloco não o recebe na lista (`disponivel: false`), então ele nunca aparece no catálogo.
 */
export interface Bloco {
  /** Estável: é o que fica salvo no layout do usuário. */
  id: string;
  titulo: string;
  descricao?: string;
  tamanho: Tamanho;
  /** Tamanhos que o usuário pode escolher; padrão: todos. */
  tamanhos?: Tamanho[];
  disponivel?: boolean;
  render: () => React.ReactNode;
}

const TODOS: Tamanho[] = ['P', 'M', 'G', 'inteiro'];
const ROTULO_TAMANHO: Record<Tamanho, string> = { P: 'Pequeno', M: 'Médio', G: 'Grande', inteiro: 'Largura total' };
const COLUNAS: Record<Tamanho, string> = {
  P: 'md:col-span-6 xl:col-span-3',
  M: 'md:col-span-6 xl:col-span-4',
  G: 'md:col-span-12 xl:col-span-6',
  inteiro: 'md:col-span-12',
};

/**
 * Junta o layout salvo com os blocos disponíveis: ignora ids desconhecidos, proibidos ou repetidos,
 * corrige tamanhos que o bloco não aceita e acrescenta no fim os blocos que o layout ainda não tem.
 */
export const mesclarLayout = (blocos: Bloco[], salvo: ItemLayout[] | null): ItemLayout[] => {
  const porId = new Map(blocos.map((b) => [b.id, b]));
  const vistos = new Set<string>();
  const out: ItemLayout[] = [];
  for (const item of salvo || []) {
    const b = porId.get(item.id);
    if (!b || vistos.has(item.id)) continue;
    vistos.add(item.id);
    out.push({ id: item.id, oculto: !!item.oculto, tamanho: (b.tamanhos || TODOS).includes(item.tamanho) ? item.tamanho : b.tamanho });
  }
  for (const b of blocos) if (!vistos.has(b.id)) out.push({ id: b.id, tamanho: b.tamanho, oculto: false });
  return out;
};

const BlocoEditavel: React.FC<{
  bloco: Bloco; item: ItemLayout; onTamanho: (t: Tamanho) => void; onOcultar: () => void;
}> = ({ bloco, item, onTamanho, onOcultar }) => {
  const { attributes, listeners, setNodeRef, transform, transition, isDragging } = useSortable({ id: item.id });
  return (
    <div
      ref={setNodeRef}
      style={{ transform: CSS.Translate.toString(transform), transition }}
      className={`${COLUNAS[item.tamanho]} relative min-w-0 rounded-3xl outline-dashed outline-2 outline-offset-2 outline-nexus-yellow/50 ${isDragging ? 'z-20 opacity-80 shadow-2xl' : ''}`}
    >
      <div className="absolute inset-x-2 top-2 z-10 flex flex-wrap items-center gap-1.5 rounded-2xl border border-slate-700 bg-slate-950/95 p-1.5 shadow-lg">
        <button type="button" {...attributes} {...listeners} aria-label={`Mover ${bloco.titulo}`}
          className="cursor-grab rounded-xl p-1.5 text-slate-300 hover:bg-slate-800 active:cursor-grabbing">
          <GripVertical className="h-4 w-4" />
        </button>
        <span className="min-w-0 flex-1 truncate text-xs font-semibold text-white">{bloco.titulo}</span>
        <div className="flex rounded-xl bg-slate-900 p-0.5" role="group" aria-label="Tamanho">
          {(bloco.tamanhos || TODOS).map((t) => (
            <button key={t} type="button" onClick={() => onTamanho(t)} title={ROTULO_TAMANHO[t]} aria-pressed={item.tamanho === t}
              className={`rounded-lg px-2 py-1 text-[11px] font-bold ${item.tamanho === t ? 'bg-nexus-yellow text-ink' : 'text-slate-400 hover:text-white'}`}>
              {t === 'inteiro' ? '100%' : t}
            </button>
          ))}
        </div>
        <button type="button" onClick={onOcultar} aria-label={`Ocultar ${bloco.titulo}`} title="Ocultar"
          className="rounded-xl p-1.5 text-slate-300 hover:bg-slate-800 hover:text-rose-300">
          <EyeOff className="h-4 w-4" />
        </button>
      </div>
      {/* Conteúdo só de visualização enquanto edita: cliques não navegam. */}
      <div className="pointer-events-none h-full select-none opacity-60 [&>*]:h-full" aria-hidden>{bloco.render()}</div>
    </div>
  );
};

interface Props {
  painel: Painel;
  blocos: Bloco[];
}

/** Grade de blocos da dashboard, com o modo "Personalizar" (mostrar, ocultar, reordenar e redimensionar). */
export const PainelBlocos: React.FC<Props> = ({ painel, blocos: todos }) => {
  const blocos = useMemo(() => todos.filter((b) => b.disponivel !== false), [todos]);
  const porId = useMemo(() => new Map(blocos.map((b) => [b.id, b])), [blocos]);
  // `undefined` = carregando; `null` = sem layout salvo (vale o padrão).
  const [salvo, setSalvo] = useState<ItemLayout[] | null | undefined>(undefined);
  const [rascunho, setRascunho] = useState<ItemLayout[] | null>(null);
  const [catalogo, setCatalogo] = useState(false);
  const [salvando, setSalvando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);

  useEffect(() => {
    let vivo = true;
    dashboardsApi.layout.obter(painel)
      .then((l) => vivo && setSalvo(l?.itens ?? null))
      .catch(() => vivo && setSalvo(null)); // sem layout salvo, o padrão continua funcionando
    return () => { vivo = false; };
  }, [painel]);

  const layout = useMemo(() => mesclarLayout(blocos, salvo ?? null), [blocos, salvo]);
  const editando = rascunho !== null;
  const itens = rascunho ?? layout;
  const alterado = editando && JSON.stringify(rascunho) !== JSON.stringify(layout);

  const sensores = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: 5 } }),
    useSensor(KeyboardSensor, { coordinateGetter: sortableKeyboardCoordinates }),
  );

  const mudar = (id: string, parcial: Partial<ItemLayout>) =>
    setRascunho((r) => (r || layout).map((i) => (i.id === id ? { ...i, ...parcial } : i)));
  const aoSoltar = ({ active, over }: DragEndEvent) => {
    if (!over || active.id === over.id) return;
    setRascunho((r) => {
      const lista = r || layout;
      return arrayMove(lista, lista.findIndex((i) => i.id === active.id), lista.findIndex((i) => i.id === over.id));
    });
  };
  const cancelar = () => {
    if (alterado && !window.confirm('Descartar as mudanças no layout?')) return;
    setRascunho(null);
    setErro(null);
  };
  const salvar = async () => {
    if (!rascunho) return;
    setSalvando(true);
    setErro(null);
    try {
      // Mantém o que estava salvo para blocos fora do catálogo agora (ex.: módulo desligado), para não perder a escolha.
      const fora = (salvo || []).filter((i) => !porId.has(i.id));
      await dashboardsApi.layout.salvar(painel, [...rascunho, ...fora]);
      setSalvo([...rascunho, ...fora]);
      setRascunho(null);
    } catch {
      setErro('Não foi possível salvar o layout. Tente de novo.');
    } finally {
      setSalvando(false);
    }
  };
  const restaurar = async () => {
    if (!window.confirm('Voltar este painel ao layout padrão?')) return;
    setSalvando(true);
    setErro(null);
    try {
      await dashboardsApi.layout.restaurar(painel);
      setSalvo(null);
      setRascunho(null);
      setCatalogo(false);
    } catch {
      setErro('Não foi possível restaurar o padrão. Tente de novo.');
    } finally {
      setSalvando(false);
    }
  };

  if (salvo === undefined) return <div className="flex justify-center py-10"><Loader2 className="h-5 w-5 animate-spin text-nexus-yellow" aria-label="Carregando painel" /></div>;

  const ocultos = itens.filter((i) => i.oculto);
  const botao = 'inline-flex items-center gap-1.5 rounded-full px-4 py-2 text-xs font-semibold';

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-end gap-2">
        {erro && <p role="alert" className="mr-auto text-sm text-rose-300">{erro}</p>}
        {editando ? (
          <>
            <span className="mr-auto text-sm text-slate-400">Arraste para reordenar, escolha o tamanho ou oculte blocos.</span>
            <button type="button" onClick={() => setCatalogo(true)} className={`${botao} bg-slate-800 text-slate-200 hover:bg-slate-700`}>
              <Plus className="h-4 w-4" /> Adicionar bloco{ocultos.length ? ` (${ocultos.length})` : ''}
            </button>
            <button type="button" onClick={cancelar} className={`${botao} bg-slate-800 text-slate-200 hover:bg-slate-700`}>
              <X className="h-4 w-4" /> Cancelar
            </button>
            <button type="button" onClick={salvar} disabled={salvando} className={`${botao} bg-nexus-yellow text-ink hover:bg-nexus-yellow-hover disabled:opacity-60`}>
              {salvando ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4" />} Salvar layout
            </button>
          </>
        ) : (
          <button type="button" onClick={() => setRascunho(layout)} className={`${botao} bg-slate-800 text-slate-200 hover:bg-slate-700`}>
            <LayoutGrid className="h-4 w-4" /> Personalizar
          </button>
        )}
      </div>

      {editando ? (
        <DndContext sensors={sensores} collisionDetection={closestCenter} onDragEnd={aoSoltar}>
          <SortableContext items={itens.filter((i) => !i.oculto).map((i) => i.id)} strategy={rectSortingStrategy}>
            <div className="grid grid-cols-1 gap-4 md:grid-cols-12">
              {itens.filter((i) => !i.oculto).map((i) => (
                <BlocoEditavel key={i.id} bloco={porId.get(i.id)!} item={i}
                  onTamanho={(t) => mudar(i.id, { tamanho: t })} onOcultar={() => mudar(i.id, { oculto: true })} />
              ))}
            </div>
          </SortableContext>
        </DndContext>
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-12">
          {itens.filter((i) => !i.oculto).map((i) => (
            <div key={i.id} className={`${COLUNAS[i.tamanho]} min-w-0 [&>*]:h-full`}>{porId.get(i.id)!.render()}</div>
          ))}
        </div>
      )}

      {catalogo && (
        <Modal titulo="Blocos deste painel" largura="max-w-2xl" onFechar={() => setCatalogo(false)}>
          <ul className="space-y-2">
            {(rascunho ?? layout).map((i) => {
              const b = porId.get(i.id)!;
              return (
                <li key={i.id} className="flex items-center justify-between gap-3 rounded-2xl border border-slate-800 bg-slate-950/60 p-3">
                  <div className="min-w-0">
                    <p className="font-semibold text-white">{b.titulo}</p>
                    {b.descricao && <p className="text-xs text-slate-500">{b.descricao}</p>}
                  </div>
                  <button type="button" onClick={() => mudar(i.id, { oculto: !i.oculto })}
                    className={`${botao} shrink-0 ${i.oculto ? 'bg-nexus-yellow text-ink' : 'bg-slate-800 text-slate-300'}`}>
                    {i.oculto ? <><Eye className="h-4 w-4" /> Mostrar</> : <><EyeOff className="h-4 w-4" /> Ocultar</>}
                  </button>
                </li>
              );
            })}
          </ul>
          <div className="mt-4 flex justify-between gap-2 border-t border-slate-800 pt-4">
            <button type="button" onClick={restaurar} disabled={salvando} className={`${botao} bg-slate-800 text-slate-300 hover:text-white`}>
              <RotateCcw className="h-4 w-4" /> Restaurar padrão
            </button>
            <button type="button" onClick={() => setCatalogo(false)} className={`${botao} bg-nexus-yellow text-ink`}>Pronto</button>
          </div>
        </Modal>
      )}
    </div>
  );
};
