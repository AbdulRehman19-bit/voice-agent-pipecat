import { useEffect, useRef } from 'react';
import './VUMeter.css';

const SEGMENTS = 14;

interface VUMeterProps {
  label: string;
  getAnalyser: () => AnalyserNode | null;
  active: boolean;
}

/** Segmented VU-style level meter driven by a live Web Audio AnalyserNode. */
export default function VUMeter({ label, getAnalyser, active }: VUMeterProps) {
  const barRefs = useRef<(HTMLDivElement | null)[]>([]);
  const rafRef = useRef<number | null>(null);
  const dataRef = useRef<Uint8Array<ArrayBuffer> | null>(null);

  useEffect(() => {
    if (!active) {
      barRefs.current.forEach((bar) => bar?.style.setProperty('--lit', '0'));
      return;
    }

    const tick = () => {
      const analyser = getAnalyser();
      if (analyser) {
        if (!dataRef.current || dataRef.current.length !== analyser.fftSize) {
          dataRef.current = new Uint8Array(analyser.fftSize);
        }
        analyser.getByteTimeDomainData(dataRef.current);

        let sumSquares = 0;
        for (let i = 0; i < dataRef.current.length; i++) {
          const centered = (dataRef.current[i] - 128) / 128;
          sumSquares += centered * centered;
        }
        const rms = Math.sqrt(sumSquares / dataRef.current.length);
        // RMS from speech is quiet in absolute terms; scale up so the meter uses its range.
        const level = Math.min(1, rms * 4.5);
        const litCount = Math.round(level * SEGMENTS);

        barRefs.current.forEach((bar, i) => {
          bar?.style.setProperty('--lit', i < litCount ? '1' : '0');
        });
      }
      rafRef.current = requestAnimationFrame(tick);
    };

    rafRef.current = requestAnimationFrame(tick);
    return () => {
      if (rafRef.current) cancelAnimationFrame(rafRef.current);
    };
  }, [active, getAnalyser]);

  return (
    <div className="vu-meter" data-active={active}>
      <div className="vu-bars">
        {Array.from({ length: SEGMENTS }).map((_, i) => (
          <div
            key={i}
            ref={(el) => {
              barRefs.current[i] = el;
            }}
            className="vu-bar"
            data-zone={i >= 11 ? 'hot' : i >= 8 ? 'warm' : 'cool'}
          />
        ))}
      </div>
      <span className="vu-label">{label}</span>
    </div>
  );
}
