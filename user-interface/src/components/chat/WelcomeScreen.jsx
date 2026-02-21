import React, { useState } from 'react';
import { FEATURE_PROMPTS } from '../../utils/constants';
import welcomeImg from '../../assets/welcome.png';
import styles from './styles.module.css';

export function WelcomeScreen({ onSuggestion }) {
  const [activeCategory, setActiveCategory] = useState('chat');
  
  const categories = Object.keys(FEATURE_PROMPTS);
  const activeFeature = FEATURE_PROMPTS[activeCategory];

  return (
    <div className={styles.welcomeScreen}>
      <div className={styles.welcomeHeader}>
        <img src={welcomeImg} alt="Jarvis" className={styles.welcomeIcon} />
        <h2 className={styles.welcomeTitle}>Hello, I'm Jarvis</h2>
        <p className={styles.welcomeSubtitle}>
          Your Personal AI Assistant with chat, vision, file analysis, web search, and image generation.
      </p>
      </div>

      {/* Feature Category Tabs */}
      <div className={styles.featureTabs}>
        {categories.map((key) => (
          <button 
            key={key}
            className={`${styles.featureTab} ${activeCategory === key ? styles.featureTabActive : ''}`}
            onClick={() => setActiveCategory(key)}
          >
            {FEATURE_PROMPTS[key].title}
          </button>
        ))}
      </div>

      {/* Feature Prompts */}
      <div className={styles.featurePrompts}>
        <div className={styles.promptsGrid}>
          {activeFeature.items.map((item, idx) => (
            <button
              key={idx}
              className={styles.promptCard}
              onClick={() => onSuggestion(item.prompt)}
            >
              <span className={styles.promptIcon}>{item.icon}</span>
              <div className={styles.promptContent}>
                <span className={styles.promptLabel}>{item.label}</span>
                <span className={styles.promptText}>{item.prompt}</span>
              </div>
            </button>
          ))}
        </div>
      </div>

      {/* Quick tip */}
      <div className={styles.welcomeTip}>
        <span className={styles.tipIcon}>💡</span>
        <span>
          {activeCategory === 'files' || activeCategory === 'vision' 
            ? 'Click the 📎 button to attach a file, then ask your question!'
            : activeCategory === 'imageGen'
            ? 'Type /imagine followed by your prompt to generate images'
            : 'Click any prompt above or type your own question below'}
        </span>
      </div>
    </div>
  );
}
