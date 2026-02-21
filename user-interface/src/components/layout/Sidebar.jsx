import React, { useState, useEffect } from 'react';
import { 
  MessageSquare, Volume2, Trash2, Plus, Edit2, Check, X,
  LogOut, User, MoreVertical, Settings, Mail, Users, Search, UserPlus
} from 'lucide-react';
import logoImg from '../../assets/logo.png';
import styles from './styles.module.css';
import { NotificationBell } from '../social';
import { API_URL } from '../../utils/constants';

export function Sidebar({ 
  mode, 
  setMode, 
  voiceEnabled, 
  onClearHistory, 
  isConnected, 
  isConnecting,
  // Auth props
  user,
  token,
  onLogout,
  // Chat props
  chats = [],
  currentChatId,
  onSelectChat,
  onNewChat,
  onDeleteChat,
  onRenameChat,
  // User chat props
  userChats = [],
  currentUserChatId,
  onSelectUserChat,
  onSearchUsers,
  onViewRequests,
  // Resize prop
  width = 280,
  // Settings
  onOpenSettings,
  // User avatar
  userAvatarUrl,
}) {
  const connectionStatus = isConnected ? 'connected' : isConnecting ? 'connecting' : 'disconnected';
  const [editingChatId, setEditingChatId] = useState(null);
  const [editTitle, setEditTitle] = useState('');
  const [showUserMenu, setShowUserMenu] = useState(false);
  const [pendingRequestCount, setPendingRequestCount] = useState(0);
  
  // Fetch pending request count
  useEffect(() => {
    if (token) {
      fetchPendingCount();
    }
  }, [token]);

  const fetchPendingCount = async () => {
    try {
      const response = await fetch(`${API_URL}/api/social/connections/requests`, {
        headers: {
          'Authorization': `Bearer ${token}`,
        },
      });
      if (response.ok) {
        const data = await response.json();
        setPendingRequestCount(data.count || 0);
      }
    } catch (err) {
      console.error('Error fetching pending count:', err);
    }
  };

  // Format time for user chat - relative time display
  const formatTime = (dateString) => {
    if (!dateString) return '';
    
    const date = new Date(dateString);
    const now = new Date();
    
    // Check if invalid date
    if (isNaN(date.getTime())) return '';
    
    const diffMs = now - date;
    const diffMins = Math.floor(diffMs / 60000);
    const diffHours = Math.floor(diffMs / 3600000);
    const diffDays = Math.floor(diffMs / 86400000);
    
    // Just now (less than 1 minute)
    if (diffMins < 1) return 'now';
    
    // Minutes ago
    if (diffMins < 60) return `${diffMins}m`;
    
    // Hours ago (same day)
    if (diffHours < 24 && date.toDateString() === now.toDateString()) {
      return `${diffHours}h`;
    }
    
    // Yesterday
    const yesterday = new Date(now);
    yesterday.setDate(yesterday.getDate() - 1);
    if (date.toDateString() === yesterday.toDateString()) {
      return 'Yesterday';
    }
    
    // This week
    if (diffDays < 7) {
      return date.toLocaleDateString([], { weekday: 'short' });
    }
    
    // Older
    return date.toLocaleDateString([], { month: 'short', day: 'numeric' });
  };

  const handleStartEdit = (chat) => {
    setEditingChatId(chat.id);
    setEditTitle(chat.title);
  };

  const handleSaveEdit = async () => {
    if (editTitle.trim() && onRenameChat) {
      await onRenameChat(editingChatId, editTitle.trim());
    }
    setEditingChatId(null);
    setEditTitle('');
  };

  const handleCancelEdit = () => {
    setEditingChatId(null);
    setEditTitle('');
  };

  return (
    <aside className={styles.sidebar} style={{ width: `${width}px` }}>
      <div className={styles.sidebarHeader}>
        <div className={styles.sidebarLogo}>
          <img src={logoImg} alt="Jarvis" className={styles.logoIcon} />
          <div className={styles.logoText}>
            <h1>JARVIS</h1>
            <span>Personal AI Assistant</span>
          </div>
        </div>
        <div className={styles.headerActions}>
          {token && <NotificationBell token={token} />}
          <div className={`connection-indicator ${connectionStatus}`} title={connectionStatus} />
        </div>
      </div>

      {/* AI Chats List */}
      <div className={styles.chatsList}>
        <div className={styles.chatsHeader}>
          <div className={styles.chatsHeaderTitle}>
            <span>🤖 AI Chats</span>
            <span className={styles.chatCount}>{chats.length}</span>
          </div>
          <button className={styles.newChatBtn} onClick={onNewChat} title="New AI Chat">
            <Plus size={14} />
          </button>
        </div>
        
        <div className={styles.chatsItems}>
          {chats.length === 0 ? (
            <div className={styles.noChats}>
              <p>No AI chats yet</p>
              <button onClick={onNewChat}>Start a conversation</button>
            </div>
          ) : (
            chats.map((chat) => (
              <div 
                key={chat.id}
                className={`${styles.chatItem} ${currentChatId === chat.id ? styles.chatItemActive : ''}`}
              >
                {editingChatId === chat.id ? (
                  <div className={styles.chatEdit}>
                    <input
                      type="text"
                      value={editTitle}
                      onChange={(e) => setEditTitle(e.target.value)}
                      onKeyDown={(e) => {
                        if (e.key === 'Enter') handleSaveEdit();
                        if (e.key === 'Escape') handleCancelEdit();
                      }}
                      autoFocus
                    />
                    <button onClick={handleSaveEdit} className={styles.editAction}>
                      <Check size={14} />
                    </button>
                    <button onClick={handleCancelEdit} className={styles.editAction}>
                      <X size={14} />
                    </button>
                  </div>
                ) : (
                  <>
                    <div 
                      className={styles.chatItemContent}
                      onClick={() => {
                        setMode('text');
                        onSelectChat(chat.id);
                      }}
                    >
                      <MessageSquare size={16} className={styles.chatIcon} />
                      <div className={styles.chatInfo}>
                        <span className={styles.chatTitle}>{chat.title}</span>
                        {chat.last_message && (
                          <span className={styles.chatPreview}>{chat.last_message}</span>
                        )}
                      </div>
                    </div>
                    <div className={styles.chatActions}>
                      <button 
                        onClick={(e) => {
                          e.stopPropagation();
                          handleStartEdit(chat);
                        }}
                        className={styles.chatActionBtn}
                        title="Rename"
                      >
                        <Edit2 size={12} />
                      </button>
                      <button 
                        onClick={(e) => {
                          e.stopPropagation();
                          if (confirm('Delete this chat?')) {
                            onDeleteChat(chat.id);
                          }
                        }}
                        className={`${styles.chatActionBtn} ${styles.chatActionBtnDelete}`}
                        title="Delete"
                      >
                        <Trash2 size={12} />
                      </button>
                    </div>
                  </>
                )}
              </div>
            ))
          )}
        </div>
      </div>

      {/* User Conversations List */}
      <div className={styles.chatsList}>
        <div className={styles.chatsHeader}>
          <span>👥 Conversations</span>
          <div className={styles.chatsHeaderActions}>
            {pendingRequestCount > 0 && (
              <button 
                className={styles.requestsBadge}
                onClick={onViewRequests}
                title="View connection requests"
              >
                <UserPlus size={14} />
                {pendingRequestCount}
              </button>
            )}
            <button 
              className={styles.searchUsersBtn}
              onClick={onSearchUsers}
              title="Find people"
            >
              <Search size={14} />
            </button>
          </div>
        </div>
        
        <div className={styles.chatsItems}>
          {userChats.length === 0 ? (
            <div className={styles.noChats}>
              <p>No conversations yet</p>
              <button onClick={onSearchUsers}>Find people to chat</button>
            </div>
          ) : (
            userChats.map((chat) => (
              <div 
                key={chat.id}
                className={`${styles.chatItem} ${currentUserChatId === chat.id ? styles.chatItemActive : ''}`}
                onClick={() => onSelectUserChat(chat)}
              >
                <div className={styles.userChatAvatar}>
                  {chat.participant?.avatar_url ? (
                    <img src={chat.participant.avatar_url} alt="" />
                  ) : (
                    <span>{chat.participant?.username?.charAt(0).toUpperCase()}</span>
                  )}
                  <span className={`${styles.statusDot} ${styles[chat.participant?.status || 'offline']}`} />
                </div>
                <div className={styles.chatInfo}>
                  <span className={styles.chatTitle}>
                    {chat.participant?.full_name || chat.participant?.username}
                  </span>
                  <span className={styles.chatPreview}>
                    {chat.last_message 
                      ? chat.last_message.content 
                      : chat.isConnectionOnly 
                        ? '✨ New connection - Say hi!' 
                        : 'No messages yet'}
                  </span>
                </div>
                <div className={styles.chatMeta}>
                  {chat.last_message_at && (
                    <span className={styles.chatTime}>{formatTime(chat.last_message_at)}</span>
                  )}
                  {chat.unread_count > 0 && (
                    <span className={styles.unreadBadge}>{chat.unread_count}</span>
                  )}
                </div>
              </div>
            ))
          )}
        </div>
      </div>

      {/* Mode Dock */}
      <div className={styles.modeDock}>
        <button 
          className={`${styles.dockBtn} ${mode === 'text' ? styles.dockBtnActive : ''}`}
          onClick={() => setMode('text')}
          title="AI Chat"
        >
          <MessageSquare size={20} />
        </button>
        <button 
          className={`${styles.dockBtn} ${mode === 'voice' ? styles.dockBtnActive : ''}`}
          onClick={() => setMode('voice')}
          title="Voice Mode"
        >
          <Volume2 size={20} />
        </button>
        <button 
          className={`${styles.dockBtn} ${mode === 'people' ? styles.dockBtnActive : ''}`}
          onClick={() => setMode('people')}
          title="People"
        >
          <Users size={20} />
        </button>
        <button 
          className={`${styles.dockBtn} ${mode === 'email' ? styles.dockBtnActive : ''}`}
          onClick={() => setMode('email')}
          title="Email"
        >
          <Mail size={20} />
        </button>
      </div>

      {/* User Section */}
      <div className={styles.sidebarFooter}>
        {currentChatId && (
          <button className={styles.clearBtn} onClick={onClearHistory}>
            <Trash2 size={16} />
            Clear Messages
          </button>
        )}
        
        <div className={styles.userSection}>
          <div className={styles.userInfo} onClick={() => setShowUserMenu(!showUserMenu)}>
            <div className={styles.userAvatar}>
              {userAvatarUrl ? (
                <img src={userAvatarUrl} alt={user?.username} className={styles.userAvatarImg} />
              ) : (
                <User size={18} />
              )}
            </div>
            <div className={styles.userDetails}>
              <span className={styles.userName}>{user?.username || 'User'}</span>
              <span className={styles.userEmail}>{user?.email || ''}</span>
            </div>
            <MoreVertical size={16} className={styles.userMenuIcon} />
          </div>
          
          {showUserMenu && (
            <div className={styles.userMenu}>
              <button onClick={() => {
                setShowUserMenu(false);
                onOpenSettings && onOpenSettings();
              }}>
                <Settings size={16} />
                Settings
              </button>
              <button onClick={onLogout} className={styles.logoutBtn}>
                <LogOut size={16} />
                Logout
              </button>
            </div>
          )}
        </div>
      </div>
    </aside>
  );
}
