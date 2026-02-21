import React, { useEffect, useState, useRef } from 'react';
import styles from './styles.module.css';

export function VoiceOrb({ status }) {
  const [mouthOpen, setMouthOpen] = useState(0);
  const [eyeBlink, setEyeBlink] = useState(false);
  const [pulseIntensity, setPulseIntensity] = useState(0);
  const animationRef = useRef(null);
  const blinkRef = useRef(null);

  const isActive = status === 'processing' || status === 'speaking';
  const isListening = status === 'listening';
  const isSpeaking = status === 'speaking';

  // Mouth animation for speaking
  useEffect(() => {
    if (isSpeaking) {
      const animateMouth = () => {
        // Simulate speech pattern with varying mouth openness
        setMouthOpen(Math.random() * 0.8 + 0.2);
        animationRef.current = setTimeout(animateMouth, 80 + Math.random() * 100);
      };
      animateMouth();
    } else {
      setMouthOpen(0);
    }

    return () => {
      if (animationRef.current) {
        clearTimeout(animationRef.current);
      }
    };
  }, [isSpeaking]);

  // Eye blink animation
  useEffect(() => {
    const blink = () => {
      setEyeBlink(true);
      setTimeout(() => setEyeBlink(false), 150);
      blinkRef.current = setTimeout(blink, 2000 + Math.random() * 3000);
    };
    blinkRef.current = setTimeout(blink, 2000);

    return () => {
      if (blinkRef.current) {
        clearTimeout(blinkRef.current);
      }
    };
  }, []);

  // Pulse intensity for listening
  useEffect(() => {
    if (isListening) {
      const pulse = () => {
        setPulseIntensity(0.5 + Math.random() * 0.5);
        animationRef.current = requestAnimationFrame(pulse);
      };
      animationRef.current = requestAnimationFrame(pulse);
    } else {
      setPulseIntensity(0);
    }

    return () => {
      if (animationRef.current) {
        cancelAnimationFrame(animationRef.current);
      }
    };
  }, [isListening]);

  const getOrbClass = () => {
    const classes = [styles.voiceOrb, styles.holoFaceOrb];
    if (status === 'listening') classes.push(styles.voiceOrbListening);
    if (status === 'processing') classes.push(styles.voiceOrbProcessing);
    if (status === 'speaking') classes.push(styles.voiceOrbSpeaking);
    return classes.join(' ');
  };

  return (
    <div className={getOrbClass()}>
      {/* Holographic Background Effects */}
      <div className={styles.holoBackground}>
        <div className={styles.holoGrid}></div>
        <div className={styles.holoNoise}></div>
      </div>

      {/* Outer Glow Rings */}
      <div className={styles.outerRings}>
        <div className={`${styles.outerRing} ${styles.ring1}`}></div>
        <div className={`${styles.outerRing} ${styles.ring2}`}></div>
        <div className={`${styles.outerRing} ${styles.ring3}`}></div>
      </div>

      {/* Scanning Effect */}
      {isActive && (
        <div className={styles.scanEffect}>
          <div className={styles.scanLine}></div>
        </div>
      )}

      {/* AI Face Container */}
      <div className={styles.aiFaceContainer}>
        {/* Face Outline - Geometric Style */}
        <svg 
          viewBox="0 0 200 240" 
          className={styles.aiFaceSvg}
          style={{ 
            filter: `drop-shadow(0 0 ${10 + pulseIntensity * 20}px var(--holo-color))` 
          }}
        >
          <defs>
            {/* Holographic Gradient */}
            <linearGradient id="holoGradient" x1="0%" y1="0%" x2="100%" y2="100%">
              <stop offset="0%" stopColor="var(--holo-primary)" stopOpacity="0.8" />
              <stop offset="50%" stopColor="var(--holo-secondary)" stopOpacity="0.9" />
              <stop offset="100%" stopColor="var(--holo-primary)" stopOpacity="0.8" />
            </linearGradient>
            
            {/* Glow Filter */}
            <filter id="glow" x="-50%" y="-50%" width="200%" height="200%">
              <feGaussianBlur stdDeviation="3" result="coloredBlur"/>
              <feMerge>
                <feMergeNode in="coloredBlur"/>
                <feMergeNode in="SourceGraphic"/>
              </feMerge>
            </filter>

            {/* Face Clip Path */}
            <clipPath id="faceClip">
              <ellipse cx="100" cy="110" rx="70" ry="85" />
            </clipPath>
          </defs>

          {/* Face Outline */}
          <ellipse 
            cx="100" 
            cy="110" 
            rx="70" 
            ry="85" 
            fill="none" 
            stroke="url(#holoGradient)" 
            strokeWidth="2"
            className={styles.faceOutline}
            filter="url(#glow)"
          />

          {/* Internal Face Structure Lines */}
          <g className={styles.faceStructure} opacity="0.4">
            {/* Vertical center line */}
            <line x1="100" y1="30" x2="100" y2="190" stroke="var(--holo-primary)" strokeWidth="0.5" />
            {/* Horizontal lines */}
            <line x1="40" y1="80" x2="160" y2="80" stroke="var(--holo-primary)" strokeWidth="0.5" />
            <line x1="50" y1="130" x2="150" y2="130" stroke="var(--holo-primary)" strokeWidth="0.5" />
            {/* Diagonal structure */}
            <line x1="50" y1="50" x2="100" y2="110" stroke="var(--holo-primary)" strokeWidth="0.3" />
            <line x1="150" y1="50" x2="100" y2="110" stroke="var(--holo-primary)" strokeWidth="0.3" />
          </g>

          {/* Left Eye */}
          <g className={styles.eyeGroup}>
            {/* Eye Socket */}
            <ellipse 
              cx="65" 
              cy="95" 
              rx="22" 
              ry="12" 
              fill="none" 
              stroke="var(--holo-primary)" 
              strokeWidth="1.5"
              className={styles.eyeSocket}
            />
            {/* Iris */}
            <circle 
              cx="65" 
              cy="95" 
              r={eyeBlink ? 1 : 8} 
              fill="var(--holo-secondary)"
              className={styles.iris}
              style={{ transition: 'r 0.1s ease' }}
            />
            {/* Pupil */}
            <circle 
              cx="65" 
              cy="95" 
              r={eyeBlink ? 0 : 4} 
              fill="var(--holo-bright)"
              className={`${styles.pupil} ${isListening ? styles.pupilListening : ''}`}
            />
            {/* Eye Highlight */}
            <circle cx="68" cy="92" r="2" fill="white" opacity="0.8" />
            {/* Eyelid (for blink) */}
            <ellipse 
              cx="65" 
              cy="95" 
              rx="22" 
              ry={eyeBlink ? 12 : 0}
              fill="var(--bg-primary)"
              className={styles.eyelid}
            />
          </g>

          {/* Right Eye */}
          <g className={styles.eyeGroup}>
            <ellipse 
              cx="135" 
              cy="95" 
              rx="22" 
              ry="12" 
              fill="none" 
              stroke="var(--holo-primary)" 
              strokeWidth="1.5"
              className={styles.eyeSocket}
            />
            <circle 
              cx="135" 
              cy="95" 
              r={eyeBlink ? 1 : 8} 
              fill="var(--holo-secondary)"
              className={styles.iris}
            />
            <circle 
              cx="135" 
              cy="95" 
              r={eyeBlink ? 0 : 4} 
              fill="var(--holo-bright)"
              className={`${styles.pupil} ${isListening ? styles.pupilListening : ''}`}
            />
            <circle cx="138" cy="92" r="2" fill="white" opacity="0.8" />
            <ellipse 
              cx="135" 
              cy="95" 
              rx="22" 
              ry={eyeBlink ? 12 : 0}
              fill="var(--bg-primary)"
              className={styles.eyelid}
            />
          </g>

          {/* Eyebrows */}
          <path 
            d={isListening ? "M45 75 Q65 68 85 75" : "M45 78 Q65 73 85 78"} 
            fill="none" 
            stroke="var(--holo-primary)" 
            strokeWidth="2"
            className={styles.eyebrow}
          />
          <path 
            d={isListening ? "M115 75 Q135 68 155 75" : "M115 78 Q135 73 155 78"} 
            fill="none" 
            stroke="var(--holo-primary)" 
            strokeWidth="2"
            className={styles.eyebrow}
          />

          {/* Nose */}
          <path 
            d="M100 100 L100 125 L92 132" 
            fill="none" 
            stroke="var(--holo-primary)" 
            strokeWidth="1"
            opacity="0.6"
          />

          {/* Mouth Container */}
          <g className={styles.mouthGroup}>
            {/* Upper Lip */}
            <path 
              d={`M70 155 Q85 ${150 - mouthOpen * 5} 100 ${152 - mouthOpen * 3} Q115 ${150 - mouthOpen * 5} 130 155`}
              fill="none" 
              stroke="var(--holo-primary)" 
              strokeWidth="2"
              className={styles.upperLip}
            />
            {/* Lower Lip */}
            <path 
              d={`M70 155 Q85 ${160 + mouthOpen * 15} 100 ${162 + mouthOpen * 20} Q115 ${160 + mouthOpen * 15} 130 155`}
              fill="none" 
              stroke="var(--holo-primary)" 
              strokeWidth="2"
              className={styles.lowerLip}
            />
            {/* Mouth Interior (visible when speaking) */}
            {mouthOpen > 0.3 && (
              <ellipse 
                cx="100" 
                cy={157 + mouthOpen * 8}
                rx={20 * mouthOpen}
                ry={8 * mouthOpen}
                fill="var(--holo-dark)"
                opacity="0.8"
              />
            )}
            {/* Teeth hint */}
            {mouthOpen > 0.5 && (
              <rect 
                x={90 - mouthOpen * 5}
                y="155"
                width={20 + mouthOpen * 10}
                height={3 + mouthOpen * 2}
                fill="rgba(255,255,255,0.3)"
                rx="1"
              />
            )}
          </g>

          {/* Jaw Line */}
          <path 
            d="M35 120 Q35 180 100 195 Q165 180 165 120" 
            fill="none" 
            stroke="var(--holo-primary)" 
            strokeWidth="0.5"
            opacity="0.5"
          />

          {/* Cheek Lines */}
          <line x1="40" y1="130" x2="55" y2="150" stroke="var(--holo-primary)" strokeWidth="0.5" opacity="0.3" />
          <line x1="160" y1="130" x2="145" y2="150" stroke="var(--holo-primary)" strokeWidth="0.5" opacity="0.3" />

          {/* Forehead Details */}
          <path d="M60 55 Q100 45 140 55" fill="none" stroke="var(--holo-primary)" strokeWidth="0.5" opacity="0.4" />
          <path d="M70 65 Q100 58 130 65" fill="none" stroke="var(--holo-primary)" strokeWidth="0.5" opacity="0.3" />

          {/* Data Points Around Face */}
          {isActive && (
            <g className={styles.dataPoints}>
              {[...Array(8)].map((_, i) => {
                const angle = (i / 8) * Math.PI * 2;
                const x = 100 + Math.cos(angle) * 80;
                const y = 110 + Math.sin(angle) * 95;
                return (
                  <circle 
                    key={i}
                    cx={x} 
                    cy={y} 
                    r="3"
                    fill="var(--holo-bright)"
                    className={styles.dataPoint}
                    style={{ animationDelay: `${i * 0.1}s` }}
                  />
                );
              })}
            </g>
          )}
        </svg>

        {/* Voice Wave Effect (under face when speaking) */}
        {isSpeaking && (
          <div className={styles.voiceWaves}>
            {[...Array(5)].map((_, i) => (
              <div 
                key={i} 
                className={styles.voiceWave}
                style={{ 
                  animationDelay: `${i * 0.1}s`,
                  opacity: 1 - i * 0.15
                }}
              />
            ))}
          </div>
        )}

        {/* Listening Indicator */}
        {isListening && (
          <div className={styles.listeningIndicator}>
            <div className={styles.soundWave}>
              {[...Array(5)].map((_, i) => (
                <div 
                  key={i} 
                  className={styles.soundBar}
                  style={{ animationDelay: `${i * 0.1}s` }}
                />
              ))}
            </div>
          </div>
        )}
      </div>

      {/* Holographic Glitch Effect */}
      {isActive && <div className={styles.glitchOverlay}></div>}

      {/* Status Text */}
      <div className={styles.statusText}>
        {status === 'idle' && 'Ready'}
        {status === 'listening' && 'Listening...'}
        {status === 'processing' && 'Thinking...'}
        {status === 'speaking' && 'Speaking...'}
      </div>

      {/* Base Platform */}
      <div className={styles.basePlatform}>
        <div className={styles.platformRing}></div>
        <div className={styles.platformGlow}></div>
      </div>
    </div>
  );
}
