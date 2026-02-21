import React, { useState, useEffect, useRef, useCallback } from 'react';
import { Sidebar } from './components/layout';
import { ChatArea } from './components/chat';
import { VoiceMode } from './components/voice';
import { Settings } from './components/settings';
import { EmailPage } from './components/email';
import { UserSearch, ConnectionRequests, UserChatPage } from './components/social';
import { LoginPage } from './pages/LoginPage';
import { AuthProvider, useAuth } from './contexts/AuthContext';
import { useWebSocket } from './hooks/useWebSocket';
import { useChats } from './hooks/useChats';
import { useAudio } from './hooks/useAudio';
import { useFileUpload } from './hooks/useFileUpload';
import { isElectron, API_URL } from './utils/constants';

// File type display info
const FILE_TYPE_INFO = {
  image: { emoji: '🖼️', label: 'Image' },
  pdf: { emoji: '📄', label: 'PDF' },
  pptx: { emoji: '📊', label: 'PowerPoint' },
  markdown: { emoji: '📝', label: 'Markdown' },
  audio: { emoji: '🎵', label: 'Audio' },
};

function MainApp() {
  const { user, token, logout, isAuthenticated } = useAuth();
  
  // State
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState('');
  const [voiceInput, setVoiceInput] = useState('');
  const [isProcessing, setIsProcessing] = useState(false);
  const [mode, setMode] = useState('text');
  const [isRecording, setIsRecording] = useState(false);
  const [voiceStatus, setVoiceStatus] = useState('idle');
  const [voiceEnabled, setVoiceEnabled] = useState(false);
  const [imageGenEnabled, setImageGenEnabled] = useState(false);
  const [selectedFile, setSelectedFile] = useState(null);
  const [uploadStatus, setUploadStatus] = useState(null);
  const [currentChatId, setCurrentChatId] = useState(null);
  const [sidebarWidth, setSidebarWidth] = useState(280);
  const [isResizing, setIsResizing] = useState(false);
  const [showSettings, setShowSettings] = useState(false);
  
  // Social chat state
  const [userChats, setUserChats] = useState([]);
  const [currentUserChat, setCurrentUserChat] = useState(null);
  const [showUserSearch, setShowUserSearch] = useState(false);
  const [showConnectionRequests, setShowConnectionRequests] = useState(false);
  
  // User settings state (for avatar)
  const [userSettings, setUserSettings] = useState(null);

  // Refs
  const recognitionRef = useRef(null);
  const modeRef = useRef(mode);
  const resizeRef = useRef(null);

  // Custom hooks
  const { isSpeaking, playAudio, speakBrowser, stopAudio } = useAudio();
  const { uploadFile, uploading: fileUploading, error: uploadError } = useFileUpload();
  const { 
    chats, 
    fetchChats, 
    createChat, 
    getChat, 
    deleteChat, 
    updateChatTitle,
    clearChatMessages 
  } = useChats();

  // Keep mode ref updated
  useEffect(() => {
    modeRef.current = mode;
  }, [mode]);

  // Handle incoming messages
  const handleMessage = useCallback(async (data) => {
    if (data.type === 'response') {
      setMessages(prev => [...prev, { role: 'assistant', content: data.message }]);
      setIsProcessing(false);

      // Update chat list to reflect new message
      fetchChats();

      // Play audio if in voice mode
      if (modeRef.current === 'voice') {
        setVoiceStatus('speaking');
        if (data.audio) {
          await playAudio(data.audio);
        } else {
          await speakBrowser(data.message);
        }
        setVoiceStatus('idle');
      }
    } else if (data.type === 'image_generated') {
      // Prefer MinIO URL if available, otherwise use base64
      const imageSource = data.image_url || `data:image/png;base64,${data.image}`;
      setMessages(prev => [...prev, { 
        role: 'assistant', 
        content: `🎨 Generated: "${data.prompt}"`,
        generatedImage: imageSource,
        imageSize: `${data.width}x${data.height}`
      }]);
      setIsProcessing(false);
      fetchChats();
    } else if (data.type === 'error') {
      setIsProcessing(false);
      setVoiceStatus('idle');
      setMessages(prev => [...prev, { role: 'assistant', content: `Error: ${data.message}` }]);
    } 
    // Handle user chat messages for sidebar updates
    else if (data.type === 'user_message_received' || data.type === 'user_message_sent') {
      // Update user chats list to show new message preview
      setUserChats(prev => {
        const chatId = data.user_chat_id;
        return prev.map(chat => {
          if (chat.id === chatId) {
            return {
              ...chat,
              last_message: data.message,
              last_message_at: data.message.created_at,
              unread_count: data.type === 'user_message_received' && modeRef.current !== 'people'
                ? (chat.unread_count || 0) + 1
                : chat.unread_count,
            };
          }
          return chat;
        }).sort((a, b) => {
          const dateA = a.last_message_at ? new Date(a.last_message_at) : new Date(0);
          const dateB = b.last_message_at ? new Date(b.last_message_at) : new Date(0);
          return dateB - dateA;
        });
      });
    }
    // Handle user status changes
    else if (data.type === 'user_status_changed') {
      // Update participant status in user chats list
      setUserChats(prev => prev.map(chat => {
        if (chat.participant?.id === data.user_id) {
          return {
            ...chat,
            participant: {
              ...chat.participant,
              status: data.status,
            },
          };
        }
        return chat;
      }));
    }
  }, [playAudio, speakBrowser, fetchChats]);

  const handleAuthError = useCallback((message) => {
    console.error('Auth error:', message);
    logout();
  }, [logout]);

  const { 
    isConnected, 
    isConnecting, 
    isAuthenticated: wsAuthenticated,
    sendChat, 
    analyzeImage, 
    analyzeFile, 
    generateImage,
    wsRef, // WebSocket ref for user chat
  } = useWebSocket({
    token,
    onMessage: handleMessage,
    onVoiceEnabled: setVoiceEnabled,
    onImageGenEnabled: setImageGenEnabled,
    onAuthError: handleAuthError,
  });

  // Fetch user chats and connections
  const fetchUserChats = useCallback(async () => {
    try {
      // Fetch both existing chats and connections
      const [chatsResponse, connectionsResponse] = await Promise.all([
        fetch(`${API_URL}/api/social/chats`, {
          headers: { 'Authorization': `Bearer ${token}` },
        }),
        fetch(`${API_URL}/api/social/connections?status=connected`, {
          headers: { 'Authorization': `Bearer ${token}` },
        }),
      ]);

      let chats = [];
      let connections = [];

      if (chatsResponse.ok) {
        const chatsData = await chatsResponse.json();
        chats = chatsData.chats || [];
      }

      if (connectionsResponse.ok) {
        const connectionsData = await connectionsResponse.json();
        connections = connectionsData.connections || [];
      }

      // Create a map of users who already have chats
      const usersWithChats = new Set(chats.map(c => c.participant?.id));

      // Add connected users who don't have chats yet
      const additionalUsers = connections
        .filter(conn => !usersWithChats.has(conn.user?.id))
        .map(conn => ({
          id: `connection-${conn.user?.id}`, // Temporary ID until chat is created
          participant: conn.user,
          last_message: null,
          last_message_at: null,
          unread_count: 0,
          ai_enabled: false,
          created_at: conn.created_at,
          isConnectionOnly: true, // Flag to indicate no chat exists yet
        }));

      // Combine and sort: chats with messages first, then by date
      const combined = [...chats, ...additionalUsers].sort((a, b) => {
        // Chats with messages come first
        if (a.last_message && !b.last_message) return -1;
        if (!a.last_message && b.last_message) return 1;
        
        // Then sort by last message time or created time
        const dateA = a.last_message_at ? new Date(a.last_message_at) : new Date(a.created_at);
        const dateB = b.last_message_at ? new Date(b.last_message_at) : new Date(b.created_at);
        return dateB - dateA;
      });

      setUserChats(combined);
    } catch (err) {
      console.error('Error fetching user chats:', err);
    }
  }, [token]);

  // Fetch user settings (for avatar and preferences)
  const fetchUserSettings = useCallback(async () => {
    try {
      const response = await fetch(`${API_URL}/api/settings`, {
        headers: { 'Authorization': `Bearer ${token}` },
      });
      
      if (response.ok) {
        const data = await response.json();
        setUserSettings(data);
      }
    } catch (err) {
      console.error('Error fetching user settings:', err);
    }
  }, [token]);

  // Load chats on auth
  useEffect(() => {
    if (isAuthenticated && wsAuthenticated) {
      fetchChats().then(chatList => {
        if (chatList && chatList.length > 0 && !currentChatId) {
          // Select the first chat
          handleSelectChat(chatList[0].id);
        }
      });
      
      // Also fetch user chats
      fetchUserChats();
      
      // Fetch user settings (for avatar)
      fetchUserSettings();
    }
  }, [isAuthenticated, wsAuthenticated]);

  // Handle selecting a user chat
  const handleSelectUserChat = useCallback(async (chat) => {
    // If this is just a connection without a chat, create the chat first
    if (chat.isConnectionOnly) {
      try {
        const response = await fetch(
          `${API_URL}/api/social/chats/start/${chat.participant.id}`,
          {
            method: 'POST',
            headers: {
              'Authorization': `Bearer ${token}`,
            },
          }
        );
        
        if (response.ok) {
          const newChat = await response.json();
          // Update the chat in the list with the real chat data
          setUserChats(prev => prev.map(c => 
            c.id === chat.id ? { ...newChat, participant: chat.participant } : c
          ));
          setCurrentUserChat({ ...newChat, participant: chat.participant });
        } else {
          console.error('Failed to create chat');
          return;
        }
      } catch (err) {
        console.error('Error creating chat:', err);
        return;
      }
    } else {
      setCurrentUserChat(chat);
    }
    setMode('people');
  }, [token]);

  // Load chat messages when switching chats
  const handleSelectChat = useCallback(async (chatId) => {
    setCurrentChatId(chatId);
    setMessages([]);
    
    const chat = await getChat(chatId);
    if (chat && chat.messages) {
      setMessages(chat.messages.map(msg => ({
        role: msg.role,
        content: msg.content,
        file: msg.file,
        generatedImage: msg.generated_image,
      })));
    }
  }, [getChat]);

  // Create new chat
  const handleNewChat = useCallback(async () => {
    const newChat = await createChat();
    if (newChat) {
      setCurrentChatId(newChat.id);
      setMessages([]);
    }
  }, [createChat]);

  // Delete chat
  const handleDeleteChat = useCallback(async (chatId) => {
    await deleteChat(chatId);
    if (currentChatId === chatId) {
      // Select another chat or create new
      if (chats.length > 1) {
        const otherChat = chats.find(c => c.id !== chatId);
        if (otherChat) {
          handleSelectChat(otherChat.id);
        }
      } else {
        handleNewChat();
      }
    }
  }, [deleteChat, currentChatId, chats, handleSelectChat, handleNewChat]);

  // Rename chat
  const handleRenameChat = useCallback(async (chatId, newTitle) => {
    await updateChatTitle(chatId, newTitle);
  }, [updateChatTitle]);

  // Speech recognition
  const startListening = useCallback(() => {
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRecognition) {
      alert('Speech recognition is not supported in this browser.');
      return;
    }

    if (recognitionRef.current) {
      recognitionRef.current.stop();
    }

    try {
      const recognition = new SpeechRecognition();
      recognitionRef.current = recognition;
      recognition.continuous = false;
      recognition.interimResults = false;
      recognition.lang = 'en-US';

      recognition.onstart = () => {
        setIsRecording(true);
        setVoiceStatus('listening');
      };

      recognition.onresult = (event) => {
        const transcript = event.results[0][0].transcript;
        setIsRecording(false);
        recognitionRef.current = null;

        if (transcript.trim() && currentChatId) {
          setMessages(prev => [...prev, { role: 'user', content: transcript }]);
          setIsProcessing(true);
          setVoiceStatus('processing');
          sendChat(transcript, currentChatId, true);
        } else {
          setVoiceStatus('idle');
        }
      };

      recognition.onerror = (event) => {
        setIsRecording(false);
        recognitionRef.current = null;
        setVoiceStatus('idle');

        if (event.error === 'not-allowed') {
          alert('Microphone access denied.');
        } else if (event.error === 'network') {
          alert('Speech recognition requires internet. Your AI is still 100% local!');
        }
      };

      recognition.onend = () => {
        setIsRecording(false);
        recognitionRef.current = null;
      };

      recognition.start();
    } catch (error) {
      console.error('Failed to start recognition:', error);
      setVoiceStatus('idle');
    }
  }, [sendChat, currentChatId]);

  const stopListening = useCallback(() => {
    if (recognitionRef.current) {
      recognitionRef.current.stop();
      recognitionRef.current = null;
    }
    setIsRecording(false);
    setVoiceStatus('idle');
  }, []);

  // Stop voice when switching to text mode
  useEffect(() => {
    if (mode === 'text') {
      stopListening();
      stopAudio();
      setVoiceStatus('idle');
    }
  }, [mode, stopListening, stopAudio]);

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      if (recognitionRef.current) recognitionRef.current.stop();
      stopAudio();
    };
  }, [stopAudio]);

  // Sidebar resize handlers
  const handleResizeStart = useCallback((e) => {
    e.preventDefault();
    setIsResizing(true);
    resizeRef.current = {
      startX: e.clientX,
      startWidth: sidebarWidth,
    };
  }, [sidebarWidth]);

  const handleResizeMove = useCallback((e) => {
    if (!isResizing || !resizeRef.current) return;
    
    const delta = e.clientX - resizeRef.current.startX;
    const newWidth = Math.min(Math.max(200, resizeRef.current.startWidth + delta), 500);
    setSidebarWidth(newWidth);
  }, [isResizing]);

  const handleResizeEnd = useCallback(() => {
    setIsResizing(false);
    resizeRef.current = null;
  }, []);

  // Global mouse events for resize
  useEffect(() => {
    if (isResizing) {
      document.addEventListener('mousemove', handleResizeMove);
      document.addEventListener('mouseup', handleResizeEnd);
      document.body.style.cursor = 'col-resize';
      document.body.style.userSelect = 'none';
    }
    
    return () => {
      document.removeEventListener('mousemove', handleResizeMove);
      document.removeEventListener('mouseup', handleResizeEnd);
      document.body.style.cursor = '';
      document.body.style.userSelect = '';
    };
  }, [isResizing, handleResizeMove, handleResizeEnd]);

  // Send text message (with optional file)
  const sendMessage = useCallback(async () => {
    if ((!input.trim() && !selectedFile) || !isConnected || isProcessing || !currentChatId) return;

    // Don't send if file is selected but not yet uploaded
    if (selectedFile && !selectedFile.uploaded) {
      alert('Please wait for file upload to complete');
      return;
    }

    const fileTypeInfo = selectedFile ? FILE_TYPE_INFO[selectedFile.type] : null;
    const defaultPrompt = fileTypeInfo 
      ? `Analyze this ${fileTypeInfo.label.toLowerCase()}` 
      : "Analyze this file";
    const userMessage = input.trim() || defaultPrompt;
    
    // Check for image generation command
    const imageGenMatch = userMessage.match(/^\/(imagine|generate|img)\s+(.+)/i);
    if (imageGenMatch && imageGenEnabled) {
      const prompt = imageGenMatch[2].trim();
    setMessages(prev => [...prev, { 
      role: 'user', 
      content: userMessage,
        isImageGen: true 
    }]);
      setInput('');
      setIsProcessing(true);
      generateImage(prompt, currentChatId);
      return;
    }

    setInput('');
    setIsProcessing(true);

    if (selectedFile) {
      // File is already uploaded to MinIO (done in ChatInput)
      // Just use the stored metadata
      const fileData = {
        file_id: selectedFile.file_id,
        url: selectedFile.url,
        filename: selectedFile.name,
        content_type: selectedFile.content_type,
        size: selectedFile.size,
        type: selectedFile.type,
        previewUrl: selectedFile.previewUrl,
      };
      
      setMessages(prev => [...prev, { 
        role: 'user', 
        content: userMessage,
        file: fileData
      }]);
      
      setUploadStatus('processing');
      
      // Create file info object for database storage
      const fileInfo = {
        file_id: selectedFile.file_id,
        url: selectedFile.url,
        filename: selectedFile.name,
        content_type: selectedFile.content_type,
        size: selectedFile.size,
        type: selectedFile.type,
      };
      
      // Send to WebSocket with file URL and metadata
      if (selectedFile.type === 'image') {
        analyzeImage(selectedFile.url, currentChatId, userMessage, false, fileInfo);
      } else {
        analyzeFile(selectedFile.url, currentChatId, selectedFile.name, userMessage, false, fileInfo);
      }
      
      setUploadStatus(null);
      setSelectedFile(null);
    } else {
      // Text-only message
      setMessages(prev => [...prev, { 
        role: 'user', 
        content: userMessage,
        file: null
      }]);
      sendChat(userMessage, currentChatId, false);
    }
  }, [input, selectedFile, isConnected, isProcessing, currentChatId, sendChat, analyzeImage, analyzeFile, generateImage, imageGenEnabled]);

  // Send voice message
  const sendVoiceMessage = useCallback((message) => {
    if (!currentChatId) return;
    setMessages(prev => [...prev, { role: 'user', content: message }]);
    setIsProcessing(true);
    setVoiceStatus('processing');
    sendChat(message, currentChatId, true);
  }, [sendChat, currentChatId]);

  // Handle suggestion click
  const handleSuggestion = useCallback((text) => {
    if (mode === 'voice') {
      sendVoiceMessage(text);
    } else {
      setInput(text);
    }
  }, [mode, sendVoiceMessage]);

  // Clear conversation
  const handleClearHistory = useCallback(async () => {
    if (!currentChatId) return;
    await clearChatMessages(currentChatId);
    setMessages([]);
  }, [currentChatId, clearChatMessages]);

  // Memoized file handlers
  const handleFileSelect = useCallback((fileData) => {
    setSelectedFile(fileData);
  }, []);

  const handleFileClear = useCallback(() => {
    setSelectedFile(prev => {
      if (prev?.previewUrl?.startsWith('blob:')) {
        URL.revokeObjectURL(prev.previewUrl);
      }
      return null;
    });
  }, []);

  // Upload file to MinIO (called by ChatInput on file select)
  const handleFileUpload = useCallback(async (file) => {
    return await uploadFile(file, token);
  }, [uploadFile, token]);

  return (
      <div className={`app-container ${isResizing ? 'resizing' : ''}`}>
        <Sidebar
          mode={mode}
          setMode={setMode}
          voiceEnabled={voiceEnabled}
          onClearHistory={handleClearHistory}
          isConnected={isConnected && wsAuthenticated}
          isConnecting={isConnecting}
          user={user}
          token={token}
          onLogout={logout}
          chats={chats}
          currentChatId={currentChatId}
          onSelectChat={handleSelectChat}
          onNewChat={handleNewChat}
          onDeleteChat={handleDeleteChat}
          onRenameChat={handleRenameChat}
          userChats={userChats}
          currentUserChatId={currentUserChat?.id}
          onSelectUserChat={handleSelectUserChat}
          onSearchUsers={() => setShowUserSearch(true)}
          onViewRequests={() => setShowConnectionRequests(true)}
          width={sidebarWidth}
          onOpenSettings={() => setShowSettings(true)}
          userAvatarUrl={userSettings?.appearance?.avatar_url}
        />
        
        {/* Resizer */}
        <div 
          className="sidebar-resizer"
          onMouseDown={handleResizeStart}
        />

        {mode === 'email' ? (
          <EmailPage 
            token={token}
            onBack={() => setMode('text')}
          />
        ) : mode === 'people' ? (
          currentUserChat ? (
            <UserChatPage
              token={token}
              chatId={currentUserChat.id}
              participant={currentUserChat.participant}
              onBack={() => {
                setCurrentUserChat(null);
                setMode('text');
              }}
              ws={wsRef?.current}
              currentUserId={user?.id}
              currentUserAvatarUrl={userSettings?.appearance?.avatar_url}
              currentUsername={user?.username}
            />
          ) : (
            <div className="people-welcome">
              <div className="people-welcome-content">
                <h2>👥 People</h2>
                <p>Connect with others and start chatting!</p>
                <button 
                  className="find-people-btn"
                  onClick={() => setShowUserSearch(true)}
                >
                  Find People
                </button>
              </div>
            </div>
          )
        ) : mode === 'text' ? (
          <ChatArea
            messages={messages}
            input={input}
            setInput={setInput}
            onSend={sendMessage}
            onSuggestion={handleSuggestion}
            isConnected={isConnected && wsAuthenticated}
            isProcessing={isProcessing}
            uploadStatus={uploadStatus}
            selectedFile={selectedFile}
            onFileSelect={handleFileSelect}
            onFileClear={handleFileClear}
            onFileUpload={handleFileUpload}
            imageGenEnabled={imageGenEnabled}
            userAvatarUrl={userSettings?.appearance?.avatar_url}
          />
        ) : (
          <VoiceMode
            messages={messages}
            voiceStatus={voiceStatus}
            voiceInput={voiceInput}
            setVoiceInput={setVoiceInput}
          isConnected={isConnected && wsAuthenticated}
            isProcessing={isProcessing}
            isRecording={isRecording}
            isSpeaking={isSpeaking}
            onSend={sendVoiceMessage}
            onStartListening={startListening}
            onStopListening={stopListening}
            onStopAudio={stopAudio}
            onSuggestion={handleSuggestion}
          />
        )}

        {/* Settings Modal */}
        <Settings
          isOpen={showSettings}
          onClose={() => setShowSettings(false)}
          user={user}
          token={token}
          onSave={fetchUserSettings}
        />

        {/* User Search Modal */}
        {showUserSearch && (
          <UserSearch
            token={token}
            onClose={() => setShowUserSearch(false)}
            onConnect={() => {
              // Refresh user chats after connection
              fetchUserChats();
            }}
          />
        )}

        {/* Connection Requests Modal */}
        {showConnectionRequests && (
          <div className="modal-overlay">
            <div className="modal-container">
              <ConnectionRequests
                token={token}
                onAccept={(requestId, newChat, fromUser) => {
                  // Refresh user chats list
                  fetchUserChats();
                  
                  // If a new chat was created, add it to the list and open it
                  if (newChat) {
                    setUserChats(prev => {
                      // Check if chat already exists
                      const exists = prev.some(c => c.id === newChat.id);
                      if (exists) return prev;
                      return [newChat, ...prev];
                    });
                    
                    // Open the new chat
                    setCurrentUserChat(newChat);
                    setMode('people');
                    setShowConnectionRequests(false);
                  }
                }}
                onDecline={() => {}}
                onClose={() => setShowConnectionRequests(false)}
              />
            </div>
          </div>
        )}
      </div>
  );
}

function App() {
  return (
    <AuthProvider>
      <AppRouter />
    </AuthProvider>
  );
}

function AppRouter() {
  const { isAuthenticated, loading } = useAuth();

  if (loading) {
    return (
      <div className="loading-screen">
        <div className="loading-spinner"></div>
        <p>Loading...</p>
      </div>
    );
  }

  if (!isAuthenticated) {
    return <LoginPage />;
  }

  return <MainApp />;
}

export default App;
