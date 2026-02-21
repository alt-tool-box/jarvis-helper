import { useState, useEffect, useRef, useCallback } from 'react';
import { WEBSOCKET_URL } from '../utils/constants';

export function useWebSocket({ token, onMessage, onVoiceEnabled, onImageGenEnabled, onAuthError }) {
  const [isConnected, setIsConnected] = useState(false);
  const [isConnecting, setIsConnecting] = useState(true);
  const [isAuthenticated, setIsAuthenticated] = useState(false);
  const wsRef = useRef(null);
  const reconnectTimeoutRef = useRef(null);
  const tokenRef = useRef(token);

  // Keep token ref updated
  useEffect(() => {
    tokenRef.current = token;
  }, [token]);

  const send = useCallback((data) => {
    if (wsRef.current?.readyState === WebSocket.OPEN && isAuthenticated) {
      wsRef.current.send(JSON.stringify(data));
    }
  }, [isAuthenticated]);

  const sendChat = useCallback((message, chatId, voiceMode = false) => {
    send({ type: 'chat', message, chat_id: chatId, voice_mode: voiceMode });
  }, [send]);

  const analyzeImage = useCallback((imageUrl, chatId, prompt = null, voiceMode = false, fileInfo = null) => {
    send({ 
      type: 'analyze_image', 
      image: imageUrl, 
      chat_id: chatId, 
      prompt, 
      voice_mode: voiceMode,
      file_info: fileInfo  // MinIO file metadata
    });
  }, [send]);

  const analyzeFile = useCallback((fileUrl, chatId, filename = '', prompt = null, voiceMode = false, fileInfo = null) => {
    send({ 
      type: 'analyze_file', 
      file: fileUrl, 
      chat_id: chatId, 
      filename, 
      prompt, 
      voice_mode: voiceMode,
      file_info: fileInfo  // MinIO file metadata
    });
  }, [send]);

  const generateImage = useCallback((prompt, chatId, options = {}) => {
    send({
      type: 'generate_image',
      prompt,
      chat_id: chatId,
      negative_prompt: options.negativePrompt,
      width: options.width || 1024,
      height: options.height || 1024,
      steps: options.steps || 6,
    });
  }, [send]);

  useEffect(() => {
    if (!token) {
      setIsConnected(false);
      setIsConnecting(false);
      setIsAuthenticated(false);
      return;
    }

    const connect = () => {
      if (wsRef.current?.readyState === WebSocket.OPEN) return;
      
      setIsConnecting(true);
      setIsAuthenticated(false);
      const ws = new WebSocket(WEBSOCKET_URL);
      
      ws.onopen = () => {
        console.log('WebSocket connected, authenticating...');
        setIsConnected(true);
        // Send authentication message
        ws.send(JSON.stringify({ type: 'auth', token: tokenRef.current }));
      };
      
      ws.onmessage = async (event) => {
        try {
          const data = JSON.parse(event.data);
          
          if (data.type === 'auth_success') {
            console.log('WebSocket authenticated');
            setIsAuthenticated(true);
            setIsConnecting(false);
            onVoiceEnabled?.(data.voice_enabled || false);
            onImageGenEnabled?.(data.image_generation_enabled || false);
          } else if (data.type === 'auth_error') {
            console.error('WebSocket auth failed:', data.message);
            setIsAuthenticated(false);
            setIsConnecting(false);
            onAuthError?.(data.message);
          } else if (data.type === 'pong') {
            onVoiceEnabled?.(data.voice_enabled || false);
            onImageGenEnabled?.(data.image_generation_enabled || false);
          } else {
            onMessage?.(data);
          }
        } catch (e) {
          console.error('Parse error:', e);
        }
      };
      
      ws.onclose = () => {
        console.log('WebSocket disconnected');
        setIsConnected(false);
        setIsConnecting(false);
        setIsAuthenticated(false);
        // Only reconnect if we have a token
        if (tokenRef.current) {
        reconnectTimeoutRef.current = setTimeout(connect, 3000);
        }
      };
      
      ws.onerror = () => {
        setIsConnected(false);
        setIsAuthenticated(false);
      };
      
      wsRef.current = ws;
    };
    
    connect();
    
    return () => {
      if (reconnectTimeoutRef.current) clearTimeout(reconnectTimeoutRef.current);
      if (wsRef.current) wsRef.current.close();
    };
  }, [token, onMessage, onVoiceEnabled, onImageGenEnabled, onAuthError]);

  return {
    isConnected,
    isConnecting,
    isAuthenticated,
    send,
    sendChat,
    analyzeImage,
    analyzeFile,
    generateImage,
    wsRef, // Expose WebSocket ref for user chat
  };
}
