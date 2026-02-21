import React, { useState, useEffect, useCallback, useRef } from 'react';
import { 
  X, Settings as SettingsIcon, Volume2, Cpu, Database, 
  Palette, Globe, Trash2, RefreshCw, Check, ChevronDown,
  Zap, Image, Mic, Server, HardDrive, AlertCircle, Loader2,
  User, Upload, Camera
} from 'lucide-react';
import { API_URL } from '../../utils/constants';
import styles from './Settings.module.css';

// Speed options for voice
const SPEED_OPTIONS = [
  { value: '-20%', label: 'Slow' },
  { value: '-10%', label: 'Slightly Slow' },
  { value: '+0%', label: 'Normal' },
  { value: '+10%', label: 'Slightly Fast' },
  { value: '+20%', label: 'Fast' },
  { value: '+30%', label: 'Very Fast' },
];

// Pitch options
const PITCH_OPTIONS = [
  { value: '-10Hz', label: 'Lower' },
  { value: '-5Hz', label: 'Slightly Lower' },
  { value: '+0Hz', label: 'Normal' },
  { value: '+5Hz', label: 'Slightly Higher' },
  { value: '+10Hz', label: 'Higher' },
];

// Image size options
const IMAGE_SIZES = [
  { value: 512, label: '512x512' },
  { value: 768, label: '768x768' },
  { value: 1024, label: '1024x1024' },
];

// Image steps options
const IMAGE_STEPS = [
  { value: 4, label: '4 (Fastest)' },
  { value: 6, label: '6 (Fast)' },
  { value: 8, label: '8 (Balanced)' },
  { value: 12, label: '12 (Quality)' },
  { value: 20, label: '20 (Best Quality)' },
];

