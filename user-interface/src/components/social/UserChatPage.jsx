import React, { useState, useEffect, useRef, useCallback } from 'react';
import { 
  Send, Paperclip, Bot, Image, File, Smile, MoreVertical,
  ArrowLeft, Phone, Video, Info, Check, CheckCheck, Clock,
  X, Loader2, Download, ImagePlus
} from 'lucide-react';
import { API_URL } from '../../utils/constants';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { Prism as SyntaxHighlighter } from 'react-syntax-highlighter';
import { oneDark } from 'react-syntax-highlighter/dist/esm/styles/prism';
import styles from './styles.module.css';
import jarvisLogo from '../../assets/logo.png';

// Emoji picker simple version
const QUICK_EMOJIS = ['👍', '❤️', '😂', '😮', '😢', '🙏'];

// Predefined greeting suggestions for new chats
const GREETING_SUGGESTIONS = [
  '👋 Hey! How are you?',
  '🌟 Nice to connect with you!',
  '💬 What\'s on your mind?',
  '🎉 Great to meet you!',
];

export function UserChatPage({ 
  token, 
  chatId, 
  participant, 
  onBack, 
  ws,
  currentUserId,
  currentUserAvatarUrl,
  currentUsername 
}) {
  const [messages, setMessages] = useState([]);
  const [newMessage, setNewMessage] = useState('');
  const [loading, setLoading] = useState(true);
  const [sending, setSending] = useState(false);
  const [aiEnabled, setAiEnabled] = useState(false);
  const [showEmojis, setShowEmojis] = useState(false);
  const [typingUsers, setTypingUsers] = useState({});
  const [uploadingFile, setUploadingFile] = useState(false);
  const [actualChatId, setActualChatId] = useState(null);
  const [pastedImage, setPastedImage] = useState(null);
  const [participantStatus, setParticipantStatus] = useState(participant?.status || 'offline');
  
  const messagesEndRef = useRef(null);
  const fileInputRef = useRef(null);
  const typingTimeoutRef = useRef(null);
  const inputRef = useRef(null);
  
  // Update participant status when prop changes
  useEffect(() => {
    if (participant?.status) {
      setParticipantStatus(participant.status);
    }
  }, [participant?.status]);

  // Check if we have a valid chat ID (not a connection- prefix)
  const isValidChatId = (id) => id && !id.startsWith('connection-');

  // Create chat if needed and get actual chat ID
  useEffect(() => {
    const initChat = async () => {
      if (isValidChatId(chatId)) {
        setActualChatId(chatId);
      } else if (participant?.id) {
        // Need to create the chat first
        try {
          const response = await fetch(
            `${API_URL}/api/social/chats/start/${participant.id}`,
            {
              method: 'POST',
              headers: {
                'Authorization': `Bearer ${token}`,
              },
            }
          );
          
          if (response.ok) {
            const newChat = await response.json();
            setActualChatId(newChat.id);
          }
        } catch (err) {
          console.error('Error creating chat:', err);
        }
      }
    };
    
    initChat();
  }, [chatId, participant?.id, token]);

  // Scroll to bottom with delay to ensure DOM is updated
  const scrollToBottom = useCallback((immediate = false) => {
    if (immediate) {
      messagesEndRef.current?.scrollIntoView({ behavior: 'auto' });
    } else {
      setTimeout(() => {
        messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
      }, 100);
    }
  }, []);

  // Auto-scroll when messages change
  useEffect(() => {
    if (messages.length > 0 && !loading) {
      scrollToBottom(false);
    }
  }, [messages, loading, scrollToBottom]);

  // Fetch messages when we have a valid chat ID
  useEffect(() => {
    if (actualChatId) {
      fetchMessages();
    }
  }, [actualChatId]);

  // Listen for WebSocket messages
  useEffect(() => {
    if (!ws || !actualChatId) return;

    const handleWsMessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        
        // Handle status changes globally (not tied to chat_id)
        if (data.type === 'user_status_changed' && data.user_id === participant?.id) {
          setParticipantStatus(data.status);
          return;
        }
        
        // Skip messages not for this chat
        if (data.user_chat_id && data.user_chat_id !== actualChatId) return;

        switch (data.type) {
          case 'user_message_received':
            // Only add if it's from other user (not our own optimistic message)
            if (data.message.sender_id !== currentUserId) {
              setMessages(prev => [...prev, data.message]);
              // Auto-scroll handled by useEffect
            }
            break;
          case 'user_message_sent':
            // Update optimistic message with real data (update ID and status)
            setMessages(prev => prev.map(msg => 
              msg.optimistic && msg.content === data.message.content
                ? { ...data.message, optimistic: false }
                : msg
            ));
            break;
          case 'ai_response_in_chat':
            setMessages(prev => [...prev, data.message]);
            // Auto-scroll handled by useEffect
            break;
          case 'typing_indicator':
            if (data.from_user_id !== currentUserId) {
              setTypingUsers(prev => ({
                ...prev,
                [data.from_user_id]: data.is_typing
              }));
            }
            break;
          case 'messages_read':
            // Update read status
            setMessages(prev => prev.map(msg => 
              msg.sender_id === currentUserId 
                ? { ...msg, status: 'read' }
                : msg
            ));
            break;
        }
      } catch (err) {
        console.error('WS message parse error:', err);
      }
    };

    ws.addEventListener('message', handleWsMessage);
    return () => ws.removeEventListener('message', handleWsMessage);
  }, [ws, actualChatId, currentUserId]);

  // Fetch messages from API
  const fetchMessages = async () => {
    if (!actualChatId) return;
    
    setLoading(true);
    try {
      const response = await fetch(
        `${API_URL}/api/social/chats/${actualChatId}/messages?limit=100`,
        {
          headers: {
            'Authorization': `Bearer ${token}`,
          },
        }
      );

      if (!response.ok) throw new Error('Failed to fetch messages');

      const data = await response.json();
      setMessages(data.messages || []);
      // Auto-scroll handled by useEffect

      // Send read receipt
      if (ws && ws.readyState === WebSocket.OPEN) {
        ws.send(JSON.stringify({
          type: 'read_receipt',
          user_chat_id: actualChatId,
          other_user_id: participant?.id,
        }));
      }
    } catch (err) {
      console.error('Error fetching messages:', err);
    } finally {
      setLoading(false);
    }
  };

  // Send message with optimistic UI
  const handleSend = async (messageContent = null, imageFile = null) => {
    // Auto-prefix with @AI when AI mode is enabled (unless already prefixed)
    let content = messageContent || newMessage.trim();
    if (aiEnabled && content && !content.startsWith('@AI')) {
      content = `@AI ${content}`;
    }
      
    if (!content && !imageFile && !pastedImage) return;
    if (!actualChatId) {
      console.error('No valid chat ID');
      return;
    }

    const imageToSend = imageFile || pastedImage;
    
    // Create optimistic message for instant UI feedback
    const optimisticMessage = {
      id: `temp-${Date.now()}`,
      sender_id: currentUserId,
      content: imageToSend ? `📷 Sending image...` : content,
      message_type: imageToSend ? 'image' : 'text',
      ai_enabled: aiEnabled,
      status: 'sending',
      created_at: new Date().toISOString(),
      optimistic: true,
    };

    // Add message to UI immediately
    setMessages(prev => [...prev, optimisticMessage]);
    setNewMessage('');
    setPastedImage(null);
    // Auto-scroll handled by useEffect

    setSending(true);
    try {
      // If there's an image, upload it first
      if (imageToSend) {
        const formData = new FormData();
        formData.append('file', imageToSend);
        
        const uploadResponse = await fetch(`${API_URL}/files/upload`, {
          method: 'POST',
          headers: { 'Authorization': `Bearer ${token}` },
          body: formData,
        });
        
        if (uploadResponse.ok) {
          const uploadData = await uploadResponse.json();
          
          // Update optimistic message with image
          setMessages(prev => prev.map(msg => 
            msg.id === optimisticMessage.id
              ? { ...msg, content: content || '📷 Image', file: { url: uploadData.url, filename: imageToSend.name } }
              : msg
          ));
          
          // Send via WebSocket
          if (ws && ws.readyState === WebSocket.OPEN) {
            ws.send(JSON.stringify({
              type: 'user_message',
              user_chat_id: actualChatId,
              content: content || '📷 Image',
              message_type: 'image',
              file: {
                file_id: uploadData.file_id,
                url: uploadData.url,
                filename: imageToSend.name,
                content_type: imageToSend.type,
                size: imageToSend.size,
              },
              ai_enabled: aiEnabled,
            }));
          }
        }
      } else {
        // Send text message via WebSocket for real-time delivery
        if (ws && ws.readyState === WebSocket.OPEN) {
          ws.send(JSON.stringify({
            type: 'user_message',
            user_chat_id: actualChatId,
            content: content,
            message_type: 'text',
            ai_enabled: aiEnabled,
          }));
        } else {
          // Fallback to API
          await fetch(`${API_URL}/api/social/chats/${actualChatId}/messages`, {
            method: 'POST',
            headers: {
              'Authorization': `Bearer ${token}`,
              'Content-Type': 'application/json',
            },
            body: JSON.stringify({
              content: content,
              message_type: 'text',
              ai_enabled: aiEnabled,
            }),
          });
          await fetchMessages();
        }
      }

      // Update optimistic message status to sent
      setMessages(prev => prev.map(msg => 
        msg.id === optimisticMessage.id
          ? { ...msg, status: 'sent' }
          : msg
      ));
    } catch (err) {
      console.error('Error sending message:', err);
      // Mark message as failed
      setMessages(prev => prev.map(msg => 
        msg.id === optimisticMessage.id
          ? { ...msg, status: 'failed', content: `❌ ${msg.content}` }
          : msg
      ));
    } finally {
      setSending(false);
    }
  };

  // Handle paste event for images
  const handlePaste = useCallback((e) => {
    const items = e.clipboardData?.items;
    if (!items) return;

    for (let item of items) {
      if (item.type.startsWith('image/')) {
        e.preventDefault();
        const file = item.getAsFile();
        if (file) {
          setPastedImage(file);
        }
        break;
      }
    }
  }, []);

  // Send greeting suggestion
  const handleGreeting = (greeting) => {
    handleSend(greeting);
  };

  // Handle typing indicator
  const handleTyping = () => {
    if (typingTimeoutRef.current) {
      clearTimeout(typingTimeoutRef.current);
    }

    // Send typing start
    if (ws && ws.readyState === WebSocket.OPEN && actualChatId) {
      ws.send(JSON.stringify({
        type: 'typing',
        user_chat_id: actualChatId,
        recipient_id: participant?.id,
        is_typing: true,
      }));
    }

    // Clear typing after 2 seconds
    typingTimeoutRef.current = setTimeout(() => {
      if (ws && ws.readyState === WebSocket.OPEN && actualChatId) {
        ws.send(JSON.stringify({
          type: 'typing',
          user_chat_id: actualChatId,
          recipient_id: participant?.id,
          is_typing: false,
        }));
      }
    }, 2000);
  };

  // Handle file upload
  const handleFileUpload = async (e) => {
    const file = e.target.files[0];
    if (!file) return;

    setUploadingFile(true);
    try {
      const formData = new FormData();
      formData.append('file', file);

      const uploadResponse = await fetch(`${API_URL}/files/upload`, {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${token}`,
        },
        body: formData,
      });

      if (!uploadResponse.ok) throw new Error('Upload failed');

      const uploadData = await uploadResponse.json();

      // Send file message
      if (ws && ws.readyState === WebSocket.OPEN && actualChatId) {
        ws.send(JSON.stringify({
          type: 'user_message',
          user_chat_id: actualChatId,
          content: `Sent a file: ${file.name}`,
          message_type: file.type.startsWith('image/') ? 'image' : 'file',
          file: {
            file_id: uploadData.file_id,
            url: uploadData.url,
            filename: file.name,
            content_type: file.type,
            size: file.size,
          },
        }));
      }
    } catch (err) {
      console.error('Error uploading file:', err);
    } finally {
      setUploadingFile(false);
      if (fileInputRef.current) {
        fileInputRef.current.value = '';
      }
    }
  };

  // Add reaction
  const handleReaction = async (messageId, emoji) => {
    try {
      await fetch(`${API_URL}/api/social/messages/${messageId}/reaction`, {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${token}`,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ emoji }),
      });

      setMessages(prev => prev.map(msg => {
        if (msg.id === messageId) {
          const reactions = msg.reactions.filter(r => r.user_id !== currentUserId);
          reactions.push({ user_id: currentUserId, emoji });
          return { ...msg, reactions };
        }
        return msg;
      }));
    } catch (err) {
      console.error('Error adding reaction:', err);
    }
    setShowEmojis(false);
  };

  // Format timestamp properly for messages
  const formatTime = (dateString) => {
    if (!dateString) return '';
    
    const date = new Date(dateString);
    const now = new Date();
    
    // Check if invalid date
    if (isNaN(date.getTime())) return '';
    
    // If today, show time only
    if (date.toDateString() === now.toDateString()) {
      return date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', hour12: true });
    }
    
    // If yesterday
    const yesterday = new Date(now);
    yesterday.setDate(yesterday.getDate() - 1);
    if (date.toDateString() === yesterday.toDateString()) {
      return `Yesterday ${date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', hour12: true })}`;
    }
    
    // If this week, show day and time
    const weekAgo = new Date(now);
    weekAgo.setDate(weekAgo.getDate() - 7);
    if (date > weekAgo) {
      return date.toLocaleDateString([], { weekday: 'short' }) + ' ' + 
             date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', hour12: true });
    }
    
    // Older - show date and time
    return date.toLocaleDateString([], { month: 'short', day: 'numeric' }) + ' ' +
           date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', hour12: true });
  };

  // Get message status icon
  const getStatusIcon = (status) => {
    switch (status) {
      case 'read':
        return <CheckCheck size={14} className={styles.statusRead} />;
      case 'delivered':
        return <CheckCheck size={14} />;
      case 'sent':
      default:
        return <Check size={14} />;
    }
  };

  // Check if typing
  const isTyping = Object.values(typingUsers).some(t => t);

  return (
    <div className={styles.userChatPage}>
      {/* Header */}
      <div className={styles.chatHeader}>
        <button className={styles.backBtn} onClick={onBack}>
          <ArrowLeft size={20} />
        </button>

        <div className={styles.headerUser}>
          <div className={styles.headerAvatar}>
            {participant?.avatar_url ? (
              <img src={participant.avatar_url} alt={participant.username} />
            ) : (
              <span>{participant?.username?.charAt(0).toUpperCase()}</span>
            )}
            <span className={`${styles.statusDot} ${styles[participantStatus]}`} />
          </div>
          <div className={styles.headerInfo}>
            <span className={styles.headerName}>
              {participant?.full_name || participant?.username}
            </span>
            <span className={`${styles.headerStatus} ${participantStatus === 'online' ? styles.statusOnline : ''}`}>
              {isTyping ? 'typing...' : participantStatus}
            </span>
          </div>
        </div>

        <div className={styles.headerActions}>
          <button className={styles.headerBtn} title="Voice Call">
            <Phone size={18} />
          </button>
          <button className={styles.headerBtn} title="Video Call">
            <Video size={18} />
          </button>
          <button className={styles.headerBtn} title="Info">
            <Info size={18} />
          </button>
        </div>
      </div>

      {/* Messages */}
      <div className={styles.messagesContainer}>
        {!actualChatId || loading ? (
          <div className={styles.loadingState}>
            <Loader2 size={32} className={styles.spinner} />
            <p>{!actualChatId ? 'Starting chat...' : 'Loading messages...'}</p>
          </div>
        ) : messages.length === 0 ? (
          <div className={styles.emptyChat}>
            <div className={styles.emptyChatIcon}>💬</div>
            <p>Start chatting with {participant?.full_name || participant?.username}</p>
            <span>Pick a greeting or type your own message!</span>
            <div className={styles.greetingSuggestions}>
              {GREETING_SUGGESTIONS.map((greeting, idx) => (
                <button
                  key={idx}
                  className={styles.greetingBtn}
                  onClick={() => handleGreeting(greeting)}
                >
                  {greeting}
                </button>
              ))}
            </div>
          </div>
        ) : (
          <>
            {messages.map((msg, index) => {
              const isOwn = msg.sender_id === currentUserId;
              const isAI = msg.sender_id === 'ai_assistant';
              const showOtherAvatar = !isOwn && (index === 0 || messages[index - 1].sender_id !== msg.sender_id);
              const showOwnAvatar = isOwn && (index === 0 || messages[index - 1].sender_id !== msg.sender_id);

              return (
                <div
                  key={msg.id || index}
                  className={`${styles.messageRow} ${isOwn ? styles.messageRowOwn : ''} ${isAI ? styles.messageRowAI : ''}`}
                >
                  {/* Other user's avatar (left side) - only for received messages */}
                  {!isOwn && showOtherAvatar && (
                    <div className={`${styles.messageAvatar} ${isAI ? styles.aiAvatar : ''}`}>
                      {isAI ? (
                        <img src={jarvisLogo} alt="JARVIS" className={styles.jarvisLogoAvatar} />
                      ) : participant?.avatar_url ? (
                        <img src={participant.avatar_url} alt="" />
                      ) : (
                        <span>{participant?.username?.charAt(0).toUpperCase()}</span>
                      )}
                    </div>
                  )}
                  {/* Spacer for alignment when no avatar shown */}
                  {!isOwn && !showOtherAvatar && !isAI && (
                    <div className={styles.avatarSpacer} />
                  )}

                  <div className={`${styles.messageBubble} ${isOwn ? styles.messageBubbleOwn : ''} ${isAI ? styles.messageBubbleAI : ''}`}>
                    {/* File/Image content */}
                    {msg.file && (
                      <div className={styles.messageFile}>
                        {msg.message_type === 'image' ? (
                          <img src={msg.file.url} alt={msg.file.filename} className={styles.messageImage} />
                        ) : (
                          <a href={msg.file.url} download={msg.file.filename} className={styles.fileDownload}>
                            <File size={20} />
                            <span>{msg.file.filename}</span>
                            <Download size={16} />
                          </a>
                        )}
                      </div>
                    )}

                    {/* Text content */}
                    {msg.message_type === 'ai_response' || isAI ? (
                      <div className={styles.aiContent}>
                        <ReactMarkdown
                          remarkPlugins={[remarkGfm]}
                          components={{
                            code({node, inline, className, children, ...props}) {
                              const match = /language-(\w+)/.exec(className || '');
                              return !inline && match ? (
                                <SyntaxHighlighter
                                  style={oneDark}
                                  language={match[1]}
                                  PreTag="div"
                                  {...props}
                                >
                                  {String(children).replace(/\n$/, '')}
                                </SyntaxHighlighter>
                              ) : (
                                <code className={className} {...props}>
                                  {children}
                                </code>
                              );
                            }
                          }}
                        >
                          {msg.content}
                        </ReactMarkdown>
                      </div>
                    ) : (
                      <p className={styles.messageText}>{msg.content}</p>
                    )}

                    {/* Reactions */}
                    {msg.reactions && msg.reactions.length > 0 && (
                      <div className={styles.messageReactions}>
                        {msg.reactions.map((r, i) => (
                          <span key={i} className={styles.reaction}>{r.emoji}</span>
                        ))}
                      </div>
                    )}

                    {/* Message meta */}
                    <div className={styles.messageMeta}>
                      <span className={styles.messageTime}>{formatTime(msg.created_at)}</span>
                      {isOwn && getStatusIcon(msg.status)}
                      {msg.ai_enabled && !isAI && <Bot size={12} className={styles.aiIndicator} />}
                    </div>
                  </div>

                  {/* Quick reaction button */}
                  <button 
                    className={styles.reactionBtn}
                    onClick={() => setShowEmojis(showEmojis === msg.id ? false : msg.id)}
                  >
                    <Smile size={14} />
                  </button>

                  {showEmojis === msg.id && (
                    <div className={styles.emojiPicker}>
                      {QUICK_EMOJIS.map(emoji => (
                        <button key={emoji} onClick={() => handleReaction(msg.id, emoji)}>
                          {emoji}
                        </button>
                      ))}
                    </div>
                  )}
                  
                  {/* Own avatar (right side) - only for sent messages */}
                  {isOwn && showOwnAvatar && (
                    <div className={`${styles.messageAvatar} ${styles.messageAvatarOwn}`}>
                      {currentUserAvatarUrl ? (
                        <img src={currentUserAvatarUrl} alt="" />
                      ) : (
                        <span>{currentUsername?.charAt(0).toUpperCase() || 'U'}</span>
                      )}
                    </div>
                  )}
                  {/* Spacer for alignment when no avatar shown */}
                  {isOwn && !showOwnAvatar && (
                    <div className={styles.avatarSpacer} />
                  )}
                </div>
              );
            })}
            <div ref={messagesEndRef} />
          </>
        )}
      </div>

      {/* Input */}
      <div className={styles.inputContainer}>
        {/* Pasted image preview */}
        {pastedImage && (
          <div className={styles.pastedImagePreview}>
            <img 
              src={URL.createObjectURL(pastedImage)} 
              alt="Pasted" 
              className={styles.pastedImageThumb}
            />
            <span className={styles.pastedImageName}>{pastedImage.name || 'Pasted image'}</span>
            <button 
              className={styles.removePastedImage}
              onClick={() => setPastedImage(null)}
            >
              <X size={16} />
            </button>
          </div>
        )}
        
        <div className={styles.inputRow}>
          <button
            className={`${styles.aiToggle} ${aiEnabled ? styles.aiToggleActive : ''}`}
            onClick={() => setAiEnabled(!aiEnabled)}
            title={aiEnabled ? "AI enabled - prefix with @AI" : "Enable AI assistance"}
          >
            <Bot size={20} />
          </button>

          <input
            type="file"
            ref={fileInputRef}
            onChange={handleFileUpload}
            style={{ display: 'none' }}
            accept="image/*,.pdf,.doc,.docx,.txt,.md"
          />

          <button
            className={styles.attachBtn}
            onClick={() => fileInputRef.current?.click()}
            disabled={uploadingFile}
          >
            {uploadingFile ? <Loader2 size={20} className={styles.spinner} /> : <Paperclip size={20} />}
          </button>

          <input
            type="text"
            ref={inputRef}
            className={styles.messageInput}
            placeholder={aiEnabled ? "Ask AI anything... (auto-prefixed with @AI)" : "Type a message... (paste images!)"}
            value={newMessage}
            onChange={(e) => {
              setNewMessage(e.target.value);
              handleTyping();
            }}
            onPaste={handlePaste}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                handleSend();
              }
            }}
          />

          <button
            className={styles.sendBtn}
            onClick={handleSend}
            disabled={sending || !actualChatId || (!newMessage.trim() && !uploadingFile)}
          >
            {sending ? <Loader2 size={20} className={styles.spinner} /> : <Send size={20} />}
          </button>
        </div>

        {aiEnabled && (
          <div className={styles.aiHint}>
            <Bot size={14} />
            <span>AI mode enabled! Your messages will be answered by AI and visible to both users.</span>
          </div>
        )}
      </div>
    </div>
  );
}

export default UserChatPage;
