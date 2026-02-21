import React, { useState, useEffect, useRef, useCallback } from 'react';
import { Mic, MicOff, VolumeX, Send, Zap, Bot, Globe, Palette } from 'lucide-react';
import { VoiceOrb } from './VoiceOrb';
import { TranscriptPanel } from './TranscriptPanel';
import { isElectron, VOICE_SUGGESTIONS } from '../../utils/constants';
import styles from './styles.module.css';

// Category icons mapping
const CATEGORY_ICONS = {
  quick: Zap,
  assistant: Bot,
  web: Globe,
  creative: Palette,
};

export function VoiceMode({
  messages,
  voiceStatus,
  voiceInput,
  setVoiceInput,
  isConnected,
  isProcessing,
  isRecording,
  isSpeaking,
  onSend,
  onStartListening,
  onStopListening,
  onStopAudio,
  onSuggestion,
}) {
  const [activeCategory, setActiveCategory] = useState('quick');
  const [audioLevels, setAudioLevels] = useState([0.3, 0.5, 0.7, 0.5, 0.3]);
  const [transcriptWidth, setTranscriptWidth] = useState(380);
  const [isResizing, setIsResizing] = useState(false);
  const animationRef = useRef(null);
  const containerRef = useRef(null);

  // Simulate audio visualization
  useEffect(() => {
    if (voiceStatus === 'listening' || voiceStatus === 'speaking') {
      const animate = () => {
        setAudioLevels(prev => prev.map(() => 
          0.2 + Math.random() * 0.8
        ));
        animationRef.current = requestAnimationFrame(animate);
      };
      animationRef.current = requestAnimationFrame(animate);
    } else {
      setAudioLevels([0.3, 0.5, 0.7, 0.5, 0.3]);
    }
    
    return () => {
      if (animationRef.current) {
        cancelAnimationFrame(animationRef.current);
      }
    };
  }, [voiceStatus]);

  // Transcript panel resizer handlers
  const handleResizeStart = useCallback((e) => {
    e.preventDefault();
    setIsResizing(true);
    document.body.style.cursor = 'ew-resize';
    document.body.style.userSelect = 'none';
  }, []);

  const handleResizeMove = useCallback((e) => {
    if (!isResizing || !containerRef.current) return;
    
    const containerRect = containerRef.current.getBoundingClientRect();
    const newWidth = containerRect.right - e.clientX;
    
    // Constrain between 280px and 600px
    if (newWidth >= 280 && newWidth <= 600) {
      setTranscriptWidth(newWidth);
    }
  }, [isResizing]);

  const handleResizeEnd = useCallback(() => {
    setIsResizing(false);
    document.body.style.cursor = 'default';
    document.body.style.userSelect = '';
  }, []);

  // Add/remove mouse event listeners for resizing
  useEffect(() => {
    if (isResizing) {
      window.addEventListener('mousemove', handleResizeMove);
      window.addEventListener('mouseup', handleResizeEnd);
    } else {
      window.removeEventListener('mousemove', handleResizeMove);
      window.removeEventListener('mouseup', handleResizeEnd);
    }
    return () => {
      window.removeEventListener('mousemove', handleResizeMove);
      window.removeEventListener('mouseup', handleResizeEnd);
    };
  }, [isResizing, handleResizeMove, handleResizeEnd]);

  const handleVoiceButton = () => {
    if (isRecording) {
      onStopListening();
    } else if (isSpeaking) {
      onStopAudio();
    } else {
      onStartListening();
    }
  };

  const handleSend = () => {
    if (voiceInput.trim() && isConnected && !isProcessing) {
      onSend(voiceInput);
      setVoiceInput('');
    }
  };

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && voiceInput.trim() && isConnected && !isProcessing) {
      handleSend();
    }
  };

  const getMainBtnClass = () => {
    const classes = [styles.voiceMainBtn];
    if (voiceStatus === 'listening') classes.push(styles.voiceMainBtnListening);
    if (voiceStatus === 'speaking') classes.push(styles.voiceMainBtnSpeaking);
    return classes.join(' ');
  };

  const getStatusMessage = () => {
    switch (voiceStatus) {
      case 'listening': return '🎙️ Listening to you...';
      case 'processing': return '🧠 Processing your request...';
      case 'speaking': return '🔊 Speaking response...';
      default: return isElectron ? '⌨️ Type your command below' : '🎤 Tap to start speaking';
    }
  };

  const currentCategory = VOICE_SUGGESTIONS[activeCategory];

  return (
    <main className={styles.voiceModeContainer} ref={containerRef}>
      <div className={styles.voiceInterface} style={{ flex: 1 }}>
        {/* Audio Waveform Visualizer */}
        <div className={styles.waveformContainer}>
          {audioLevels.map((level, idx) => (
            <div
              key={idx}
              className={`${styles.waveformBar} ${voiceStatus !== 'idle' ? styles.waveformBarActive : ''}`}
              style={{
                height: `${level * 100}%`,
                animationDelay: `${idx * 0.1}s`,
              }}
            />
          ))}
        </div>

        {/* Voice Orb */}
        <VoiceOrb status={voiceStatus} />
        
        {/* Status Message */}
        <div className={styles.voiceStatusText}>
          {getStatusMessage()}
        </div>

        {/* Connection Status */}
        <div className={styles.connectionBadge}>
          <span className={`${styles.connectionDot} ${isConnected ? styles.connected : styles.disconnected}`} />
          {isConnected ? 'Connected to Jarvis' : 'Connecting...'}
        </div>
        
        {/* Input Area */}
        {isElectron ? (
          <div className={styles.voiceInputContainer}>
            <input
              type="text"
              className={styles.voiceTextInput}
              placeholder="Type your command or question..."
              value={voiceInput}
              onChange={(e) => setVoiceInput(e.target.value)}
              onKeyDown={handleKeyDown}
              disabled={!isConnected || isProcessing}
            />
            <button 
              className={`${styles.voiceSendBtn} ${isProcessing ? styles.voiceSendBtnProcessing : ''}`}
              onClick={handleSend}
              disabled={!isConnected || isProcessing || !voiceInput.trim()}
            >
              <Send size={20} />
            </button>
          </div>
        ) : (
          <button 
            className={getMainBtnClass()}
            onClick={handleVoiceButton}
            disabled={!isConnected || isProcessing}
          >
            {isRecording ? <MicOff size={28} /> : isSpeaking ? <VolumeX size={28} /> : <Mic size={28} />}
            <span>
              {isRecording ? 'Stop Recording' : isSpeaking ? 'Stop Speaking' : 'Start Listening'}
            </span>
          </button>
        )}
        
        {/* Enhanced Suggestions Section */}
        <div className={styles.voiceSuggestionsEnhanced}>
          {/* Category Tabs */}
          <div className={styles.suggestionTabs}>
            {Object.entries(VOICE_SUGGESTIONS).map(([key, category]) => {
              const IconComponent = CATEGORY_ICONS[key];
              return (
                <button
                  key={key}
                  className={`${styles.suggestionTab} ${activeCategory === key ? styles.suggestionTabActive : ''}`}
                  onClick={() => setActiveCategory(key)}
                >
                  <IconComponent size={16} />
                  <span>{category.label}</span>
                </button>
              );
            })}
          </div>

          {/* Suggestion Chips */}
          <div className={styles.suggestionChipsGrid}>
            {currentCategory.items.map((item, idx) => (
              <button
                key={idx}
                className={styles.suggestionChipEnhanced}
                onClick={() => onSuggestion(item.prompt)}
                disabled={!isConnected || isProcessing}
              >
                <span className={styles.chipEmoji}>{item.emoji}</span>
                <span className={styles.chipLabel}>{item.label}</span>
              </button>
            ))}
          </div>
        </div>

        {/* Keyboard Shortcut Hint */}
        {isElectron && (
          <div className={styles.keyboardHint}>
            Press <kbd>Enter</kbd> to send • <kbd>Esc</kbd> to clear
          </div>
        )}
      </div>

      <TranscriptPanel 
        messages={messages} 
        isProcessing={isProcessing} 
        width={transcriptWidth}
        onResizeStart={handleResizeStart}
      />
    </main>
  );
}
