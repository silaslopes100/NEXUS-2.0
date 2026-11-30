import React, { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { AlertTriangle, ImageUp, Loader2, Lock, Save, XCircle } from 'lucide-react';
import { api, Catalogo, Cliente, DadosConfig, VersaoConfig } from '@/lib/api';
import { desligarModulo, edicaoDe, errosSelecao, ligarModulo, NOMES_PERFIS, perfisValidos } from '@/lib/catalogo';
import { avisosDeContraste } from '@/lib/contraste';
import { hexValido } from '@/lib/tema';
import { PreviaTema } from '@/componentes/PreviaTema';

type Logos = DadosConfig['logos'];

export function configInicial(cliente: Cliente, catalogo: Catalogo): DadosConfig {
  const completo = edicaoDe(catalogo, 'completo') ?? catalogo.edicoes[0];
  return {
    edicao: completo.chave as DadosConfig['edicao'],
    marca: {
      nome: cliente.nome.slice(0, 60),
      nome_curto: cliente.nome.split(/\s+/)[0].slice(0, 20),
      subtitulo: '',
      instituicao: cliente.nome.slice(0, 120),
      prefixo_codigos: 'NX',
    },
    tema: { cor_primaria: '#2563EB', cor_destaque: '#FFB800', padrao: 'escuro', permitir_alternar: true },
    logos: {},
    modulos_ativos: [...completo.modulos_padrao],
    perfis_ativos: [...completo.perfis_padrao],
  };
}

const CampoCor: React.FC<{ id: string; rotulo: string; valor: string; aoMudar: (v: string) => void }> = ({ id, rotulo, valor, aoMudar }) => (
  <div>
    <label className="rotulo" htmlFor={id}>{rotulo}</label>
    <div className="flex gap-2">
      <input type="color" aria-label={`${rotulo} (seletor)`} className="h-9 w-12 cursor-pointer rounded border border-slate-700 bg-slate-900"
        value={hexValido(valor) ? valor : '#000000'} onChange={(e) => aoMudar(e.target.value.toUpperCase())} />
      <input id={id} className="campo font-mono uppercase" maxLength={7} value={valor} onChange={(e) => aoMudar(e.target.value.toUpperCase())} />
    </div>
  </div>
);

const ENVIOS: { tipo: keyof Logos; rotulo: string; dica: string }[] = [
  { tipo: 'logo', rotulo: 'Logo (tema escuro)', dica: 'Horizontal, fundo transparente. PNG, JPEG ou WebP até 4 MB.' },
  { tipo: 'logo_negativo', rotulo: 'Logo (tema claro)', dica: 'Opcional: versão para fundo claro.' },
  { tipo: 'icone', rotulo: 'Ícone quadrado', dica: 'Mínimo 192×192. Vira favicon e ícone do app no celular.' },
];

export const ConfiguracaoAba: React.FC<{ cliente: Cliente; aoSalvar: () => void }> = ({ cliente, aoSalvar }) => {
  const [catalogo, setCatalogo] = useState<Catalogo | null>(null);
  const [dados, setDados] = useState<DadosConfig | null>(null);
  const [baseVersao, setBaseVersao] = useState<number | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [enviando, setEnviando] = useState<keyof Logos | null>(null);
  const [salvando, setSalvando] = useState(false);
  const [salva, setSalva] = useState<number | null>(null);

  useEffect(() => {
    if (!cliente.api_url) return;
    (async () => {
      try {
        const cat = await api.get<Catalogo>(`/clientes/${cliente.id}/catalogo`);
        setCatalogo(cat);
        const versoes = await api.get<VersaoConfig[]>(`/clientes/${cliente.id}/configuracoes`);
        if (versoes.length) {
          const ultima = await api.get<{ dados: DadosConfig }>(`/clientes/${cliente.id}/configuracoes/${versoes[0].versao}`);
          setDados({ ...ultima.dados, logos: ultima.dados.logos ?? {} });
          setBaseVersao(versoes[0].versao);
        } else {
          setDados(configInicial(cliente, cat));
        }
      } catch (e) {
        setErro((e as Error).message);
      }
    })();
  }, [cliente]);

  const errosModulos = useMemo(
    () => (catalogo && dados ? errosSelecao(catalogo, dados.edicao, dados.modulos_ativos, dados.perfis_ativos) : []),
    [catalogo, dados],
  );

  if (!cliente.api_url) {
    return <p className="cartao text-sm text-slate-400">Conecte a <Link to="../instalacao" className="text-indigo-300 underline">instalação</Link> primeiro: as opções de módulos vêm dela.</p>;
  }
  if (erro && !dados) return <p className="text-sm text-red-300">{erro}</p>;
  if (!catalogo || !dados) return <Loader2 className="h-5 w-5 animate-spin text-slate-400" />;

  const edicao = edicaoDe(catalogo, dados.edicao)!;
  const avisos = avisosDeContraste(dados.tema.cor_primaria, dados.tema.cor_destaque);
  const bloqueante = avisos.some((a) => a.nivel === 'erro') || errosModulos.length > 0;
  const urlAsset = (id?: string | null) => (id ? `/api/clientes/${cliente.id}/assets/${id}` : null);

  const mudar = (parcial: Partial<DadosConfig>) => { setDados({ ...dados, ...parcial }); setSalva(null); };
  const mudarMarca = (campo: keyof DadosConfig['marca'], valor: string) => mudar({ marca: { ...dados.marca, [campo]: valor } });
  const mudarTema = <K extends keyof DadosConfig['tema']>(campo: K, valor: DadosConfig['tema'][K]) =>
    mudar({ tema: { ...dados.tema, [campo]: valor } });

  const escolherEdicao = (chave: string) => {
    const e = edicaoDe(catalogo, chave)!;
    mudar({ edicao: chave as DadosConfig['edicao'], modulos_ativos: [...e.modulos_padrao], perfis_ativos: [...e.perfis_padrao] });
  };
  const alternarModulo = (chave: string, ligar: boolean) => {
    const modulos = ligar ? ligarModulo(catalogo, dados.modulos_ativos, chave) : desligarModulo(catalogo, dados.modulos_ativos, chave);
    mudar({ modulos_ativos: modulos, perfis_ativos: perfisValidos(catalogo, dados.edicao, modulos, dados.perfis_ativos) });
  };
  const alternarPerfil = (chave: string, ligar: boolean) => {
    const perfis = ligar ? [...dados.perfis_ativos, chave] : dados.perfis_ativos.filter((p) => p !== chave);
    mudar({ perfis_ativos: [...new Set(perfis)].sort() });
  };

  const enviar = async (tipo: keyof Logos, arquivo: File) => {
    setEnviando(tipo);
    setErro(null);
    try {
      const corpo = new FormData();
      corpo.append('tipo', tipo);
      corpo.append('arquivo', arquivo);
      const r = await api.post<{ id: string }>(`/clientes/${cliente.id}/assets`, corpo);
      mudar({ logos: { ...dados.logos, [tipo]: r.id } });
    } catch (e) {
      setErro((e as Error).message);
    } finally {
      setEnviando(null);
    }
  };

  const salvar = async () => {
    setSalvando(true);
    setErro(null);
    try {
      const r = await api.post<{ versao: number }>(`/clientes/${cliente.id}/configuracoes`, dados);
      setSalva(r.versao);
      setBaseVersao(r.versao);
      aoSalvar();
    } catch (e) {
      setErro((e as Error).message);
    } finally {
      setSalvando(false);
    }
  };

  return (
    <div className="space-y-5">
      <p className="text-sm text-slate-400">
        {baseVersao ? `Editando a partir da versão ${baseVersao}.` : 'Primeira configuração deste cliente.'} Salvar cria uma
        nova versão; nada muda no cliente até você publicar em <Link to="../versoes" className="text-indigo-300 underline">Versões</Link>.
      </p>

      {/* Edição */}
      <section className="cartao space-y-3">
        <h2 className="text-sm font-bold text-white">Edição</h2>
        <div className="grid gap-3 sm:grid-cols-2">
          {catalogo.edicoes.map((e) => (
            <button key={e.chave} type="button" onClick={() => escolherEdicao(e.chave)} aria-pressed={dados.edicao === e.chave}
              className={`rounded-lg border p-3 text-left ${dados.edicao === e.chave ? 'border-indigo-400 bg-indigo-500/10' : 'border-slate-700 hover:border-slate-500'}`}>
              <span className="block text-sm font-semibold text-white">{e.nome}</span>
              <span className="block text-xs text-slate-400">{e.descricao}</span>
            </button>
          ))}
        </div>
        <p className="text-xs text-slate-500">Trocar a edição volta módulos e perfis para o pacote padrão dela.</p>
      </section>

      {/* Módulos e perfis */}
      <section className="cartao space-y-4">
        <h2 className="text-sm font-bold text-white">Módulos</h2>
        <div className="grid gap-2 sm:grid-cols-2">
          {catalogo.modulos.map((m) => {
            const permitido = edicao.modulos_permitidos.includes(m.chave);
            const obrigatorio = edicao.modulos_obrigatorios.includes(m.chave);
            const ativo = dados.modulos_ativos.includes(m.chave);
            return (
              <label key={m.chave} className={`flex items-start gap-2 rounded-lg p-2 ${permitido ? 'cursor-pointer hover:bg-slate-800/60' : 'opacity-40'}`}>
                <input type="checkbox" className="mt-1" checked={ativo} disabled={!permitido || obrigatorio}
                  onChange={(ev) => alternarModulo(m.chave, ev.target.checked)} />
                <span>
                  <span className="flex items-center gap-1 text-sm text-white">{m.nome}{obrigatorio && <Lock className="h-3 w-3 text-slate-500" />}</span>
                  <span className="block text-xs text-slate-400">{m.descricao}</span>
                  {m.depende_de.length > 0 && (
                    <span className="block text-[11px] text-slate-500">
                      Requer: {m.depende_de.map((d) => catalogo.modulos.find((x) => x.chave === d)?.nome ?? d).join(', ')}
                    </span>
                  )}
                  {!permitido && <span className="block text-[11px] text-slate-500">Não disponível na edição {edicao.nome}</span>}
                </span>
              </label>
            );
          })}
        </div>

        <h2 className="text-sm font-bold text-white">Perfis</h2>
        <div className="flex flex-wrap gap-2">
          {['Administrador', 'Aluno'].map((p) => (
            <span key={p} className="inline-flex items-center gap-1 rounded-full border border-slate-700 px-3 py-1 text-xs text-slate-300">
              <Lock className="h-3 w-3" /> {p}
            </span>
          ))}
          {catalogo.perfis_opcionais.map((p) => {
            const permitido = edicao.perfis_permitidos.includes(p.chave) && (!p.modulo || dados.modulos_ativos.includes(p.modulo));
            const ativo = dados.perfis_ativos.includes(p.chave);
            const nomeModulo = catalogo.modulos.find((m) => m.chave === p.modulo)?.nome;
            return (
              <label key={p.chave} title={!permitido && nomeModulo ? `Requer o módulo ${nomeModulo}` : undefined}
                className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs ${ativo ? 'border-indigo-400 text-white' : 'border-slate-700 text-slate-400'} ${permitido ? 'cursor-pointer' : 'opacity-40'}`}>
                <input type="checkbox" checked={ativo} disabled={!permitido} onChange={(ev) => alternarPerfil(p.chave, ev.target.checked)} />
                {NOMES_PERFIS[p.chave] ?? p.chave}
              </label>
            );
          })}
        </div>
        {errosModulos.map((e) => <p key={e} className="text-xs text-red-300">{e}</p>)}
      </section>

      <div className="grid gap-5 lg:grid-cols-2">
        {/* Marca e tema */}
        <section className="cartao space-y-4">
          <h2 className="text-sm font-bold text-white">Marca</h2>
          <div className="grid gap-3 sm:grid-cols-2">
            <div className="sm:col-span-2">
              <label className="rotulo" htmlFor="nome">Nome da plataforma</label>
              <input id="nome" className="campo" maxLength={60} value={dados.marca.nome} onChange={(e) => mudarMarca('nome', e.target.value)} />
            </div>
            <div>
              <label className="rotulo" htmlFor="curto">Nome curto (ícone do app)</label>
              <input id="curto" className="campo" maxLength={20} value={dados.marca.nome_curto} onChange={(e) => mudarMarca('nome_curto', e.target.value)} />
            </div>
            <div>
              <label className="rotulo" htmlFor="prefixo">Prefixo de matrícula/licença</label>
              <input id="prefixo" className="campo font-mono uppercase" maxLength={4} value={dados.marca.prefixo_codigos}
                onChange={(e) => mudarMarca('prefixo_codigos', e.target.value.toUpperCase().replace(/[^A-Z]/g, ''))} />
            </div>
            <div className="sm:col-span-2">
              <label className="rotulo" htmlFor="subtitulo">Subtítulo</label>
              <input id="subtitulo" className="campo" maxLength={120} value={dados.marca.subtitulo} onChange={(e) => mudarMarca('subtitulo', e.target.value)} />
            </div>
            <div className="sm:col-span-2">
              <label className="rotulo" htmlFor="instituicao">Instituição (PDFs, certificados, vitrine)</label>
              <input id="instituicao" className="campo" maxLength={120} value={dados.marca.instituicao} onChange={(e) => mudarMarca('instituicao', e.target.value)} />
            </div>
          </div>

          <h2 className="pt-2 text-sm font-bold text-white">Tema</h2>
          <div className="grid gap-3 sm:grid-cols-2">
            <CampoCor id="primaria" rotulo="Cor primária" valor={dados.tema.cor_primaria} aoMudar={(v) => mudarTema('cor_primaria', v)} />
            <CampoCor id="destaque" rotulo="Cor de destaque" valor={dados.tema.cor_destaque} aoMudar={(v) => mudarTema('cor_destaque', v)} />
            <div>
              <label className="rotulo" htmlFor="padrao">Tema padrão</label>
              <select id="padrao" className="campo" value={dados.tema.padrao} onChange={(e) => mudarTema('padrao', e.target.value as 'escuro' | 'claro')}>
                <option value="escuro">Escuro</option>
                <option value="claro">Claro</option>
              </select>
            </div>
            <label className="flex items-center gap-2 self-end pb-2 text-sm text-slate-300">
              <input type="checkbox" checked={dados.tema.permitir_alternar} onChange={(e) => mudarTema('permitir_alternar', e.target.checked)} />
              Usuário pode alternar claro/escuro
            </label>
          </div>
          {avisos.map((a) => (
            <p key={a.texto} className={`flex items-start gap-2 text-xs ${a.nivel === 'erro' ? 'text-red-300' : 'text-amber-300'}`}>
              {a.nivel === 'erro' ? <XCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" /> : <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" />}
              {a.texto}
            </p>
          ))}

          <h2 className="pt-2 text-sm font-bold text-white">Logos</h2>
          <div className="space-y-3">
            {ENVIOS.map(({ tipo, rotulo, dica }) => (
              <div key={tipo} className="flex items-center gap-3">
                <div className="flex h-12 w-24 shrink-0 items-center justify-center rounded border border-slate-700 bg-slate-950">
                  {dados.logos[tipo] ? <img src={urlAsset(dados.logos[tipo])!} alt={rotulo} className="max-h-10 max-w-[88px] object-contain" />
                    : <ImageUp className="h-5 w-5 text-slate-600" />}
                </div>
                <div className="min-w-0 flex-1">
                  <p className="text-sm text-white">{rotulo}</p>
                  <p className="text-xs text-slate-500">{dica}</p>
                </div>
                <label className="botao-secundario !px-3 !py-1.5 cursor-pointer text-xs">
                  {enviando === tipo ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : 'Enviar'}
                  <input type="file" accept="image/png,image/jpeg,image/webp" className="hidden" aria-label={`Enviar ${rotulo}`}
                    onChange={(e) => { const f = e.target.files?.[0]; if (f) void enviar(tipo, f); e.target.value = ''; }} />
                </label>
                {dados.logos[tipo] && (
                  <button type="button" className="text-xs text-slate-500 hover:text-red-300"
                    onClick={() => mudar({ logos: { ...dados.logos, [tipo]: null } })}>Remover</button>
                )}
              </div>
            ))}
          </div>
        </section>

        <section className="cartao lg:sticky lg:top-4 lg:self-start">
          <PreviaTema marca={dados.marca} tema={dados.tema} logoEscuro={urlAsset(dados.logos.logo)} logoClaro={urlAsset(dados.logos.logo_negativo)} />
        </section>
      </div>

      {erro && <p role="alert" className="rounded-lg border border-red-500/40 bg-red-500/10 p-3 text-sm text-red-200">{erro}</p>}
      <div className="flex flex-wrap items-center justify-end gap-3">
        {salva && (
          <p className="text-sm text-emerald-300">
            Versão {salva} salva. <Link to="../versoes" className="underline">Publicar agora</Link>
          </p>
        )}
        <button type="button" className="botao" onClick={() => void salvar()} disabled={salvando || bloqueante}>
          {salvando ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4" />} Salvar nova versão
        </button>
      </div>
    </div>
  );
};
