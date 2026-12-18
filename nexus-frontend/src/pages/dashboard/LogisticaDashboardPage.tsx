import React, { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertTriangle, ArrowRight, CalendarRange, CheckCircle2, Clock, History, MapPin, Package, PackageOpen, PackageX,
  RefreshCcw, Timer, Truck,
} from 'lucide-react';
import { useAuthStore } from '@/stores/authStore';
import { Banner, Carregando, Erro, Mini, Secao, StatCard, Vazio, tabela } from '@/components/dashboard/DashboardUI';
import { Distribuicao } from '@/components/dashboard/Distribuicao';
import { AtalhosPeriodo } from '@/components/filters/AtalhosPeriodo';
import { PeriodoFiltros, useFiltrosUrl } from '@/components/filters/PeriodoFiltros';
import { dashboardsApi } from '@/features/dashboards/api';
import { TIPO_PEDIDO, TipoPedido, formatBRL } from '@/features/financeiro/types';
import { DashboardLogistica, PedidoFila, SerieLogistica } from '@/types/dashboards';
import { fmtData, fmtInt } from './admin/formato';
import { LinhaSuave } from '@/components/charts/LinhaSuave';
import { Rosca } from '@/components/charts/Rosca';
import { PainelBlocos } from '@/features/dashboards/blocos/PainelBlocos';

const CHAVES = ['data_inicio', 'data_fim', 'mes', 'semestre', 'ano', 'polo_id', 'escola_id'] as const;
const MOTIVOS: Record<string, string> = {
  disciplina_errada: 'Disciplina errada', mudanca_turma: 'Mudança de turma', livro_defeito: 'Livro com defeito', outro: 'Outro',
};
const dias = (v: number | null | undefined) => (v === null || v === undefined ? '—' : `${new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 1 }).format(v)} dia(s)`);
const destino = (p: PedidoFila) => [p.destino, [p.entrega_cidade, p.entrega_uf].filter(Boolean).join('/')].filter(Boolean).join(' · ') || '—';

