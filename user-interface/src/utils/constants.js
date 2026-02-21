// API configuration
export const API_URL = 'http://localhost:8000';
export const WEBSOCKET_URL = 'ws://localhost:8765';

// Detect if running in Electron
export const isElectron = !!(window.electronAPI || navigator.userAgent.includes('Electron'));

// Feature categories with example prompts
export const FEATURE_PROMPTS = {
  chat: {
    title: '💬 Chat',
    items: [
      { icon: '👋', label: 'Say hello', prompt: 'Hello Jarvis, what can you help me with?' },
      { icon: '💡', label: 'Get ideas', prompt: 'Give me 5 creative project ideas for a weekend' },
      { icon: '📝', label: 'Write content', prompt: 'Write a professional email requesting a meeting' },
    ]
  },
  system: {
    title: '🖥️ System Monitor',
    items: [
      { icon: '🔋', label: 'Battery status', prompt: 'What is my battery percentage?' },
      { icon: '⚡', label: 'CPU usage', prompt: 'What is my current CPU usage?' },
      { icon: '💾', label: 'Memory info', prompt: 'How much RAM am I using?' },
      { icon: '💽', label: 'Disk space', prompt: 'How much disk space do I have available?' },
      { icon: '💻', label: 'System info', prompt: 'What operating system am I running?' },
    ]
  },
  web: {
    title: '🌐 Web Search',
    items: [
      { icon: '📰', label: 'Latest news', prompt: 'Search the web for latest AI news today' },
      { icon: '🔍', label: 'Research topic', prompt: 'Search for best practices in Python programming' },
      { icon: '📊', label: 'Find data', prompt: 'Search for statistics about renewable energy ' + new Date().getFullYear() },
    ]
  },
  files: {
    title: '📁 File Analysis',
    items: [
      { icon: '📄', label: 'Analyze PDF', prompt: 'Summarize the key points from this document' },
      { icon: '📊', label: 'Review PPT', prompt: 'Analyze this presentation and suggest improvements' },
      { icon: '🎵', label: 'Transcribe audio', prompt: 'Transcribe this audio file' },
      { icon: '📝', label: 'Parse markdown', prompt: 'Explain what this markdown document contains' },
    ]
  },
  vision: {
    title: '👁️ Vision',
    items: [
      { icon: '🖼️', label: 'Describe image', prompt: 'Describe what you see in this image' },
      { icon: '🔎', label: 'Analyze photo', prompt: 'What objects can you identify in this image?' },
      { icon: '📸', label: 'Extract text', prompt: 'Extract any text you can see in this image' },
    ]
  },
  imageGen: {
    title: '🎨 Image Generation',
    items: [
      { icon: '🌅', label: 'Landscape', prompt: '/imagine beautiful sunset over mountains, 8k, cinematic lighting' },
      { icon: '🤖', label: 'Robot', prompt: '/imagine futuristic robot assistant with glowing blue eyes, digital art' },
      { icon: '🏙️', label: 'Cyberpunk', prompt: '/imagine cyberpunk city at night, neon lights, rain, detailed' },
      { icon: '🎭', label: 'Portrait', prompt: '/imagine portrait of a wise wizard, fantasy art, highly detailed' },
    ]
  },
};

// Legacy format for backwards compatibility
export const SUGGESTIONS = {
  text: [
    { icon: '🔋', label: 'Check battery status', prompt: 'What is my battery percentage?' },
    { icon: '⚡', label: 'View CPU usage', prompt: 'What is my CPU usage?' },
    { icon: '💻', label: 'System information', prompt: 'What operating system am I using?' },
    { icon: '🌐', label: 'Search the web', prompt: 'Search the web for latest AI news' },
  ],
  voice: [
    { label: 'Battery status', prompt: 'What is my battery percentage?' },
    { label: 'CPU usage', prompt: 'What is my CPU usage?' },
    { label: 'Hello Jarvis', prompt: 'Hello Jarvis' },
  ],
};

// Enhanced voice suggestions by category
export const VOICE_SUGGESTIONS = {
  quick: {
    icon: '⚡',
    label: 'Quick Commands',
    items: [
      { emoji: '🔋', label: 'Battery', prompt: 'Check my battery status' },
      { emoji: '⚡', label: 'CPU', prompt: 'What is my CPU usage?' },
      { emoji: '💾', label: 'Memory', prompt: 'How much RAM is available?' },
      { emoji: '💽', label: 'Storage', prompt: 'Get my system storage information.' },
    ]
  },
  assistant: {
    icon: '🤖',
    label: 'Assistant',
    items: [
      { emoji: '👋', label: 'Greet', prompt: 'Hello Jarvis, how are you?' },
      { emoji: '💡', label: 'Ideas', prompt: 'Give me 3 productivity tips' },
      { emoji: '📝', label: 'Write', prompt: 'Help me write a thank you email' },
      { emoji: '🧮', label: 'Calculate', prompt: 'What is 15% of 250?' },
    ]
  },
  web: {
    icon: '🌐',
    label: 'Web & Search',
    items: [
      { emoji: '📰', label: 'News', prompt: 'Search for today\'s tech news' },
      { emoji: '🔍', label: 'Search', prompt: 'Search for Python best practices' },
      { emoji: '☁️', label: 'Weather', prompt: 'Search for weather forecast today' },
      { emoji: '📊', label: 'Data', prompt: 'Search for AI market statistics ' + new Date().getFullYear() },
    ]
  },
  creative: {
    icon: '🎨',
    label: 'Creative',
    items: [
      { emoji: '🌅', label: 'Landscape', prompt: '/imagine sunset over mountains, cinematic' },
      { emoji: '🤖', label: 'Robot', prompt: '/imagine futuristic AI robot, digital art' },
      { emoji: '🏙️', label: 'City', prompt: '/imagine cyberpunk city at night, neon' },
      { emoji: '🌌', label: 'Space', prompt: '/imagine galaxy with colorful nebula, 8k' },
    ]
  },
};
