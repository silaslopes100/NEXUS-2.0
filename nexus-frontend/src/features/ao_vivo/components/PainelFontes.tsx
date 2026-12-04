import React from 'react';
import { Camera, CameraOff, Mic, MicOff, MonitorUp, MonitorX } from 'lucide-react';
import type { Dispositivos } from '../studio/fontes';
import { Painel, botao, campo } from './ui';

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
}

const rotulo = (d: MediaDeviceInfo, i: number, tipo: string) => d.label || `${tipo} ${i + 1}`;

export const PainelFontes: React.FC<Props> = (p) => (
  <Painel titulo="Fontes">
    <div className="space-y-4">
      <div className="space-y-2">
        <button type="button" className={`${botao} w-full`} onClick={() => p.onTela(!p.telaCompartilhada)}>
          {p.telaCompartilhada ? <MonitorX className="h-4 w-4" /> : <MonitorUp className="h-4 w-4" />}
          {p.telaCompartilhada ? 'Parar de compartilhar' : 'Compartilhar tela'}
        </button>
        {p.telaCompartilhada && (
          <p className="text-xs text-slate-400">
            {p.telaTemAudio ? 'Áudio da tela incluído no mixer.' : 'Sem áudio da tela (marque “compartilhar áudio” ao escolher).'}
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
          {p.dispositivos.cameras.length === 0 && <option value="">Câmera padrão</option>}
          {p.dispositivos.cameras.map((d, i) => (
            <option key={d.deviceId} value={d.deviceId}>
              {rotulo(d, i, 'Câmera')}
            </option>
          ))}
        </select>
        <button type="button" className={`${botao} w-full`} onClick={() => p.onCamera(!p.cameraLigada, p.cameraId)}>
          {p.cameraLigada ? <CameraOff className="h-4 w-4" /> : <Camera className="h-4 w-4" />}
          {p.cameraLigada ? 'Desligar câmera' : 'Ligar câmera'}
        </button>
      </div>

      <div className="space-y-2">
        <select
          className={campo}
          value={p.microfoneId}
          onChange={(e) => p.onMicrofone(true, e.target.value)}
          aria-label="Microfone"
        >
          {p.dispositivos.microfones.length === 0 && <option value="">Microfone padrão</option>}
          {p.dispositivos.microfones.map((d, i) => (
            <option key={d.deviceId} value={d.deviceId}>
              {rotulo(d, i, 'Microfone')}
            </option>
          ))}
        </select>
        <button
          type="button"
          className={`${botao} w-full`}
          onClick={() => p.onMicrofone(!p.microfoneLigado, p.microfoneId)}
        >
          {p.microfoneLigado ? <MicOff className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
          {p.microfoneLigado ? 'Desligar microfone' : 'Ligar microfone'}
        </button>
      </div>
    </div>
  </Painel>
);
