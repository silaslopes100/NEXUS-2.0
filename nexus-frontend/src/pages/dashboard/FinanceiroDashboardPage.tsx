import React, { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertOctagon, AlertTriangle, ArrowRight, Banknote, CalendarRange, CircleDollarSign, Clock, CreditCard, FileWarning,
  Hourglass, Landmark, MapPin, Receipt, Settings2, ShoppingCart, TrendingUp, Wallet,
} from 'lucide-react';
import { useAuthStore } from '@/stores/authStore';
import { GraficoBarrasMensal } from '@/components/charts/GraficoBarrasMensal';
import { Banner, Carregando, Erro, Mini, Secao, Vazio, tabela } from '@/components/dashboard/DashboardUI';
import { Distribuicao } from '@/components/dashboard/Distribuicao';
import { AtalhosPeriodo } from '@/components/filters/AtalhosPeriodo';
import { PeriodoFiltros, useFiltrosUrl } from '@/components/filters/PeriodoFiltros';
import { dashboardsApi } from '@/features/dashboards/api';
import { STATUS_PEDIDO, StatusPedido, formatBRL } from '@/features/financeiro/types';
import { DashboardFinanceiro, SerieFinanceira } from '@/types/dashboards';
import { KpiVariacao } from './admin/KpiVariacao';
import { Rosca } from '@/components/charts/Rosca';
import { PainelBlocos } from '@/features/dashboards/blocos/PainelBlocos';
import { fmtData, fmtInt, fmtPct } from './admin/formato';

const CHAVES = ['data_inicio', 'data_fim', 'mes', 'semestre', 'ano', 'polo_id', 'escola_id'] as const;
const MEIOS: Record<string, string> = { BOLETO: 'Boleto', PIX: 'PIX', CREDIT_CARD: 'Cartão de crédito', OUTRO: 'Outro' };
const GATEWAYS: Record<string, string> = { asaas: 'Asaas', pagbank: 'PagBank', mercadopago: 'Mercado Pago', fake: 'Simulado', legado: 'Legado', outro: 'Outro' };
const brlCurto = (v: number) => new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL', notation: v >= 100000 ? 'compact' : 'standard', maximumFractionDigits: v >= 100000 ? 1 : 0 }).format(v);

