import { useCallback, useRef, useState } from 'react';
import { AnimatePresence, motion } from 'framer-motion';
import VUMeter from './components/VUMeter';
import './App.css';

type CallState = 'idle' | 'requesting-mic' | 'connecting' | 'connected' | 'error';

const STATUS_TEXT: Record<CallState, string> = {
  idle: 'Idle — pick up to connect',
  'requesting-mic': 'Requesting microphone access…',
  connecting: 'Connecting the line…',
  connected: 'Connected — speak now',
  error: 'The line dropped',
};

function HandsetIcon({ hangUp }: { hangUp: boolean }) {
  return (
    <svg width="30" height="30" viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <path
        d={
          hangUp
            ? 'M4 15.5c3.5-3 5.6-3 6.7-1.9l1 1c.4.4.4 1 .1 1.5l-1 1.6c-.2.4-.1.9.3 1.2 1.8 1.4 5 1.6 8.3-1.7'
            : 'M4.5 8.5C6.8 5.3 9.2 4 12 4s5.2 1.3 7.5 4.5M7.8 15.2c1.6-1.4 2.7-1.4 3.9-.3l1.1 1c.4.4.5 1 .2 1.5l-.7 1.3c-.2.4 0 .9.4 1.1 2.2 1.1 5.5.9 7.9-2.4'
        }
        stroke="currentColor"
        strokeWidth="1.6"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      {hangUp && (
        <path d="M3 3l18 18" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
      )}
    </svg>
  );
}

export default function App() {
  const [callState, setCallState] = useState<CallState>('idle');
  const [errorText, setErrorText] = useState<string | null>(null);
  const [handshakeMs, setHandshakeMs] = useState<number | null>(null);

  const pcRef = useRef<RTCPeerConnection | null>(null);
  const micStreamRef = useRef<MediaStream | null>(null);
  const audioElRef = useRef<HTMLAudioElement | null>(null);
  const audioCtxRef = useRef<AudioContext | null>(null);
  const micAnalyserRef = useRef<AnalyserNode | null>(null);
  const botAnalyserRef = useRef<AnalyserNode | null>(null);

  const getMicAnalyser = useCallback(() => micAnalyserRef.current, []);
  const getBotAnalyser = useCallback(() => botAnalyserRef.current, []);

  const teardown = useCallback(() => {
    pcRef.current?.close();
    pcRef.current = null;
    micStreamRef.current?.getTracks().forEach((track) => track.stop());
    micStreamRef.current = null;
    if (audioElRef.current) audioElRef.current.srcObject = null;
    audioCtxRef.current?.close().catch(() => {});
    audioCtxRef.current = null;
    micAnalyserRef.current = null;
    botAnalyserRef.current = null;
    setHandshakeMs(null);
  }, []);

  const hangUp = useCallback(() => {
    teardown();
    setCallState('idle');
  }, [teardown]);

  const connect = useCallback(async () => {
    setErrorText(null);
    setCallState('requesting-mic');

    try {
      const audioCtx = new AudioContext();
      audioCtxRef.current = audioCtx;

      const mic = await navigator.mediaDevices.getUserMedia({ audio: true });
      micStreamRef.current = mic;

      const micSource = audioCtx.createMediaStreamSource(mic);
      const micAnalyser = audioCtx.createAnalyser();
      micAnalyser.fftSize = 512;
      micSource.connect(micAnalyser);
      micAnalyserRef.current = micAnalyser;

      const pc = new RTCPeerConnection();
      pcRef.current = pc;

      pc.ontrack = (event) => {
        const stream = event.streams[0];
        if (audioElRef.current) audioElRef.current.srcObject = stream;

        const botSource = audioCtx.createMediaStreamSource(stream);
        const botAnalyser = audioCtx.createAnalyser();
        botAnalyser.fftSize = 512;
        botSource.connect(botAnalyser);
        botAnalyserRef.current = botAnalyser;
      };

      mic.getTracks().forEach((track) => pc.addTrack(track, mic));
      pc.addTransceiver('audio', { direction: 'recvonly' });

      const offer = await pc.createOffer();
      await pc.setLocalDescription(offer);

      setCallState('connecting');
      const t0 = performance.now();

      const res = await fetch('/api/offer', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ sdp: pc.localDescription!.sdp, type: pc.localDescription!.type }),
      });

      if (!res.ok) throw new Error(`/api/offer returned ${res.status}`);

      const answer = await res.json();
      await pc.setRemoteDescription(answer);

      setHandshakeMs(Math.round(performance.now() - t0));
      setCallState('connected');
    } catch (err) {
      teardown();
      setErrorText(err instanceof Error ? err.message : String(err));
      setCallState('error');
    }
  }, [teardown]);

  const onButtonClick = () => {
    if (callState === 'connected') {
      hangUp();
    } else if (callState === 'idle' || callState === 'error') {
      connect();
    }
  };

  const busy = callState === 'requesting-mic' || callState === 'connecting';
  const connected = callState === 'connected';

  return (
    <div className="page">
      <header className="topbar">
        <span className="kicker">Switchboard — live line</span>
      </header>

      <main className="console">
        <motion.div
          className="titleblock"
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.5, ease: 'easeOut' }}
        >
          <h1>Switchboard</h1>
          <p className="tagline">
            An agentic voice concierge. <em>Pick up the line and start talking.</em>
          </p>
        </motion.div>

        <motion.div
          className="panel"
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.5, delay: 0.1, ease: 'easeOut' }}
        >
          <div className="jack-wrap">
            {busy && <span className="ping" aria-hidden="true" />}
            <motion.button
              type="button"
              className="jack-button"
              data-state={callState}
              onClick={onButtonClick}
              disabled={busy}
              whileTap={{ scale: 0.94 }}
              aria-label={connected ? 'Hang up' : 'Start talking'}
            >
              <HandsetIcon hangUp={connected} />
            </motion.button>
          </div>

          <div className="status-row">
            <span className="status-dot" data-state={callState} />
            <AnimatePresence mode="wait">
              <motion.span
                key={callState + (errorText ?? '')}
                className="status-text"
                initial={{ opacity: 0, y: 4 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -4 }}
                transition={{ duration: 0.2 }}
              >
                {callState === 'error' && errorText ? `Error: ${errorText}` : STATUS_TEXT[callState]}
              </motion.span>
            </AnimatePresence>
          </div>

          <div className="meters">
            <VUMeter label="YOU" getAnalyser={getMicAnalyser} active={connected} />
            <div className="meter-divider" />
            <VUMeter label="SWITCHBOARD" getAnalyser={getBotAnalyser} active={connected} />
          </div>

          <AnimatePresence>
            {handshakeMs !== null && (
              <motion.div
                className="handshake"
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0 }}
              >
                line opened in {handshakeMs}ms
              </motion.div>
            )}
          </AnimatePresence>
        </motion.div>

        <audio ref={audioElRef} autoPlay />
      </main>

      <footer className="footer">
        <span>WebRTC · LangGraph agent core · MCP tools</span>
      </footer>
    </div>
  );
}