export const LogisticaDashboardPage: React.FC = () => {
  const { user } = useAuthStore();
  const { filtros } = useFiltrosUrl();
  const params = useMemo(() => Object.fromEntries(CHAVES.map((k) => [k, filtros[k]])), [filtros]);
  const chave = JSON.stringify(params);
  const [dados, setDados] = useState<DashboardLogistica | null>(null);
  const [erro, setErro] = useState(false);
  const [serie, setSerie] = useState<SerieLogistica[] | null>(null);
  const [versao, setVersao] = useState(0);

  useEffect(() => {
    let vivo = true;
    setDados(null);
    setErro(false);
    dashboardsApi.logistica(params).then((d) => vivo && setDados(d)).catch(() => vivo && setErro(true));
    return () => { vivo = false; };
  }, [chave, versao]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    let vivo = true;
    setSerie(null);
    dashboardsApi.logisticaSerie({ polo_id: params.polo_id, escola_id: params.escola_id })
      .then((d) => vivo && setSerie(d)).catch(() => vivo && setSerie([]));
    return () => { vivo = false; };
  }, [params.polo_id, params.escola_id, versao]);

  const d = dados;
  const carregando = !d && !erro;
  const est = d?.estoque;

  return (
    <div className="max-w-7xl space-y-6">
      <Banner
        titulo={`Painel de logística${user?.nome ? `, ${user.nome}` : ''}`}
        subtitulo="Fila de envio, pedidos em trânsito, prazos, transportadoras, trocas e estoque de livros."
        onRecarregar={() => setVersao((n) => n + 1)}
        carregando={carregando}
      >
        <Link to="/admin/logistica/pendentes" className="flex items-center gap-1.5 rounded-xl bg-nexus-yellow px-4 py-2.5 text-xs font-bold text-ink shadow-lg hover:bg-nexus-yellow-hover">
          <Truck className="h-4 w-4" /> Pendentes de envio
        </Link>
        <Link to="/admin/estoque" className="flex items-center gap-1.5 rounded-xl border border-slate-700 bg-slate-800 px-4 py-2.5 text-xs font-semibold text-slate-200 hover:bg-slate-700">
          <Package className="h-4 w-4 text-nexus-yellow" /> Estoque
        </Link>
      </Banner>

      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="flex items-center gap-2 text-sm text-slate-300">
          <CalendarRange className="h-4 w-4 text-nexus-yellow" />
          {d ? <span><strong className="text-white">{fmtData(d.periodo.inicio)} a {fmtData(d.periodo.fim)}</strong><span className="text-slate-500"> · filas e estoque mostram a situação de hoje</span></span> : 'Carregando período...'}
        </p>
        <AtalhosPeriodo />
      </div>
      <PeriodoFiltros />

      {erro && <Erro>Não foi possível carregar o painel de logística. Tente recarregar.</Erro>}

      <PainelBlocos painel="logistica" blocos={[
        { id: 'kpi_fila', titulo: 'Fila de envio', tamanho: 'M', render: () => (
          <StatCard rotulo="Fila de envio" icone={PackageOpen} carregando={carregando} valor={fmtInt(d?.fila_total)} to="/admin/logistica/pendentes" variante="destaque"
            detalhe={d && <>{fmtInt(d.etiquetas_pendentes)} sem etiqueta · mais antigo há {fmtInt(d.fila_dias_mais_antigo ?? 0)} dia(s)</>} />
        ) },
        { id: 'kpi_fila_7', titulo: 'Na fila há +7 dias', tamanho: 'M', render: () => (
          <StatCard rotulo="Na fila há +7 dias" icone={AlertTriangle} carregando={carregando} valor={fmtInt(d?.fila_mais_7)}
            tom={d?.fila_mais_7 ? 'perigo' : 'bom'} detalhe="contando da data do pagamento" to="/admin/logistica/pendentes" />
        ) },
        { id: 'kpi_transito', titulo: 'Em trânsito', tamanho: 'M', render: () => (
          <StatCard rotulo="Em trânsito" icone={Truck} carregando={carregando} valor={fmtInt(d?.transito_total)} variante="primaria"
            tom={d?.transito_mais_15 ? 'alerta' : 'padrao'} detalhe={d && <>{fmtInt(d.transito_mais_15)} há mais de 15 dias · média {dias(d.transito_dias_medio)}</>} />
        ) },
        { id: 'kpi_entregues', titulo: 'Entregues no período', tamanho: 'M', render: () => (
          <StatCard rotulo="Entregues no período" icone={CheckCircle2} tom="bom" carregando={carregando} valor={fmtInt(d?.entregues)}
            detalhe={d && <>{fmtInt(d.enviados)} enviado(s) · {fmtInt(d.trocas_concluidas)} troca(s) concluída(s)</>} to="/admin/logistica/historico" />
        ) },
        { id: 'kpi_pago_envio', titulo: 'Pagamento → envio', tamanho: 'M', render: () => (
          <StatCard rotulo="Pagamento → envio" icone={Timer} carregando={carregando} valor={dias(d?.dias_pago_envio)}
            detalhe={d && <>mediana {dias(d.mediana_pago_envio)} · entrega em {dias(d.dias_envio_entrega)}</>} />
        ) },
        { id: 'envelhecimento', titulo: 'Envelhecimento da fila', tamanho: 'M', render: () => (
          <Secao icone={Clock} titulo="Envelhecimento da fila" subtitulo="Dias desde o pagamento">
            {!d ? <Carregando /> : (
              <div className="space-y-5">
                <Rosca titulo="Envelhecimento da fila" rotuloCentro="na fila" vazio="Fila vazia." itens={[
                  { rotulo: 'Até 2 dias', valor: d.fila_ate_2, cor: 'rgb(16 185 129)' },
                  { rotulo: '3 a 7 dias', valor: d.fila_3_7, cor: 'rgb(251 191 36)' },
                  { rotulo: 'Mais de 7 dias', valor: d.fila_mais_7, cor: 'rgb(244 63 94)' },
                ]} />
                <div className="grid grid-cols-2 gap-2">
                  <Mini rotulo="Livros" valor={fmtInt(d.fila_livro)} />
                  <Mini rotulo="Kits" valor={fmtInt(d.fila_kit)} />
                  <Mini rotulo="EAD + livro" valor={fmtInt(d.fila_ead_livro)} />
                  <Mini rotulo="Trocas" valor={fmtInt(d.fila_troca)} />
                </div>
              </div>
            )}
          </Secao>
        ) },
        { id: 'mais_antigos', titulo: 'Pedidos mais antigos na fila', tamanho: 'inteiro', tamanhos: ['G', 'inteiro'], render: () => (
          <Secao icone={History} titulo="Pedidos mais antigos na fila" to="/admin/logistica/pendentes" acao="Despachar">
          {!d ? <Carregando /> : d.mais_antigos.length === 0 ? <Vazio>Nenhum pedido aguardando envio.</Vazio> : (
            <div className={tabela.wrap}>
              <table className={tabela.table}>
                <thead><tr><th className={tabela.th}>Pedido</th><th className={tabela.th}>Tipo</th><th className={tabela.th}>Destino</th><th className={tabela.th}>Pago em</th><th className={tabela.th}>Na fila</th></tr></thead>
                <tbody>
                  {d.mais_antigos.map((p) => (
                    <tr key={p.id}>
                      <td className={tabela.td}><Link to="/admin/logistica/pendentes" className="font-semibold text-white hover:text-nexus-yellow">{p.numero}</Link>
                        {p.valor_total !== undefined && <p className="text-[11px] text-slate-500">{formatBRL(p.valor_total)}</p>}</td>
                      <td className={tabela.td}>{TIPO_PEDIDO[p.tipo as TipoPedido] || p.tipo}</td>
                      <td className={`${tabela.td} max-w-[220px] truncate`} title={destino(p)}>{destino(p)}</td>
                      <td className={tabela.td}>{fmtData(p.pago_em || p.criado_em)}</td>
                      <td className={`${tabela.td} font-semibold ${p.dias > 7 ? 'text-rose-300' : p.dias > 2 ? 'text-amber-300' : 'text-emerald-300'}`}>{fmtInt(p.dias)} dia(s)</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Secao>
        ) },
        { id: 'transito_atrasado', titulo: 'Em trânsito há mais de 15 dias', tamanho: 'inteiro', tamanhos: ['G', 'inteiro'], render: () => (
          <Secao icone={AlertTriangle} titulo="Em trânsito há mais de 15 dias" subtitulo="Confirme a entrega ou verifique com a transportadora" to="/admin/logistica/historico?status=enviado" acao="Ver enviados">
          {!d ? <Carregando /> : d.transito_atrasado.length === 0 ? <Vazio>Nenhum pedido em trânsito há mais de 15 dias.</Vazio> : (
          <div className={tabela.wrap}>
            <table className={tabela.table}>
              <thead><tr><th className={tabela.th}>Pedido</th><th className={tabela.th}>Destino</th><th className={tabela.th}>Transportadora</th><th className={tabela.th}>Enviado em</th><th className={tabela.th}>Dias</th></tr></thead>
              <tbody>
                {d.transito_atrasado.map((p) => (
                  <tr key={p.id}>
                    <td className={tabela.td}><span className="font-semibold text-white">{p.numero}</span></td>
                    <td className={`${tabela.td} max-w-[220px] truncate`}>{destino(p)}</td>
                    <td className={tabela.td}>{p.transportadora || '—'}{p.codigo_rastreio && <p className="text-[11px] text-slate-500">{p.codigo_rastreio}</p>}</td>
                    <td className={tabela.td}>{fmtData(p.enviado_em)}</td>
                    <td className={`${tabela.td} font-semibold text-amber-300`}>{fmtInt(p.dias)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          )}
        </Secao>
        ) },
        { id: 'serie', titulo: 'Enviados × entregues', descricao: 'Últimos 12 meses', tamanho: 'inteiro', tamanhos: ['G', 'inteiro'], render: () => (
          serie === null ? <Carregando /> : (
            <LinhaSuave titulo="Enviados × entregues" subtitulo="Últimos 12 meses, pelas datas de envio e de entrega" dados={serie}
              series={[{ chave: 'enviados', rotulo: 'Enviados' }, { chave: 'entregues', rotulo: 'Entregues' }]}
              detalhe={(l) => (Number(l.dias_pago_envio) ? `Pagamento → envio: ${dias(Number(l.dias_pago_envio))}` : null)} />
          )
        ) },
        { id: 'estoque', titulo: 'Estoque de livros e ruptura', tamanho: 'inteiro', tamanhos: ['G', 'inteiro'], render: () => (
          <Secao icone={PackageX} titulo="Estoque de livros e ruptura" subtitulo="Ruptura = livros pedidos na fila de envio acima do saldo em estoque" to="/admin/estoque" acao="Gerenciar estoque">
        {!est ? <Carregando /> : (
          <div className="space-y-4">
            <div className="grid grid-cols-2 gap-3 md:grid-cols-5">
              <Mini rotulo="Títulos" valor={fmtInt(est.titulos)} />
              <Mini rotulo="Unidades em estoque" valor={fmtInt(est.unidades)} />
              <Mini rotulo="Zerados" valor={fmtInt(est.zerados)} tom={est.zerados ? 'alerta' : undefined} />
              <Mini rotulo="Negativos" valor={fmtInt(est.negativos)} tom={est.negativos ? 'perigo' : undefined} detalhe="enviados sem estoque" />
              <Mini rotulo="Baixas no período" valor={fmtInt(est.baixas_periodo)} detalhe="envios e trocas" />
            </div>
            <div className="grid gap-4 lg:grid-cols-2">
              <div>
                <p className="mb-2 text-[11px] font-semibold uppercase text-slate-500">Falta para atender a fila</p>
                {est.ruptura.length === 0 ? <Vazio>O estoque atende toda a fila de envio.</Vazio> : (
                  <div className={tabela.wrap}>
                    <table className={`${tabela.table} min-w-0`}>
                      <thead><tr><th className={tabela.th}>Livro</th><th className={tabela.th}>Pedido</th><th className={tabela.th}>Saldo</th><th className={tabela.th}>Falta</th></tr></thead>
                      <tbody>
                        {est.ruptura.map((r) => (
                          <tr key={r.disciplina_id}>
                            <td className={tabela.td}>{r.nome}{r.sku && <p className="text-[11px] text-slate-500">{r.sku}</p>}</td>
                            <td className={tabela.td}>{fmtInt(r.demanda)}</td>
                            <td className={`${tabela.td} ${r.saldo < 0 ? 'text-rose-300' : ''}`}>{fmtInt(r.saldo)}</td>
                            <td className={`${tabela.td} font-bold text-rose-300`}>{fmtInt(r.falta)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
              <div>
                <p className="mb-2 text-[11px] font-semibold uppercase text-slate-500">Sem saldo</p>
                {est.sem_saldo.length === 0 ? <Vazio>Nenhum livro zerado ou negativo.</Vazio> : (
                  <ul className="max-h-72 space-y-1 overflow-y-auto pr-1">
                    {est.sem_saldo.map((s) => (
                      <li key={s.disciplina_id} className="flex items-center justify-between gap-2 rounded-lg border border-slate-800 bg-slate-950/40 px-3 py-1.5 text-sm">
                        <span className="truncate text-slate-200">{s.nome}</span>
                        <span className={`shrink-0 font-semibold ${s.saldo < 0 ? 'text-rose-300' : 'text-amber-300'}`}>{fmtInt(s.saldo)}</span>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </div>
          </div>
        )}
      </Secao>
        ) },
        { id: 'transportadoras', titulo: 'Transportadoras', tamanho: 'M', render: () => (
          <Secao icone={Truck} titulo="Transportadoras" subtitulo="Envios no período">
          {!d ? <Carregando /> : <Distribuicao vazio="Nenhum envio no período." itens={d.transportadoras.map((t) => ({
            rotulo: t.transportadora, valor: t.envios,
            detalhe: `${fmtInt(t.envios)} envio(s) · ${fmtInt(t.volumes)} vol.${t.peso_g ? ` · ${new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 1 }).format(t.peso_g / 1000)} kg` : ''}`,
          }))} />}
        </Secao>
        ) },
        { id: 'destinos', titulo: 'Principais destinos', tamanho: 'M', render: () => (
          <Secao icone={MapPin} titulo="Principais destinos" subtitulo="Envios no período">
          {!d ? <Carregando /> : <Distribuicao vazio="Nenhum envio no período." itens={d.destinos.map((x) => ({ rotulo: `${x.cidade}/${x.uf}`, valor: x.envios }))} />}
        </Secao>
        ) },
        { id: 'trocas', titulo: 'Trocas por motivo', tamanho: 'M', render: () => (
          <Secao icone={RefreshCcw} titulo="Trocas por motivo" subtitulo="Solicitadas no período">
          {!d ? <Carregando /> : <Distribuicao vazio="Nenhuma troca no período." itens={d.trocas_por_motivo.map((t) => ({
            rotulo: MOTIVOS[t.motivo] || t.motivo, valor: t.trocas, detalhe: `${fmtInt(t.trocas)} troca(s) · ${fmtInt(t.livros)} livro(s)`,
          }))} />}
        </Secao>
        ) },
        { id: 'atalhos', titulo: 'Atalhos', tamanho: 'inteiro', tamanhos: ['G', 'inteiro'], render: () => (
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        {[
          { to: '/admin/logistica/pendentes', rotulo: 'Pendentes de envio', icone: Truck },
          { to: '/admin/logistica/historico', rotulo: 'Histórico de pedidos', icone: History },
          { to: '/admin/estoque', rotulo: 'Estoque de livros', icone: Package },
        ].map(({ to, rotulo, icone: Icone }) => (
          <Link key={to} to={to} className="flex items-center justify-between rounded-3xl border border-slate-800/70 bg-slate-900 p-5 shadow-sm text-sm font-semibold text-white hover:border-nexus-yellow/40">
            <span className="flex items-center gap-2"><Icone className="h-4 w-4 text-nexus-yellow" /> {rotulo}</span>
            <ArrowRight className="h-4 w-4 text-slate-500" />
          </Link>
        ))}
      </div>
        ) },
      ]} />
    </div>
  );
};