export const FinanceiroDashboardPage: React.FC = () => {
  const { user } = useAuthStore();
  const { filtros } = useFiltrosUrl();
  const params = useMemo(() => Object.fromEntries(CHAVES.map((k) => [k, filtros[k]])), [filtros]);
  const chave = JSON.stringify(params);
  const [dados, setDados] = useState<DashboardFinanceiro | null>(null);
  const [erro, setErro] = useState(false);
  const [serie, setSerie] = useState<SerieFinanceira[] | null>(null);
  const [versao, setVersao] = useState(0);

  useEffect(() => {
    let vivo = true;
    setDados(null);
    setErro(false);
    dashboardsApi.financeiro(params).then((d) => vivo && setDados(d)).catch(() => vivo && setErro(true));
    return () => { vivo = false; };
  }, [chave, versao]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    let vivo = true;
    setSerie(null);
    dashboardsApi.financeiroSerie({ polo_id: params.polo_id, escola_id: params.escola_id })
      .then((d) => vivo && setSerie(d)).catch(() => vivo && setSerie([]));
    return () => { vivo = false; };
  }, [params.polo_id, params.escola_id, versao]);

  const v = dados?.vendas;
  const cx = dados?.caixa;
  const cr = dados?.contas_a_receber;
  const oc = dados?.ocorrencias;
  const carregando = !dados && !erro;

  return (
    <div className="max-w-7xl space-y-6">
      <Banner
        titulo={`Painel financeiro${user?.nome ? `, ${user.nome}` : ''}`}
        subtitulo="Vendas, caixa, contas a receber, inadimplência e ocorrências de cobrança."
        onRecarregar={() => setVersao((n) => n + 1)}
        carregando={carregando}
      >
        <Link to="/admin/vendas" className="flex items-center gap-1.5 rounded-xl bg-nexus-yellow px-4 py-2.5 text-xs font-bold text-ink shadow-lg hover:bg-nexus-yellow-hover">
          <TrendingUp className="h-4 w-4" /> Vendas
        </Link>
        <Link to="/admin/financeiro" className="flex items-center gap-1.5 rounded-xl border border-slate-700 bg-slate-800 px-4 py-2.5 text-xs font-semibold text-slate-200 hover:bg-slate-700">
          <Receipt className="h-4 w-4 text-nexus-yellow" /> Boletos e pagamentos
        </Link>
      </Banner>

      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="flex items-center gap-2 text-sm text-slate-300">
          <CalendarRange className="h-4 w-4 text-nexus-yellow" />
          {dados ? (
            <span>
              <strong className="text-white">{fmtData(dados.periodo.inicio)} a {fmtData(dados.periodo.fim)}</strong>
              <span className="text-slate-500"> · comparado a {fmtData(dados.periodo_anterior.inicio)} a {fmtData(dados.periodo_anterior.fim)}</span>
            </span>
          ) : 'Carregando período...'}
        </p>
        <AtalhosPeriodo />
      </div>
      <PeriodoFiltros opcaoAlunosEad />

      {erro && <Erro>Não foi possível carregar o painel financeiro. Tente recarregar.</Erro>}

      <PainelBlocos painel="financeiro" blocos={[
        { id: 'kpi_receita', titulo: 'Receita vendida', tamanho: 'M', render: () => (
          <KpiVariacao rotulo="Receita vendida" icone={TrendingUp} carregando={carregando} valor={formatBRL(v?.receita_paga)} variante="destaque"
            variacao={dados?.variacao.receita_paga} detalhe={v ? `${fmtInt(v.pedidos_pagos)} pedido(s) pago(s) · data do pedido` : undefined} to="/admin/vendas" />
        ) },
        { id: 'kpi_recebido', titulo: 'Recebido no caixa', tamanho: 'M', render: () => (
          <KpiVariacao rotulo="Recebido no caixa" icone={Banknote} carregando={carregando} valor={formatBRL(cx?.recebido)}
            variacao={dados?.variacao.recebido} detalhe={cx ? `${fmtInt(cx.pagamentos)} pagamento(s) · data do pagamento` : undefined} />
        ) },
        { id: 'kpi_a_receber', titulo: 'A receber', tamanho: 'M', render: () => (
          <KpiVariacao rotulo="A receber" icone={Wallet} carregando={carregando} valor={formatBRL(cr?.total_aberto)} variante="primaria"
            detalhe={cr ? `${fmtInt(cr.cobrancas_abertas)} cobrança(s) em aberto hoje` : undefined} to="/admin/financeiro?status=pendente" />
        ) },
        { id: 'kpi_vencido', titulo: 'Vencido', tamanho: 'M', render: () => (
          <KpiVariacao rotulo="Vencido" icone={AlertTriangle} carregando={carregando} valor={formatBRL(cr?.vencido_total)}
            detalhe={dados ? `Inadimplência ${fmtPct(dados.inadimplencia_pct)} · ${fmtInt(cr?.cobrancas_vencidas)} cobrança(s)` : undefined} to="/admin/financeiro?status=vencido" />
        ) },
        { id: 'kpi_ticket', titulo: 'Ticket médio', tamanho: 'M', render: () => (
          <KpiVariacao rotulo="Ticket médio" icone={ShoppingCart} carregando={carregando} valor={formatBRL(v?.ticket_medio)}
            variacao={dados?.variacao.ticket_medio} detalhe={v ? `${fmtInt(v.licencas_vendidas)} licença(s) · ${fmtInt(v.livros_vendidos)} livro(s)` : undefined} />
        ) },
        { id: 'receita_tipo', titulo: 'Receita por tipo de venda', tamanho: 'M', render: () => (
          <Secao icone={TrendingUp} titulo="Receita por tipo" subtitulo="Pedidos pagos, pela data do pedido">
            {!v ? <Carregando /> : (
              <Rosca titulo="Receita por tipo de venda" formatar={brlCurto} itens={[
                { rotulo: 'Kits', valor: v.receita_kits ?? 0, detalhe: formatBRL(v.receita_kits ?? 0) },
                { rotulo: 'Livros', valor: v.receita_livros ?? 0, detalhe: formatBRL(v.receita_livros ?? 0) },
                { rotulo: 'Licenças', valor: v.receita_licencas ?? 0, detalhe: formatBRL(v.receita_licencas ?? 0) },
                { rotulo: `EAD (${fmtInt(v.vendas_ead)} venda(s))`, valor: v.receita_ead ?? 0, detalhe: formatBRL(v.receita_ead ?? 0) },
              ]} />
            )}
          </Secao>
        ) },
        { id: 'serie', titulo: 'Vendido × recebido × vencido', descricao: 'Últimos 12 meses', tamanho: 'inteiro', tamanhos: ['G', 'inteiro'], render: () => (
          serie === null ? <Carregando /> : (
            <GraficoBarrasMensal
              titulo="Vendido × recebido × vencido"
              subtitulo="Últimos 12 meses · vendido pela data do pedido, recebido pela data do pagamento, vencido pela data de vencimento"
              dados={serie}
              series={[{ chave: 'vendido', rotulo: 'Vendido' }, { chave: 'recebido', rotulo: 'Recebido' }, { chave: 'vencido', rotulo: 'Vencido' }]}
              formatar={brlCurto}
            />
          )
        ) },
        { id: 'contas_receber', titulo: 'Contas a receber por vencimento', tamanho: 'G', render: () => (
          <Secao icone={Hourglass} titulo="Contas a receber por vencimento" subtitulo="Cobranças em aberto hoje" to="/admin/financeiro" acao="Ver cobranças">
          {!cr ? <Carregando /> : (
            <div className="space-y-4">
              <div className="grid grid-cols-3 gap-2">
                <Mini rotulo="Vencido 1–30 dias" valor={formatBRL(cr.vencido_1_30)} tom={cr.vencido_1_30 ? 'alerta' : undefined} />
                <Mini rotulo="Vencido 31–60" valor={formatBRL(cr.vencido_31_60)} tom={cr.vencido_31_60 ? 'perigo' : undefined} />
                <Mini rotulo="Vencido +60" valor={formatBRL(cr.vencido_60_mais)} tom={cr.vencido_60_mais ? 'perigo' : undefined} />
              </div>
              <div className="grid grid-cols-3 gap-2">
                <Mini rotulo="Vence em 7 dias" valor={formatBRL(cr.a_vencer_7)} />
                <Mini rotulo="8 a 30 dias" valor={formatBRL(cr.a_vencer_8_30)} />
                <Mini rotulo="Mais de 30 dias" valor={formatBRL(cr.a_vencer_30_mais)} />
              </div>
            </div>
          )}
        </Secao>
        ) },
        { id: 'caixa', titulo: 'Caixa do período', tamanho: 'G', render: () => (
          <Secao icone={CircleDollarSign} titulo="Caixa do período" subtitulo="Pela data em que o pagamento entrou">
          {!cx ? <Carregando /> : (
            <div className="space-y-4">
              <div className="grid grid-cols-3 gap-2">
                <Mini rotulo="Recebido" valor={formatBRL(cx.recebido)} tom="bom" />
                <Mini rotulo="Taxas de gateway" valor={formatBRL(cx.taxas_gateway)} detalhe="só Asaas informa" />
                <Mini rotulo="Prazo médio" valor={cx.dias_medio_pagamento === null ? '—' : `${cx.dias_medio_pagamento} dia(s)`} detalhe="da cobrança ao pagamento" />
              </div>
              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <p className="mb-2 flex items-center gap-1 text-[11px] font-semibold uppercase text-slate-500"><CreditCard className="h-3.5 w-3.5" /> Por meio</p>
                  <Distribuicao itens={cx.por_meio.map((m) => ({ rotulo: MEIOS[m.chave] || m.chave, valor: m.valor, detalhe: `${formatBRL(m.valor)} · ${m.qtd}` }))} vazio="Nenhum recebimento." />
                </div>
                <div>
                  <p className="mb-2 flex items-center gap-1 text-[11px] font-semibold uppercase text-slate-500"><Landmark className="h-3.5 w-3.5" /> Por gateway</p>
                  <Distribuicao itens={cx.por_gateway.map((g) => ({ rotulo: GATEWAYS[g.chave] || g.chave, valor: g.valor, detalhe: `${formatBRL(g.valor)} · ${g.qtd}` }))} vazio="Nenhum recebimento." />
                </div>
              </div>
            </div>
          )}
        </Secao>
        ) },
        { id: 'pedidos_status', titulo: 'Pedidos por status', tamanho: 'G', render: () => (
          <Secao icone={Receipt} titulo="Pedidos por status" subtitulo="Pedidos criados no período" to="/admin/pedidos" acao="Ver pedidos">
          {!v ? <Carregando /> : (
            <Distribuicao itens={v.por_status.map((s) => ({
              rotulo: STATUS_PEDIDO[s.status as StatusPedido]?.label || s.status,
              valor: s.pedidos,
              detalhe: `${fmtInt(s.pedidos)} · ${formatBRL(s.valor)}`,
              tom: s.status === 'cancelado' ? 'perigo' : s.status === 'aguardando_pagamento' ? 'alerta' : 'padrao',
            }))} />
          )}
        </Secao>
        ) },
        { id: 'top_polos', titulo: 'Polos que mais compraram', tamanho: 'G', render: () => (
          <Secao icone={Landmark} titulo="Polos que mais compraram" subtitulo="Receita paga no período">
          {!v ? <Carregando /> : v.top_polos.length === 0 ? <Vazio>Nenhuma venda paga no período.</Vazio> : (
            <Distribuicao formatar={formatBRL} itens={v.top_polos.map((p) => ({ rotulo: p.polo_nome || 'Sem polo', valor: p.receita, detalhe: `${formatBRL(p.receita)} · ${p.pedidos_pagos} ped.` }))} />
          )}
        </Secao>
        ) },
        { id: 'inadimplentes', titulo: 'Polos inadimplentes', tamanho: 'G', render: () => (
          <Secao icone={AlertOctagon} titulo="Polos inadimplentes" subtitulo="Cobranças vencidas em aberto hoje">
          {!cr ? <Carregando /> : cr.devedores.length === 0 ? <Vazio>Nenhuma cobrança vencida. 👏</Vazio> : (
            <div className={tabela.wrap}>
              <table className={`${tabela.table} min-w-0`}>
                <thead><tr><th className={tabela.th}>Polo</th><th className={tabela.th}>Cobranças</th><th className={tabela.th}>Valor</th><th className={tabela.th}>Vencida desde</th></tr></thead>
                <tbody>
                  {cr.devedores.map((d) => (
                    <tr key={d.polo_id || d.polo_nome}>
                      <td className={tabela.td}>
                        {d.polo_id ? <Link to={`/admin/financeiro?status=vencido&polo_id=${d.polo_id}`} className="font-semibold text-white hover:text-nexus-yellow">{d.polo_nome}</Link> : d.polo_nome}
                      </td>
                      <td className={tabela.td}>{fmtInt(d.cobrancas)}</td>
                      <td className={`${tabela.td} font-semibold text-rose-300`}>{formatBRL(d.valor)}</td>
                      <td className={tabela.td}>{fmtData(d.vencimento_mais_antigo)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Secao>
        ) },
        { id: 'por_uf', titulo: 'Receita por estado', tamanho: 'G', render: () => (
          <Secao icone={MapPin} titulo="Receita por estado" subtitulo="UF de entrega (ou do polo)">
          {!dados ? <Carregando /> : <Distribuicao formatar={formatBRL} itens={dados.por_uf.map((u) => ({ rotulo: u.uf, valor: u.receita, detalhe: `${formatBRL(u.receita)} · ${u.pedidos} ped.` }))} />}
        </Secao>
        ) },
        { id: 'por_disciplina', titulo: 'Disciplinas que mais venderam', tamanho: 'G', render: () => (
          <Secao icone={ShoppingCart} titulo="Disciplinas que mais venderam" subtitulo="Receita dos itens pagos">
          {!dados ? <Carregando /> : <Distribuicao formatar={formatBRL} itens={dados.por_disciplina.map((d) => ({ rotulo: d.nome || 'Item sem disciplina', valor: d.receita, detalhe: `${formatBRL(d.receita)} · ${fmtInt(d.quantidade)} un.` }))} />}
        </Secao>
        ) },
        { id: 'ocorrencias', titulo: 'Ocorrências do período', tamanho: 'G', tamanhos: ['G', 'inteiro'], render: () => (
          <Secao icone={FileWarning} titulo="Ocorrências do período" subtitulo="Cancelamentos, segundas vias, estornos e falhas de integração">
        {!oc ? <Carregando /> : (
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
            <Mini rotulo="Pedidos cancelados" valor={fmtInt(oc.pedidos_cancelados)} detalhe={formatBRL(oc.valor_cancelado)} tom={oc.pedidos_cancelados ? 'alerta' : undefined} />
            <Mini rotulo="Cobranças canceladas" valor={fmtInt(oc.cobrancas_canceladas)} />
            <Mini rotulo="Segundas vias" valor={fmtInt(oc.segundas_vias)} />
            <Mini rotulo="Estornos" valor={fmtInt(oc.estornos)} detalhe={formatBRL(oc.valor_estornado)} tom={oc.estornos ? 'perigo' : undefined} />
            <Mini rotulo="Cobranças com falha" valor={fmtInt(oc.cobrancas_falhas)} tom={oc.cobrancas_falhas ? 'perigo' : undefined} />
            <Mini rotulo="Webhooks com erro" valor={fmtInt(oc.webhooks_erro)} tom={oc.webhooks_erro ? 'perigo' : undefined} detalhe={oc.webhooks_erro ? 'ver Gateways' : undefined} />
          </div>
        )}
      </Secao>
        ) },
        { id: 'atalhos', titulo: 'Atalhos', tamanho: 'inteiro', tamanhos: ['G', 'inteiro'], render: () => (
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {[
          { to: '/admin/vendas', rotulo: 'Vendas', icone: TrendingUp },
          { to: '/admin/financeiro?status=vencido', rotulo: 'Boletos vencidos', icone: Clock },
          { to: '/admin/regras-pagamento', rotulo: 'Regras de pagamento', icone: Settings2 },
          { to: '/admin/gateways', rotulo: 'Gateways', icone: Landmark },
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