export function Settings({ isOpen, onClose, user, token, onSave }) {
  const [activeTab, setActiveTab] = useState('profile');
  const [settings, setSettings] = useState(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isSaving, setIsSaving] = useState(false);
  const [saveStatus, setSaveStatus] = useState(null);
  const [error, setError] = useState(null);
  const [avatarUploading, setAvatarUploading] = useState(false);
  
  // Available options from API
  const [availableVoices, setAvailableVoices] = useState([]);
  const [availableModels, setAvailableModels] = useState({
    ollama: [],
    vision: [],
    image: [],
    whisper: [],
  });
  
  // Refs
  const avatarInputRef = useRef(null);

  // Fetch settings from API
  const fetchSettings = useCallback(async () => {
    if (!token) return;
    
    setIsLoading(true);
    setError(null);
    
    try {
      const response = await fetch(`${API_URL}/api/settings`, {
        headers: {
          'Authorization': `Bearer ${token}`,
        },
      });
      
      if (!response.ok) {
        throw new Error('Failed to fetch settings');
      }
      
      const data = await response.json();
      setSettings(data);
    } catch (e) {
      console.error('Failed to load settings:', e);
      setError('Failed to load settings. Please try again.');
    } finally {
      setIsLoading(false);
    }
  }, [token]);

  // Fetch available options
  const fetchOptions = useCallback(async () => {
    try {
      const [voicesRes, ollamaRes, visionRes, imageRes, whisperRes] = await Promise.all([
        fetch(`${API_URL}/api/settings/voices`),
        fetch(`${API_URL}/api/settings/models/ollama`),
        fetch(`${API_URL}/api/settings/models/vision`),
        fetch(`${API_URL}/api/settings/models/image`),
        fetch(`${API_URL}/api/settings/models/whisper`),
      ]);
      
      const [voices, ollama, vision, image, whisper] = await Promise.all([
        voicesRes.json(),
        ollamaRes.json(),
        visionRes.json(),
        imageRes.json(),
        whisperRes.json(),
      ]);
      
      setAvailableVoices(voices.voices || []);
      setAvailableModels({
        ollama: ollama.models || [],
        vision: vision.models || [],
        image: image.models || [],
        whisper: whisper.models || [],
      });
    } catch (e) {
      console.error('Failed to fetch options:', e);
    }
  }, []);

  // Load settings when modal opens
  useEffect(() => {
    if (isOpen && token) {
      fetchSettings();
      fetchOptions();
    }
  }, [isOpen, token, fetchSettings, fetchOptions]);

  // Save settings to API
  const saveSettings = async () => {
    if (!token || !settings) return;
    
    setIsSaving(true);
    setError(null);
    
    try {
      const response = await fetch(`${API_URL}/api/settings`, {
        method: 'PUT',
        headers: {
          'Authorization': `Bearer ${token}`,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          voice: settings.voice,
          appearance: settings.appearance,
          models: settings.models,
          server: settings.server,
          storage: settings.storage,
        }),
      });
      
      if (!response.ok) {
        throw new Error('Failed to save settings');
      }
      
      const data = await response.json();
      setSettings(data);
      setSaveStatus('success');
      setTimeout(() => setSaveStatus(null), 2000);
      // Notify parent to refresh settings (for avatar update)
      onSave && onSave();
    } catch (e) {
      console.error('Failed to save settings:', e);
      setError('Failed to save settings. Please try again.');
      setSaveStatus('error');
    } finally {
      setIsSaving(false);
    }
  };

  // Update nested setting
  const updateSetting = (category, key, value) => {
    setSettings(prev => ({
      ...prev,
      [category]: {
        ...prev[category],
        [key]: value,
      },
    }));
  };

  // Reset settings to defaults
  const handleResetSettings = async () => {
    if (!token) return;
    if (!confirm('Are you sure you want to reset all settings to defaults?')) return;
    
    try {
      await fetch(`${API_URL}/api/settings`, {
        method: 'DELETE',
        headers: {
          'Authorization': `Bearer ${token}`,
        },
      });
      
      // Reload settings (will get new defaults)
      await fetchSettings();
      setSaveStatus('success');
      setTimeout(() => setSaveStatus(null), 2000);
    } catch (e) {
      console.error('Failed to reset settings:', e);
      setError('Failed to reset settings.');
    }
  };

  // Test voice
  const testVoice = () => {
    const utterance = new SpeechSynthesisUtterance('Hello, I am Jarvis, your personal AI assistant.');
    window.speechSynthesis.speak(utterance);
  };

  if (!isOpen) return null;

  const tabs = [
    { id: 'profile', label: 'Profile', icon: User },
    { id: 'voice', label: 'Voice', icon: Volume2 },
    { id: 'models', label: 'AI Models', icon: Zap },
    { id: 'appearance', label: 'Appearance', icon: Palette },
    { id: 'storage', label: 'Storage', icon: HardDrive },
    { id: 'data', label: 'Data', icon: Database },
    { id: 'about', label: 'About', icon: Cpu },
  ];

  // Avatar upload handling
  const handleAvatarUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    
    // Validate file type
    if (!file.type.startsWith('image/')) {
      setError('Please select an image file');
      return;
    }
    
    // Validate file size (max 5MB)
    if (file.size > 5 * 1024 * 1024) {
      setError('Image must be less than 5MB');
      return;
    }
    
    setAvatarUploading(true);
    try {
      const formData = new FormData();
      formData.append('file', file);
      
      // Upload to MinIO
      const uploadResponse = await fetch(`${API_URL}/files/upload`, {
        method: 'POST',
        headers: { 'Authorization': `Bearer ${token}` },
        body: formData,
      });
      
      if (!uploadResponse.ok) throw new Error('Upload failed');
      
      const uploadData = await uploadResponse.json();
      
      // Update settings with avatar URL
      updateSetting('appearance', 'avatar_url', uploadData.url);
      setSaveStatus('success');
      setTimeout(() => setSaveStatus(null), 2000);
      // Notify parent to refresh settings
      onSave && onSave();
    } catch (err) {
      console.error('Avatar upload error:', err);
      setError('Failed to upload avatar');
    } finally {
      setAvatarUploading(false);
    }
  };

  return (
    <div className={styles.overlay} onClick={onClose}>
      <div className={styles.modal} onClick={e => e.stopPropagation()}>
        {/* Header */}
        <div className={styles.header}>
          <div className={styles.headerTitle}>
            <SettingsIcon size={20} />
            <h2>Settings</h2>
          </div>
          <button className={styles.closeBtn} onClick={onClose}>
            <X size={20} />
          </button>
        </div>

        {/* Content */}
        <div className={styles.content}>
          {/* Tabs */}
          <div className={styles.tabs}>
            {tabs.map(tab => (
              <button
                key={tab.id}
                className={`${styles.tab} ${activeTab === tab.id ? styles.tabActive : ''}`}
                onClick={() => setActiveTab(tab.id)}
              >
                <tab.icon size={16} />
                {tab.label}
              </button>
            ))}
          </div>

          {/* Tab Content */}
          <div className={styles.tabContent}>
            {/* Loading State */}
            {isLoading && (
              <div className={styles.loadingState}>
                <Loader2 size={32} className={styles.spinning} />
                <p>Loading settings...</p>
              </div>
            )}

            {/* Error State */}
            {error && (
              <div className={styles.errorBox}>
                <AlertCircle size={20} />
                <p>{error}</p>
                <button onClick={fetchSettings}>Retry</button>
              </div>
            )}

            {/* Settings loaded */}
            {!isLoading && settings && (
              <>
                {/* Profile Settings */}
                {activeTab === 'profile' && (
                  <div className={styles.settingsSection}>
                    <h3>Profile Settings</h3>
                    <p className={styles.sectionDesc}>
                      Manage your profile and avatar
                    </p>

                    <div className={styles.avatarSection}>
                      <div className={styles.avatarPreview}>
                        {settings.appearance?.avatar_url ? (
                          <img 
                            src={settings.appearance.avatar_url} 
                            alt="Profile" 
                            className={styles.avatarImage}
                          />
                        ) : (
                          <div className={styles.avatarPlaceholder}>
                            <User size={48} />
                          </div>
                        )}
                        <button 
                          className={styles.avatarEditBtn}
                          onClick={() => avatarInputRef.current?.click()}
                          disabled={avatarUploading}
                        >
                          {avatarUploading ? (
                            <Loader2 size={16} className={styles.spin} />
                          ) : (
                            <Camera size={16} />
                          )}
                        </button>
                      </div>
                      
                      <input
                        type="file"
                        ref={avatarInputRef}
                        onChange={handleAvatarUpload}
                        accept="image/*"
                        style={{ display: 'none' }}
                      />
                      
                      <div className={styles.avatarInfo}>
                        <h4>{user?.username || 'User'}</h4>
                        <p>{user?.email || 'No email'}</p>
                        <button 
                          className={styles.uploadAvatarBtn}
                          onClick={() => avatarInputRef.current?.click()}
                          disabled={avatarUploading}
                        >
                          <Upload size={16} />
                          {avatarUploading ? 'Uploading...' : 'Upload New Avatar'}
                        </button>
                      </div>
                    </div>

                    <div className={styles.settingItem}>
                      <label>Display Name</label>
                      <input
                        type="text"
                        className={styles.textInput}
                        value={settings.appearance?.display_name || ''}
                        onChange={(e) => updateSetting('appearance', 'display_name', e.target.value)}
                        placeholder="Enter your display name"
                      />
                    </div>

                    <div className={styles.settingItem}>
                      <label>Bio</label>
                      <textarea
                        className={styles.textArea}
                        value={settings.appearance?.bio || ''}
                        onChange={(e) => updateSetting('appearance', 'bio', e.target.value)}
                        placeholder="Tell others about yourself..."
                        rows={3}
                      />
                    </div>

                    <div className={styles.infoBox}>
                      <User size={16} />
                      <p>
                        Your avatar will be visible to other users in social chats. 
                        Supported formats: JPG, PNG, GIF (max 5MB).
                      </p>
                    </div>
                  </div>
                )}

                {/* Voice Settings */}
                {activeTab === 'voice' && (
                  <div className={styles.settingsSection}>
                    <h3>Voice Settings</h3>
                    <p className={styles.sectionDesc}>
                      Configure text-to-speech voice for Jarvis responses
                    </p>

                    <div className={styles.settingItem}>
                      <label>Voice</label>
                      <div className={styles.selectWrapper}>
                        <select
                          value={settings.voice?.voice || ''}
                          onChange={(e) => updateSetting('voice', 'voice', e.target.value)}
                        >
                          {availableVoices.map(voice => (
                            <option key={voice.id} value={voice.id}>
                              {voice.flag} {voice.name}
                            </option>
                          ))}
                        </select>
                        <ChevronDown size={16} className={styles.selectIcon} />
                      </div>
                    </div>

                    <div className={styles.settingItem}>
                      <label>Speech Speed</label>
                      <div className={styles.selectWrapper}>
                        <select
                          value={settings.voice?.speed || '+0%'}
                          onChange={(e) => updateSetting('voice', 'speed', e.target.value)}
                        >
                          {SPEED_OPTIONS.map(speed => (
                            <option key={speed.value} value={speed.value}>
                              {speed.label}
                            </option>
                          ))}
                        </select>
                        <ChevronDown size={16} className={styles.selectIcon} />
                      </div>
                    </div>

                    <div className={styles.settingItem}>
                      <label>Voice Pitch</label>
                      <div className={styles.selectWrapper}>
                        <select
                          value={settings.voice?.pitch || '+0Hz'}
                          onChange={(e) => updateSetting('voice', 'pitch', e.target.value)}
                        >
                          {PITCH_OPTIONS.map(pitch => (
                            <option key={pitch.value} value={pitch.value}>
                              {pitch.label}
                            </option>
                          ))}
                        </select>
                        <ChevronDown size={16} className={styles.selectIcon} />
                      </div>
                    </div>

                    <div className={styles.settingItem}>
                      <label>Auto-play Voice Responses</label>
                      <label className={styles.toggle}>
                        <input
                          type="checkbox"
                          checked={settings.voice?.auto_play ?? true}
                          onChange={(e) => updateSetting('voice', 'auto_play', e.target.checked)}
                        />
                        <span className={styles.toggleSlider}></span>
                      </label>
                    </div>

                    <button className={styles.testBtn} onClick={testVoice}>
                      <Volume2 size={16} />
                      Test Voice
                    </button>

                    <div className={styles.infoBox}>
                      <Globe size={16} />
                      <p>
                        Voice synthesis uses Edge TTS (free, no API key required). 
                        Changes will be applied after saving.
                      </p>
                    </div>
                  </div>
                )}

                {/* AI Models Settings */}
                {activeTab === 'models' && (
                  <div className={styles.settingsSection}>
                    <h3>AI Models</h3>
                    <p className={styles.sectionDesc}>
                      Configure the AI models used by Jarvis
                    </p>

                    <div className={styles.settingsGroup}>
                      <h4>
                        <Zap size={14} />
                        Chat Model (Ollama)
                      </h4>
                      
                      <div className={styles.settingItem}>
                        <label>Model</label>
                        <div className={styles.selectWrapper}>
                          <select
                            value={settings.models?.ollama_model || ''}
                            onChange={(e) => updateSetting('models', 'ollama_model', e.target.value)}
                          >
                            {availableModels.ollama.map(model => (
                              <option key={model.id} value={model.id}>
                                {model.name} ({model.size})
                              </option>
                            ))}
                          </select>
                          <ChevronDown size={16} className={styles.selectIcon} />
                        </div>
                      </div>

                      <div className={styles.settingItem}>
                        <label>Ollama URL</label>
                        <input
                          type="text"
                          className={styles.textInput}
                          value={settings.models?.ollama_base_url || ''}
                          onChange={(e) => updateSetting('models', 'ollama_base_url', e.target.value)}
                          placeholder="http://localhost:11434"
                        />
                      </div>
                    </div>

                    <div className={styles.settingsGroup}>
                      <h4>
                        <Cpu size={14} />
                        Vision Model
                      </h4>
                      
                      <div className={styles.settingItem}>
                        <label>Model</label>
                        <div className={styles.selectWrapper}>
                          <select
                            value={settings.models?.vision_model || ''}
                            onChange={(e) => updateSetting('models', 'vision_model', e.target.value)}
                          >
                            {availableModels.vision.map(model => (
                              <option key={model.id} value={model.id}>
                                {model.name} - {model.speed}
                              </option>
                            ))}
                          </select>
                          <ChevronDown size={16} className={styles.selectIcon} />
                        </div>
                      </div>
                    </div>

                    <div className={styles.settingsGroup}>
                      <h4>
                        <Image size={14} />
                        Image Generation
                      </h4>
                      
                      <div className={styles.settingItem}>
                        <label>Model</label>
                        <div className={styles.selectWrapper}>
                          <select
                            value={settings.models?.image_model || ''}
                            onChange={(e) => updateSetting('models', 'image_model', e.target.value)}
                          >
                            {availableModels.image.map(model => (
                              <option key={model.id} value={model.id}>
                                {model.name} - {model.speed}
                              </option>
                            ))}
                          </select>
                          <ChevronDown size={16} className={styles.selectIcon} />
                        </div>
                      </div>

                      <div className={styles.settingItem}>
                        <label>Image Size</label>
                        <div className={styles.selectWrapper}>
                          <select
                            value={settings.models?.image_width || 1024}
                            onChange={(e) => {
                              const size = parseInt(e.target.value);
                              updateSetting('models', 'image_width', size);
                              updateSetting('models', 'image_height', size);
                            }}
                          >
                            {IMAGE_SIZES.map(size => (
                              <option key={size.value} value={size.value}>
                                {size.label}
                              </option>
                            ))}
                          </select>
                          <ChevronDown size={16} className={styles.selectIcon} />
                        </div>
                      </div>

                      <div className={styles.settingItem}>
                        <label>Generation Steps</label>
                        <div className={styles.selectWrapper}>
                          <select
                            value={settings.models?.image_steps || 6}
                            onChange={(e) => updateSetting('models', 'image_steps', parseInt(e.target.value))}
                          >
                            {IMAGE_STEPS.map(step => (
                              <option key={step.value} value={step.value}>
                                {step.label}
                              </option>
                            ))}
                          </select>
                          <ChevronDown size={16} className={styles.selectIcon} />
                        </div>
                      </div>
                    </div>

                    <div className={styles.settingsGroup}>
                      <h4>
                        <Mic size={14} />
                        Whisper (Speech-to-Text)
                      </h4>
                      
                      <div className={styles.settingItem}>
                        <label>Model</label>
                        <div className={styles.selectWrapper}>
                          <select
                            value={settings.models?.whisper_model || 'tiny'}
                            onChange={(e) => updateSetting('models', 'whisper_model', e.target.value)}
                          >
                            {availableModels.whisper.map(model => (
                              <option key={model.id} value={model.id}>
                                {model.name} - {model.size} ({model.accuracy})
                              </option>
                            ))}
                          </select>
                          <ChevronDown size={16} className={styles.selectIcon} />
                        </div>
                      </div>
                    </div>

                    <div className={styles.infoBox}>
                      <AlertCircle size={16} />
                      <p>
                        Model changes require a backend restart to take effect. 
                        Make sure you have the selected models downloaded in Ollama.
                      </p>
                    </div>
                  </div>
                )}

                {/* Appearance Settings */}
                {activeTab === 'appearance' && (
                  <div className={styles.settingsSection}>
                    <h3>Appearance</h3>
                    <p className={styles.sectionDesc}>
                      Customize the look and feel of Jarvis
                    </p>

                    <div className={styles.settingItem}>
                      <label>Theme</label>
                      <div className={styles.themeOptions}>
                        <button
                          className={`${styles.themeBtn} ${settings.appearance?.theme === 'dark' ? styles.themeBtnActive : ''}`}
                          onClick={() => updateSetting('appearance', 'theme', 'dark')}
                        >
                          <div className={styles.themePreview} style={{ background: '#030810' }}>
                            <div style={{ background: '#00d4ff', width: '20px', height: '4px', borderRadius: '2px' }}></div>
                          </div>
                          Dark
                        </button>
                        <button
                          className={`${styles.themeBtn} ${settings.appearance?.theme === 'midnight' ? styles.themeBtnActive : ''}`}
                          onClick={() => updateSetting('appearance', 'theme', 'midnight')}
                        >
                          <div className={styles.themePreview} style={{ background: '#0a1628' }}>
                            <div style={{ background: '#6366f1', width: '20px', height: '4px', borderRadius: '2px' }}></div>
                          </div>
                          Midnight
                        </button>
                        <button
                          className={`${styles.themeBtn} ${settings.appearance?.theme === 'amoled' ? styles.themeBtnActive : ''}`}
                          onClick={() => updateSetting('appearance', 'theme', 'amoled')}
                        >
                          <div className={styles.themePreview} style={{ background: '#000000' }}>
                            <div style={{ background: '#00ff88', width: '20px', height: '4px', borderRadius: '2px' }}></div>
                          </div>
                          AMOLED
                        </button>
                      </div>
                    </div>

                    <div className={styles.settingItem}>
                      <label>Show Message Timestamps</label>
                      <label className={styles.toggle}>
                        <input
                          type="checkbox"
                          checked={settings.appearance?.show_timestamps ?? false}
                          onChange={(e) => updateSetting('appearance', 'show_timestamps', e.target.checked)}
                        />
                        <span className={styles.toggleSlider}></span>
                      </label>
                    </div>
                  </div>
                )}

                {/* Storage Settings */}
                {activeTab === 'storage' && (
                  <div className={styles.settingsSection}>
                    <h3>Storage Configuration</h3>
                    <p className={styles.sectionDesc}>
                      Configure MinIO object storage for files and images
                    </p>

                    <div className={styles.settingsGroup}>
                      <h4>
                        <Server size={14} />
                        MinIO Server
                      </h4>
                      
                      <div className={styles.settingItem}>
                        <label>Endpoint</label>
                        <input
                          type="text"
                          className={styles.textInput}
                          value={settings.storage?.minio_endpoint || ''}
                          onChange={(e) => updateSetting('storage', 'minio_endpoint', e.target.value)}
                          placeholder="127.0.0.1:9000"
                        />
                      </div>

                      <div className={styles.settingItem}>
                        <label>Bucket Name</label>
                        <input
                          type="text"
                          className={styles.textInput}
                          value={settings.storage?.minio_bucket || ''}
                          onChange={(e) => updateSetting('storage', 'minio_bucket', e.target.value)}
                          placeholder="jarvis-files"
                        />
                      </div>

                      <div className={styles.settingItem}>
                        <label>Access Key</label>
                        <input
                          type="password"
                          className={styles.textInput}
                          value={settings.storage?.minio_access_key || ''}
                          onChange={(e) => updateSetting('storage', 'minio_access_key', e.target.value)}
                          placeholder="minioadmin"
                        />
                      </div>

                      <div className={styles.settingItem}>
                        <label>Secret Key</label>
                        <input
                          type="password"
                          className={styles.textInput}
                          value={settings.storage?.minio_secret_key || ''}
                          onChange={(e) => updateSetting('storage', 'minio_secret_key', e.target.value)}
                          placeholder="••••••••"
                        />
                      </div>

                      <div className={styles.settingItem}>
                        <label>Use SSL/TLS</label>
                        <label className={styles.toggle}>
                          <input
                            type="checkbox"
                            checked={settings.storage?.minio_secure ?? false}
                            onChange={(e) => updateSetting('storage', 'minio_secure', e.target.checked)}
                          />
                          <span className={styles.toggleSlider}></span>
                        </label>
                      </div>
                    </div>

                    <div className={styles.infoBox}>
                      <AlertCircle size={16} />
                      <p>
                        Storage configuration changes require a backend restart.
                        Make sure MinIO is running before changing these settings.
                      </p>
                    </div>
                  </div>
                )}

                {/* Data Settings */}
                {activeTab === 'data' && (
                  <div className={styles.settingsSection}>
                    <h3>Data & Storage</h3>
                    <p className={styles.sectionDesc}>
                      Manage your data and settings
                    </p>

                    <div className={styles.dataStats}>
                      <div className={styles.dataStat}>
                        <span className={styles.dataLabel}>Settings ID</span>
                        <span className={styles.dataValue}>{settings.id?.slice(-8) || 'N/A'}</span>
                      </div>
                      <div className={styles.dataStat}>
                        <span className={styles.dataLabel}>Last Updated</span>
                        <span className={styles.dataValue}>
                          {settings.updated_at ? new Date(settings.updated_at).toLocaleDateString() : 'N/A'}
                        </span>
                      </div>
                    </div>

                    <div className={styles.dangerZone}>
                      <h4>Danger Zone</h4>
                      <button className={styles.dangerBtn} onClick={handleResetSettings}>
                        <Trash2 size={16} />
                        Reset All Settings
                      </button>
                      <p className={styles.dangerDesc}>
                        This will reset all settings to their default values.
                        Your chats and files will not be affected.
                      </p>
                    </div>
                  </div>
                )}

                {/* About */}
                {activeTab === 'about' && (
                  <div className={styles.settingsSection}>
                    <h3>About Jarvis</h3>
                    
                    <div className={styles.aboutInfo}>
                      <div className={styles.aboutLogo}>
                        <Cpu size={48} />
                      </div>
                      <h4>J.A.R.V.I.S.</h4>
                      <p>Just A Rather Very Intelligent System</p>
                      <span className={styles.version}>Version 1.0.0</span>
                    </div>

                    <div className={styles.techStack}>
                      <h4>Technology Stack</h4>
                      <div className={styles.techList}>
                        <div className={styles.techItem}>
                          <span className={styles.techName}>Frontend</span>
                          <span className={styles.techValue}>React + Vite + Electron</span>
                        </div>
                        <div className={styles.techItem}>
                          <span className={styles.techName}>Backend</span>
                          <span className={styles.techValue}>FastAPI + WebSocket</span>
                        </div>
                        <div className={styles.techItem}>
                          <span className={styles.techName}>LLM</span>
                          <span className={styles.techValue}>{settings.models?.ollama_model || 'Ollama'}</span>
                        </div>
                        <div className={styles.techItem}>
                          <span className={styles.techName}>Voice</span>
                          <span className={styles.techValue}>Edge TTS + Whisper</span>
                        </div>
                        <div className={styles.techItem}>
                          <span className={styles.techName}>Database</span>
                          <span className={styles.techValue}>MongoDB + ChromaDB</span>
                        </div>
                        <div className={styles.techItem}>
                          <span className={styles.techName}>Storage</span>
                          <span className={styles.techValue}>MinIO (S3-compatible)</span>
                        </div>
                      </div>
                    </div>

                    <div className={styles.credits}>
                      <p>Built with ❤️ for local AI</p>
                      <p className={styles.copyright}>© 2026 Jarvis AI Assistant</p>
                    </div>
                  </div>
                )}
              </>
            )}
          </div>
        </div>

        {/* Footer */}
        <div className={styles.footer}>
          <button className={styles.cancelBtn} onClick={onClose}>
            Cancel
          </button>
          <button 
            className={styles.saveBtn} 
            onClick={saveSettings}
            disabled={isSaving || isLoading}
          >
            {isSaving ? (
              <>
                <RefreshCw size={16} className={styles.spinning} />
                Saving...
              </>
            ) : saveStatus === 'success' ? (
              <>
                <Check size={16} />
                Saved!
              </>
            ) : (
              'Save Changes'
            )}
          </button>
        </div>
      </div>
    </div>
  );
}
