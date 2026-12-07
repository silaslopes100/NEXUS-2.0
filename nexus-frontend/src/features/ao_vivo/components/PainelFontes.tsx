import React, { useRef } from "react";
import {
  Camera,
  CameraOff,
  Loader2,
  Mic,
  MicOff,
  MonitorUp,
  MonitorX,
} from "lucide-react";
import type { Dispositivos } from "../studio/fontes";
import type { ModoFundo } from "../studio/fundoVirtual";
import { Painel, botao, campo } from "./ui";

interface Props {
  dispositivos: Dispositivos;
  cameraId: string;
  microfoneId: string;
  cameraLigada: boolean;
  microfoneLigado: boolean;
  telaCompartilhada: boolean;
  telaTemAudio: boolean;
  onCamera: (ligar: boolean, deviceId?: string) => void;
  onMicrofone: (ligar: boolean, deviceId?: string) => void;
  onTela: (ligar: boolean) => void;
  fundo: ModoFundo;
  carregandoFundo: boolean;
  onFundo: (modo: ModoFundo, imagem?: File) => void;
}

const rotulo = (d: MediaDeviceInfo, i: number, tipo: string) =>
  d.label || `${tipo} ${i + 1}`;

const FUNDOS: Array<{ id: ModoFundo; rotulo: string }> = [
  { id: "nenhum", rotulo: "Normal" },
  { id: "desfoque", rotulo: "Desfocar" },
  { id: "imagem", rotulo: "Imagem…" },
];

const chip = (ativo: boolean) =>
  `rounded-lg px-2 py-1.5 text-xs font-semibold transition disabled:opacity-50 ${
    ativo
      ? "bg-sky-600 text-white"
      : "bg-slate-800 text-slate-300 hover:bg-slate-700"
  }`;

export const PainelFontes: React.FC<Props> = (p) => {
  const arquivoRef = useRef<HTMLInputElement>(null);
  return (
    <Painel titulo="Fontes">
      <div className="space-y-4">
        <div className="space-y-2">
          <button
            type="button"
            className={`${botao} w-full`}
            onClick={() => p.onTela(!p.telaCompartilhada)}
          >
            {p.telaCompartilhada ? (
              <MonitorX className="h-4 w-4" />
            ) : (
              <MonitorUp className="h-4 w-4" />
            )}
            {p.telaCompartilhada
              ? "Parar de compartilhar"
              : "Compartilhar tela"}
          </button>
          {p.telaCompartilhada && (
            <p className="text-xs text-slate-400">
              {p.telaTemAudio
                ? "Áudio da tela incluído no mixer."
                : "Sem áudio da tela (marque “compartilhar áudio” ao escolher)."}
            </p>
          )}
        </div>

        <div className="space-y-2">
          <select
            className={campo}
            value={p.cameraId}
            onChange={(e) => p.onCamera(true, e.target.value)}
            aria-label="Câmera"
          >
            {p.dispositivos.cameras.length === 0 && (
              <option value="">Câmera padrão</option>
            )}
            {p.dispositivos.cameras.map((d, i) => (
              <option key={d.deviceId} value={d.deviceId}>
                {rotulo(d, i, "Câmera")}
              </option>
            ))}
          </select>
          <button
            type="button"
            className={`${botao} w-full`}
            onClick={() => p.onCamera(!p.cameraLigada, p.cameraId)}
          >
            {p.cameraLigada ? (
              <CameraOff className="h-4 w-4" />
            ) : (
              <Camera className="h-4 w-4" />
            )}
            {p.cameraLigada ? "Desligar câmera" : "Ligar câmera"}
          </button>
          <div
            className="flex items-center gap-1"
            role="group"
            aria-label="Fundo da câmera"
          >
            <span className="mr-1 text-xs text-slate-400">Fundo</span>
            {FUNDOS.map((f) => (
              <button
                key={f.id}
                type="button"
                className={chip(p.fundo === f.id)}
                aria-pressed={p.fundo === f.id}
                disabled={p.carregandoFundo}
                title={
                  f.id === "imagem"
                    ? "Escolher uma imagem do computador"
                    : undefined
                }
                onClick={() =>
                  f.id === "imagem"
                    ? arquivoRef.current?.click()
                    : p.onFundo(f.id)
                }
              >
                {f.rotulo}
              </button>
            ))}
            {p.carregandoFundo && (
              <Loader2
                className="h-4 w-4 animate-spin text-slate-400"
                aria-label="Carregando"
              />
            )}
          </div>
          <input
            ref={arquivoRef}
            type="file"
            accept="image/*"
            hidden
            onChange={(e) => {
              const arquivo = e.target.files?.[0];
              e.target.value = "";
              if (arquivo) p.onFundo("imagem", arquivo);
            }}
          />
        </div>

        <div className="space-y-2">
          <select
            className={campo}
            value={p.microfoneId}
            onChange={(e) => p.onMicrofone(true, e.target.value)}
            aria-label="Microfone"
          >
            {p.dispositivos.microfones.length === 0 && (
              <option value="">Microfone padrão</option>
            )}
            {p.dispositivos.microfones.map((d, i) => (
              <option key={d.deviceId} value={d.deviceId}>
                {rotulo(d, i, "Microfone")}
              </option>
            ))}
          </select>
          <button
            type="button"
            className={`${botao} w-full`}
            onClick={() => p.onMicrofone(!p.microfoneLigado, p.microfoneId)}
          >
            {p.microfoneLigado ? (
              <MicOff className="h-4 w-4" />
            ) : (
              <Mic className="h-4 w-4" />
            )}
            {p.microfoneLigado ? "Desligar microfone" : "Ligar microfone"}
          </button>
        </div>
      </div>
    </Painel>
  );
};
