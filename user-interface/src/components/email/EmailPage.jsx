import React, { useState, useEffect, useCallback, useRef } from 'react';
import { 
  Mail, Inbox, Send, FileText, Trash2, Star, Search, 
  RefreshCw, ChevronLeft, Paperclip, Clock, User,
  AlertCircle, Loader2, MessageSquare, Sparkles, Shield,
  LogOut, Check, Download, File, Image, FileArchive,
  Plus, ChevronRight, Trash, ArrowLeft, ChevronDown, ChevronUp,
  MessageCircle, Expand, Minimize2, Reply, Forward, X, Edit3
} from 'lucide-react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { Prism as SyntaxHighlighter } from 'react-syntax-highlighter';
import { oneDark } from 'react-syntax-highlighter/dist/esm/styles/prism';
import { API_URL } from '../../utils/constants';
import styles from './styles.module.css';

// Email folders with icons
const OUTLOOK_FOLDERS = [
  { id: 'inbox', name: 'Inbox', icon: Inbox },
  { id: 'sentitems', name: 'Sent', icon: Send },
  { id: 'drafts', name: 'Drafts', icon: FileText },
  { id: 'deleteditems', name: 'Trash', icon: Trash2 },
];

const GMAIL_FOLDERS = [
  { id: 'inbox', name: 'Inbox', icon: Inbox },
  { id: 'sent', name: 'Sent', icon: Send },
  { id: 'drafts', name: 'Drafts', icon: FileText },
  { id: 'trash', name: 'Trash', icon: Trash2 },
  { id: 'starred', name: 'Starred', icon: Star },
];

// View states for the email page
const VIEW = {
  PROVIDER_SELECT: 'provider_select',
  ACCOUNT_SELECT: 'account_select',
  EMAIL_LIST: 'email_list',
};

export function EmailPage({ token, onBack }) {
  // View state
  const [currentView, setCurrentView] = useState(VIEW.PROVIDER_SELECT);
  
  // State
  const [emails, setEmails] = useState([]);
  const [selectedEmail, setSelectedEmail] = useState(null);
  const [selectedFolder, setSelectedFolder] = useState('inbox');
  const [isLoading, setIsLoading] = useState(false);
  const [isLoadingEmail, setIsLoadingEmail] = useState(false);
  const [error, setError] = useState(null);
  const [searchQuery, setSearchQuery] = useState('');
  const [totalCount, setTotalCount] = useState(0);
  
  // Provider selection state
  const [provider, setProvider] = useState(null); // 'outlook' | 'gmail'
  const [serviceStatus, setServiceStatus] = useState(null);
  const [allSavedAccounts, setAllSavedAccounts] = useState([]);
  const [isCheckingStatus, setIsCheckingStatus] = useState(true);
  
  // Current connected account
  const [connectedAccount, setConnectedAccount] = useState(null);
  
  // Credentials state
  const [userEmail, setUserEmail] = useState('');
  const [appPassword, setAppPassword] = useState(''); // For Gmail IMAP
  const [saveCredentials, setSaveCredentials] = useState(true);
  const [isConnecting, setIsConnecting] = useState(false);
  
  // AI Chat state
  const [aiPrompt, setAiPrompt] = useState('');
  const [chatMessages, setChatMessages] = useState([]); // Array of {role, content, timestamp}
  const [isAiProcessing, setIsAiProcessing] = useState(false);
  const chatContainerRef = useRef(null);
  
  // Thread/Conversation state
  const [conversationMessages, setConversationMessages] = useState([]);
  const [expandedMessages, setExpandedMessages] = useState(new Set());
  const [isLoadingConversation, setIsLoadingConversation] = useState(false);
  
  // Compose/Reply state
  const [showCompose, setShowCompose] = useState(false);
  const [composeMode, setComposeMode] = useState('new'); // 'new', 'reply', 'forward'
  const [composeTo, setComposeTo] = useState('');
  const [composeCc, setComposeCc] = useState('');
  const [composeSubject, setComposeSubject] = useState('');
  const [composeBody, setComposeBody] = useState('');
  const [isSending, setIsSending] = useState(false);
  const [sendError, setSendError] = useState('');
  
  // Resizer state
  const [sidebarWidth, setSidebarWidth] = useState(380);
  const [aiPanelWidth, setAiPanelWidth] = useState(320);
  const isResizing = useRef(false);
  const isResizingAi = useRef(false);
  const emailPageRef = useRef(null);

  // Get folder list based on provider
  const folders = provider === 'gmail' ? GMAIL_FOLDERS : OUTLOOK_FOLDERS;
  
  // Get saved accounts for current provider
  const providerAccounts = allSavedAccounts.filter(a => a.provider === provider);

  // Sidebar resizer handlers
  const handleMouseDown = useCallback((e) => {
    isResizing.current = true;
    document.body.style.cursor = 'col-resize';
    document.body.style.userSelect = 'none';
  }, []);

  // AI Panel resizer handlers
  const handleAiMouseDown = useCallback((e) => {
    isResizingAi.current = true;
    document.body.style.cursor = 'col-resize';
    document.body.style.userSelect = 'none';
  }, []);

  const handleMouseMove = useCallback((e) => {
    if (!emailPageRef.current) return;
    
    const containerRect = emailPageRef.current.getBoundingClientRect();
    
    // Handle sidebar resizing
    if (isResizing.current) {
      const newWidth = e.clientX - containerRect.left;
      if (newWidth >= 280 && newWidth <= 600) {
        setSidebarWidth(newWidth);
      }
    }
    
    // Handle AI panel resizing (from right edge)
    if (isResizingAi.current) {
      const newWidth = containerRect.right - e.clientX;
      if (newWidth >= 250 && newWidth <= 500) {
        setAiPanelWidth(newWidth);
      }
    }
  }, []);

  const handleMouseUp = useCallback(() => {
    isResizing.current = false;
    isResizingAi.current = false;
    document.body.style.cursor = '';
    document.body.style.userSelect = '';
  }, []);

  // Add/remove mouse event listeners for resizing
  useEffect(() => {
    document.addEventListener('mousemove', handleMouseMove);
    document.addEventListener('mouseup', handleMouseUp);
    
    return () => {
      document.removeEventListener('mousemove', handleMouseMove);
      document.removeEventListener('mouseup', handleMouseUp);
    };
  }, [handleMouseMove, handleMouseUp]);

  // Check email service status and saved accounts
  useEffect(() => {
    const checkStatus = async () => {
      setIsCheckingStatus(true);
      try {
        const response = await fetch(`${API_URL}/api/emails/status`, {
          headers: { 'Authorization': `Bearer ${token}` },
        });
        const data = await response.json();
        setServiceStatus(data);
        setAllSavedAccounts(data.saved_accounts || []);
      } catch (e) {
        console.error('Failed to check email status:', e);
        setServiceStatus({ outlook: { enabled: false }, gmail: { enabled: true }, saved_accounts: [] });
      } finally {
        setIsCheckingStatus(false);
      }
    };
    checkStatus();
  }, [token]);

  // Fetch emails
  const fetchEmails = useCallback(async () => {
    if (!provider || !connectedAccount) return;
    
    setIsLoading(true);
    setError(null);
    
    try {
      let response;
      
      if (provider === 'outlook') {
        const params = new URLSearchParams({
          user_email: connectedAccount.email,
          folder: selectedFolder,
          top: '50',
        });
        if (searchQuery) params.append('search', searchQuery);
        
        response = await fetch(`${API_URL}/api/emails/outlook?${params}`, {
          headers: { 'Authorization': `Bearer ${token}` },
        });
      } else if (provider === 'gmail') {
        const params = new URLSearchParams({
          folder: selectedFolder,
          top: '50',
          email: connectedAccount.email,
        });
        if (searchQuery) params.append('search', searchQuery);
        
        response = await fetch(`${API_URL}/api/emails/gmail?${params}`, {
          headers: { 'Authorization': `Bearer ${token}` },
        });
      }
      
      if (!response.ok) {
        const error = await response.json();
        throw new Error(error.detail || 'Failed to fetch emails');
      }
      
      const data = await response.json();
      setEmails(data.emails || []);
      setTotalCount(data.total_count || 0);
    } catch (e) {
      console.error('Failed to fetch emails:', e);
      setError(e.message);
      
      // If credentials error, go back to account selection
      if (e.message.includes('credentials') || e.message.includes('authentication')) {
        setCurrentView(VIEW.ACCOUNT_SELECT);
      }
    } finally {
      setIsLoading(false);
    }
  }, [token, connectedAccount, selectedFolder, searchQuery, provider]);

  // Fetch single email
  // Fetch conversation/thread messages
  const fetchConversation = useCallback(async (conversationId, subject) => {
    if (!provider || !connectedAccount || !conversationId) return;
    
    setIsLoadingConversation(true);
    
    try {
      let response;
      
      if (provider === 'outlook') {
        response = await fetch(
          `${API_URL}/api/emails/outlook/conversation/${encodeURIComponent(conversationId)}?user_email=${encodeURIComponent(connectedAccount.email)}`,
          { headers: { 'Authorization': `Bearer ${token}` } }
        );
      } else if (provider === 'gmail') {
        // Pass subject for Gmail to enable fallback search by subject
        const params = new URLSearchParams({
          email: connectedAccount.email,
        });
        if (subject) {
          params.append('subject', subject);
        }
        response = await fetch(
          `${API_URL}/api/emails/gmail/conversation/${encodeURIComponent(conversationId)}?${params}`,
          { headers: { 'Authorization': `Bearer ${token}` } }
        );
      }
      
      if (response.ok) {
        const data = await response.json();
        if (data.messages && data.messages.length > 1) {
          setConversationMessages(data.messages);
          // Expand only the last message by default
          setExpandedMessages(new Set([data.messages[data.messages.length - 1]?.id]));
        } else {
          setConversationMessages([]);
        }
      }
    } catch (e) {
      console.error('Failed to fetch conversation:', e);
      setConversationMessages([]);
    } finally {
      setIsLoadingConversation(false);
    }
  }, [token, connectedAccount, provider]);

  // Fetch chat history when email is selected
  const fetchChatHistory = useCallback(async (emailId) => {
    if (!emailId || !token) return;
    
    try {
      const response = await fetch(`${API_URL}/api/emails/chat/${emailId}`, {
        headers: { 'Authorization': `Bearer ${token}` },
      });
      
      if (response.ok) {
        const data = await response.json();
        setChatMessages(data.messages || []);
      }
    } catch (e) {
      console.error('Failed to fetch chat history:', e);
    }
  }, [token]);

  const fetchEmail = useCallback(async (emailId) => {
    if (!provider || !connectedAccount) return;
    
    setIsLoadingEmail(true);
    setChatMessages([]); // Clear chat when switching emails
    setConversationMessages([]);
    
    try {
      let response;
      
      if (provider === 'outlook') {
        response = await fetch(
          `${API_URL}/api/emails/outlook/${emailId}?user_email=${encodeURIComponent(connectedAccount.email)}`,
          { headers: { 'Authorization': `Bearer ${token}` } }
        );
      } else if (provider === 'gmail') {
        response = await fetch(
          `${API_URL}/api/emails/gmail/${emailId}?folder=${selectedFolder}&email=${encodeURIComponent(connectedAccount.email)}`,
          { headers: { 'Authorization': `Bearer ${token}` } }
        );
      }
      
      if (!response.ok) {
        throw new Error('Failed to fetch email');
      }
      
      const email = await response.json();
      setSelectedEmail(email);
      
      // Fetch chat history for this email
      fetchChatHistory(email.id);
      
      // If email has conversation_id, try to fetch the full conversation
      // Pass the subject for fallback search in Gmail
      if (email.conversation_id) {
        fetchConversation(email.conversation_id, email.subject);
      }
    } catch (e) {
      console.error('Failed to fetch email:', e);
      setError(e.message);
    } finally {
      setIsLoadingEmail(false);
    }
  }, [token, connectedAccount, selectedFolder, provider, fetchConversation, fetchChatHistory]);
  
  // Toggle message expansion in thread view
  const toggleMessageExpand = (messageId) => {
    setExpandedMessages(prev => {
      const next = new Set(prev);
      if (next.has(messageId)) {
        next.delete(messageId);
      } else {
        next.add(messageId);
      }
      return next;
    });
  };
  
  // Expand all messages in thread
  const expandAllMessages = () => {
    setExpandedMessages(new Set(conversationMessages.map(m => m.id)));
  };
  
  // Collapse all messages in thread
  const collapseAllMessages = () => {
    // Keep only the last message expanded
    const lastId = conversationMessages[conversationMessages.length - 1]?.id;
    setExpandedMessages(new Set(lastId ? [lastId] : []));
  };

  // Load emails when folder changes
  useEffect(() => {
    if (currentView === VIEW.EMAIL_LIST && provider && connectedAccount) {
      fetchEmails();
    }
  }, [selectedFolder, currentView, fetchEmails, provider, connectedAccount]);

  // Handle provider selection
  const handleProviderSelect = (selectedProvider) => {
    setProvider(selectedProvider);
    setUserEmail('');
    setAppPassword('');
    setError(null);
    setCurrentView(VIEW.ACCOUNT_SELECT);
  };

  // Handle account selection from saved accounts
  const handleAccountSelect = (account) => {
    setUserEmail(account.email);
    setAppPassword(''); // Password will be fetched from server
  };

  // Handle connect button click
  const handleConnect = async (e) => {
    e.preventDefault();
    
    if (!userEmail.trim()) return;
    if (provider === 'gmail' && !appPassword.trim()) {
      // Check if we have saved credentials
      const savedAccount = providerAccounts.find(a => a.email === userEmail);
      if (!savedAccount) {
        setError('Please enter your App Password');
        return;
      }
    }
    
    setError(null);
    setIsConnecting(true);
    
    try {
      // If new password provided and save is checked, save credentials
      if (appPassword.trim() && saveCredentials && provider === 'gmail') {
        const response = await fetch(`${API_URL}/api/emails/credentials`, {
          method: 'POST',
          headers: {
            'Authorization': `Bearer ${token}`,
            'Content-Type': 'application/json',
          },
          body: JSON.stringify({
            provider: provider,
            email: userEmail,
            password: appPassword,
          }),
        });
        
        if (!response.ok) {
          const error = await response.json();
          throw new Error(error.detail || 'Failed to save credentials');
        }
        
        const savedCred = await response.json();
        
        // Update saved accounts list
        setAllSavedAccounts(prev => {
          const filtered = prev.filter(a => !(a.provider === provider && a.email === userEmail));
          return [...filtered, {
            id: savedCred.id,
            provider: savedCred.provider,
            email: savedCred.email,
          }];
        });
      }
      
      // Set connected account and go to email list
      setConnectedAccount({ email: userEmail, provider });
      setCurrentView(VIEW.EMAIL_LIST);
      
    } catch (e) {
      console.error('Failed to connect:', e);
      setError(e.message);
    } finally {
      setIsConnecting(false);
    }
  };

  // Delete saved account
  const handleDeleteAccount = async (account, e) => {
    e.stopPropagation();
    
    try {
      await fetch(`${API_URL}/api/emails/credentials/${account.id}`, {
        method: 'DELETE',
        headers: { 'Authorization': `Bearer ${token}` },
      });
      setAllSavedAccounts(prev => prev.filter(a => a.id !== account.id));
      
      // Clear form if deleted account was selected
      if (userEmail === account.email) {
        setUserEmail('');
        setAppPassword('');
      }
    } catch (e) {
      console.error('Failed to delete account:', e);
    }
  };

  // Disconnect from current email
  const handleDisconnect = () => {
    setConnectedAccount(null);
    setEmails([]);
    setSelectedEmail(null);
    setCurrentView(VIEW.ACCOUNT_SELECT);
  };

  // Switch to different account
  const handleSwitchAccount = () => {
    setConnectedAccount(null);
    setEmails([]);
    setSelectedEmail(null);
    setUserEmail('');
    setAppPassword('');
    setCurrentView(VIEW.PROVIDER_SELECT);
  };

  // Clear chat for current email
  const clearChat = async () => {
    if (!selectedEmail) return;
    
    try {
      await fetch(`${API_URL}/api/emails/chat/${selectedEmail.id}/clear`, {
        method: 'POST',
        headers: { 'Authorization': `Bearer ${token}` },
      });
      setChatMessages([]);
    } catch (e) {
      console.error('Failed to clear chat:', e);
    }
  };

  // Scroll chat to bottom
  useEffect(() => {
    if (chatContainerRef.current) {
      chatContainerRef.current.scrollTop = chatContainerRef.current.scrollHeight;
    }
  }, [chatMessages]);

  // AI Chat Submit
  const handleAiSubmit = async (e) => {
    e.preventDefault();
    if (!selectedEmail || !aiPrompt.trim() || !connectedAccount) return;
    
    const userMessage = aiPrompt.trim();
    setAiPrompt('');
    setIsAiProcessing(true);
    
    // Optimistically add user message
    setChatMessages(prev => [...prev, {
      role: 'user',
      content: userMessage,
      timestamp: new Date().toISOString(),
    }]);
    
    try {
      const emailBody = selectedEmail.body?.content || '';
      const plainText = emailBody.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
      
      const response = await fetch(`${API_URL}/api/emails/chat`, {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${token}`,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          provider: provider,
          email_account: connectedAccount.email,
          email_id: selectedEmail.id,
          email_subject: selectedEmail.subject,
          email_from: selectedEmail.from?.email || selectedEmail.from?.name,
          email_body: plainText.substring(0, 10000), // Limit body size
          message: userMessage,
        }),
      });
      
      if (!response.ok) {
        throw new Error('Failed to get AI response');
      }
      
      const data = await response.json();
      
      // Update with full messages from server
      if (data.messages) {
        setChatMessages(data.messages);
      } else {
        // Fallback: add assistant message
        setChatMessages(prev => [...prev, {
          role: 'assistant',
          content: data.response,
          timestamp: new Date().toISOString(),
        }]);
      }
    } catch (e) {
      console.error('AI error:', e);
      // Add error message
      setChatMessages(prev => [...prev, {
        role: 'assistant',
        content: 'Sorry, I encountered an error processing your request.',
        timestamp: new Date().toISOString(),
      }]);
    } finally {
      setIsAiProcessing(false);
    }
  };

  // Open compose modal for new email
  const handleNewEmail = () => {
    setComposeMode('new');
    setComposeTo('');
    setComposeCc('');
    setComposeSubject('');
    setComposeBody('');
    setSendError('');
    setShowCompose(true);
  };

  // Open compose modal for reply
  const handleReply = (email = selectedEmail) => {
    if (!email) return;
    setComposeMode('reply');
    setComposeTo(email.from?.email || '');
    setComposeCc('');
    setComposeSubject(`Re: ${email.subject.replace(/^Re:\s*/i, '')}`);
    setComposeBody(`\n\n\n------- Original Message -------\nFrom: ${email.from?.name || email.from?.email}\nDate: ${new Date(email.received_at).toLocaleString()}\nSubject: ${email.subject}\n\n${email.body?.content?.replace(/<[^>]+>/g, '') || ''}`);
    setSendError('');
    setShowCompose(true);
  };

  // Open compose modal for forward
  const handleForward = (email = selectedEmail) => {
    if (!email) return;
    setComposeMode('forward');
    setComposeTo('');
    setComposeCc('');
    setComposeSubject(`Fwd: ${email.subject.replace(/^Fwd:\s*/i, '')}`);
    setComposeBody(`\n\n\n------- Forwarded Message -------\nFrom: ${email.from?.name || email.from?.email}\nDate: ${new Date(email.received_at).toLocaleString()}\nSubject: ${email.subject}\nTo: ${email.to?.map(r => r.email).join(', ')}\n\n${email.body?.content?.replace(/<[^>]+>/g, '') || ''}`);
    setSendError('');
    setShowCompose(true);
  };

  // Send email
  const handleSendEmail = async () => {
    if (!composeTo.trim() || !composeSubject.trim()) {
      setSendError('To and Subject are required');
      return;
    }
    
    setIsSending(true);
    setSendError('');
    
    try {
      const toList = composeTo.split(',').map(e => e.trim()).filter(Boolean);
      const ccList = composeCc ? composeCc.split(',').map(e => e.trim()).filter(Boolean) : [];
      
      let response;
      if (provider === 'gmail') {
        response = await fetch(`${API_URL}/api/emails/gmail/send?email=${encodeURIComponent(connectedAccount.email)}`, {
          method: 'POST',
          headers: {
            'Authorization': `Bearer ${token}`,
            'Content-Type': 'application/json',
          },
          body: JSON.stringify({
            to: toList,
            subject: composeSubject,
            body: composeBody,
            cc: ccList.length > 0 ? ccList : null,
            is_html: false,
          }),
        });
      } else if (provider === 'outlook') {
        response = await fetch(`${API_URL}/api/emails/outlook/send?user_email=${encodeURIComponent(connectedAccount.email)}`, {
          method: 'POST',
          headers: {
            'Authorization': `Bearer ${token}`,
            'Content-Type': 'application/json',
          },
          body: JSON.stringify({
            to: toList,
            subject: composeSubject,
            body: composeBody,
            cc: ccList.length > 0 ? ccList : null,
            is_html: false,
          }),
        });
      }
      
      if (!response.ok) {
        const data = await response.json();
        throw new Error(data.detail || 'Failed to send email');
      }
      
      // Success - close modal and refresh
      setShowCompose(false);
      fetchEmails();
    } catch (e) {
      console.error('Send error:', e);
      setSendError(e.message || 'Failed to send email');
    } finally {
      setIsSending(false);
    }
  };

  // Quick AI actions
  const quickAiActions = [
    { label: 'Summarize', prompt: 'Please summarize this email concisely.' },
    { label: 'Action Items', prompt: 'What are the action items or tasks mentioned in this email?' },
    { label: 'Key Points', prompt: 'What are the key points in this email?' },
    { label: 'Tone', prompt: 'What is the tone and sentiment of this email?' },
  ];

  // Format date
  const formatDate = (dateStr) => {
    if (!dateStr) return '';
    const date = new Date(dateStr);
    const now = new Date();
    const isToday = date.toDateString() === now.toDateString();
    
    if (isToday) {
      return date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    }
    return date.toLocaleDateString([], { month: 'short', day: 'numeric' });
  };

  // Format file size
  const formatFileSize = (bytes) => {
    if (!bytes) return '0 B';
    const k = 1024;
    const sizes = ['B', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(1)) + ' ' + sizes[i];
  };

  // Get attachment icon based on content type
  const getAttachmentIcon = (contentType) => {
    if (!contentType) return <File size={16} className={styles.attachmentIcon} />;
    
    if (contentType.startsWith('image/')) {
      return <Image size={16} className={styles.attachmentIcon} />;
    } else if (contentType.includes('pdf')) {
      return <FileText size={16} className={styles.attachmentIcon} />;
    } else if (contentType.includes('zip') || contentType.includes('archive') || contentType.includes('compressed')) {
      return <FileArchive size={16} className={styles.attachmentIcon} />;
    }
    return <File size={16} className={styles.attachmentIcon} />;
  };

  // Download attachment
  const downloadAttachment = (attachment) => {
    if (!attachment.data) {
      console.error('Attachment data not available');
      return;
    }
    
    try {
      const byteCharacters = atob(attachment.data);
      const byteNumbers = new Array(byteCharacters.length);
      for (let i = 0; i < byteCharacters.length; i++) {
        byteNumbers[i] = byteCharacters.charCodeAt(i);
      }
      const byteArray = new Uint8Array(byteNumbers);
      const blob = new Blob([byteArray], { type: attachment.content_type });
      
      const url = window.URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = attachment.name;
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
      window.URL.revokeObjectURL(url);
    } catch (e) {
      console.error('Failed to download attachment:', e);
    }
  };

  // Loading state
  if (isCheckingStatus) {
    return (
      <div className={styles.emailPage}>
        <div className={styles.centeredContainer}>
          <div className={styles.loadingState}>
            <Loader2 size={32} className={styles.spinning} />
            <p>Checking email accounts...</p>
          </div>
        </div>
      </div>
    );
  }

  // ========== VIEW: Provider Selection ==========
  if (currentView === VIEW.PROVIDER_SELECT) {
    return (
      <div className={styles.emailPage}>
        <div className={styles.centeredContainer}>
          <div className={styles.connectScreen}>
            <div className={styles.connectHeader}>
              <Mail size={56} className={styles.connectIcon} />
              <h1>Connect Your Email</h1>
              <p>Choose your email provider to get started</p>
            </div>
            
            <div className={styles.providerGrid}>
              {/* Outlook Card */}
              <button 
                className={`${styles.providerCard} ${!serviceStatus?.outlook?.enabled ? styles.disabled : ''}`}
                onClick={() => serviceStatus?.outlook?.enabled && handleProviderSelect('outlook')}
                disabled={!serviceStatus?.outlook?.enabled}
              >
                <div className={styles.providerCardIcon} style={{ background: 'linear-gradient(135deg, #0078d4, #00bcf2)' }}>
                  <Mail size={36} />
                </div>
                <div className={styles.providerCardContent}>
                  <h3>Outlook / Office 365</h3>
                  <span className={styles.providerCardSubtitle}>Microsoft Graph API</span>
                  {serviceStatus?.outlook?.enabled ? (
                    <span className={styles.providerBadgeAvailable}>Available</span>
                  ) : (
                    <span className={styles.providerBadgeUnavailable}>Needs Configuration</span>
                  )}
                </div>
                <ChevronRight size={20} className={styles.providerCardArrow} />
              </button>
              
              {/* Gmail Card */}
              <button 
                className={styles.providerCard}
                onClick={() => handleProviderSelect('gmail')}
              >
                <div className={styles.providerCardIcon} style={{ background: 'linear-gradient(135deg, #ea4335, #fbbc05)' }}>
                  <Mail size={36} />
                </div>
                <div className={styles.providerCardContent}>
                  <h3>Gmail</h3>
                  <span className={styles.providerCardSubtitle}>IMAP (Simple & Fast)</span>
                  <span className={styles.providerBadgeAvailable}>Always Available</span>
                </div>
                <ChevronRight size={20} className={styles.providerCardArrow} />
              </button>
            </div>
            
            <button className={styles.backToChat} onClick={onBack}>
              <ChevronLeft size={18} />
              Back to Chat
            </button>
          </div>
        </div>
      </div>
    );
  }

  // ========== VIEW: Account Selection ==========
  if (currentView === VIEW.ACCOUNT_SELECT) {
    return (
      <div className={styles.emailPage}>
        <div className={styles.centeredContainer}>
          <div className={styles.accountSelectScreen}>
            {/* Header - Provider badge only */}
            <div className={styles.accountSelectHeader}>
              <div 
                className={styles.providerBadgeLarge} 
                style={{ 
                  background: provider === 'gmail' 
                    ? 'linear-gradient(135deg, #ea4335, #fbbc05)' 
                    : 'linear-gradient(135deg, #0078d4, #00bcf2)' 
                }}
              >
                <Mail size={24} />
                <span>{provider === 'gmail' ? 'Gmail' : 'Outlook'}</span>
              </div>
            </div>
            
            <div className={styles.accountSelectContent}>
              {/* Saved Accounts Section */}
              {providerAccounts.length > 0 && (
                <div className={styles.savedAccountsSection}>
                  <h3>
                    <User size={18} />
                    Saved Accounts
                  </h3>
                  <div className={styles.savedAccountsList}>
                    {providerAccounts.map(account => (
                      <div 
                        key={account.id}
                        className={`${styles.savedAccountItem} ${userEmail === account.email ? styles.selected : ''}`}
                        onClick={() => handleAccountSelect(account)}
                      >
                        <div className={styles.savedAccountAvatar}>
                          {account.email[0].toUpperCase()}
                        </div>
                        <div className={styles.savedAccountDetails}>
                          <span className={styles.savedAccountEmail}>{account.email}</span>
                          <span className={styles.savedAccountStatus}>
                            <Check size={12} />
                            Credentials saved
                          </span>
                        </div>
                        <button 
                          className={styles.deleteAccountBtn}
                          onClick={(e) => handleDeleteAccount(account, e)}
                          title="Remove account"
                        >
                          <Trash size={16} />
                        </button>
                      </div>
                    ))}
                  </div>
                </div>
              )}
              
              {/* Login Form Section */}
              <div className={styles.loginFormSection}>
                <h3>
                  {providerAccounts.length > 0 ? (
                    <>
                      <Plus size={18} />
                      Add New Account
                    </>
                  ) : (
                    <>
                      <Mail size={18} />
                      Connect Your Account
                    </>
                  )}
                </h3>
                
                {provider === 'gmail' && (
                  <div className={styles.setupHelp}>
                    <Shield size={16} />
                    <span>
                      You'll need an{' '}
                      <a href="https://myaccount.google.com/apppasswords" target="_blank" rel="noopener noreferrer">
                        App Password
                      </a>
                      {' '}(requires 2FA enabled)
                    </span>
                  </div>
                )}
                
                <form onSubmit={handleConnect} className={styles.loginForm}>
                  <div className={styles.formGroup}>
                    <label>Email Address</label>
                    <input
                      type="email"
                      value={userEmail}
                      onChange={(e) => setUserEmail(e.target.value)}
                      placeholder={provider === 'gmail' ? 'your.email@gmail.com' : 'your.email@outlook.com'}
                      required
                    />
                  </div>
                  
                  {provider === 'gmail' && (
                    <>
                      <div className={styles.formGroup}>
                        <label>
                          App Password
                          {providerAccounts.find(a => a.email === userEmail) && (
                            <span className={styles.optionalLabel}>(leave empty to use saved)</span>
                          )}
                        </label>
                        <input
                          type="password"
                          value={appPassword}
                          onChange={(e) => setAppPassword(e.target.value)}
                          placeholder="16-character app password"
                        />
                      </div>
                      
                      {appPassword && (
                        <label className={styles.checkboxLabel}>
                          <input
                            type="checkbox"
                            checked={saveCredentials}
                            onChange={(e) => setSaveCredentials(e.target.checked)}
                          />
                          <span>Remember this account (encrypted storage)</span>
                        </label>
                      )}
                    </>
                  )}
                  
                  {error && (
                    <div className={styles.formError}>
                      <AlertCircle size={16} />
                      {error}
                    </div>
                  )}
                  
                  <button 
                    type="submit" 
                    className={styles.connectBtn}
                    disabled={isConnecting || !userEmail.trim()}
                  >
                    {isConnecting ? (
                      <Loader2 size={18} className={styles.spinning} />
                    ) : (
                      <Mail size={18} />
                    )}
                    {isConnecting ? 'Connecting...' : 'Connect'}
                  </button>
                </form>
              </div>
            </div>
            
            <button 
              className={styles.backToSelection} 
              onClick={() => setCurrentView(VIEW.PROVIDER_SELECT)}
            >
              <ChevronLeft size={18} />
              Back to Selection
            </button>
          </div>
        </div>
      </div>
    );
  }

  // ========== VIEW: Email List ==========
  return (
    <div className={styles.emailPage} ref={emailPageRef}>
      {/* Email Sidebar */}
      <div className={styles.emailSidebar} style={{ width: sidebarWidth, minWidth: sidebarWidth }}>
        <div className={styles.sidebarHeader}>
          <button className={styles.backBtn} onClick={onBack}>
            <ChevronLeft size={16} />
          </button>
          <h3>
            <span className={styles.providerBadge} style={{ 
              background: provider === 'gmail' 
                ? 'linear-gradient(135deg, #ea4335, #fbbc05)' 
                : 'linear-gradient(135deg, #0078d4, #00bcf2)' 
            }}>
              {provider === 'gmail' ? 'Gmail' : 'Outlook'}
            </span>
          </h3>
          <button 
            className={styles.refreshBtn} 
            onClick={fetchEmails}
            disabled={isLoading}
          >
            <RefreshCw size={16} className={isLoading ? styles.spinning : ''} />
          </button>
        </div>
        
        {/* Compose Button */}
        <button 
          className={styles.composeBtn}
          onClick={handleNewEmail}
        >
          <Edit3 size={18} />
          Compose
        </button>
        
        {/* Search */}
        <div className={styles.searchBox}>
          <Search size={16} />
          <input
            type="text"
            placeholder="Search emails..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && fetchEmails()}
          />
        </div>
        
        {/* Folders */}
        <div className={styles.folders}>
          {folders.map(folder => (
            <button
              key={folder.id}
              className={`${styles.folderBtn} ${selectedFolder === folder.id ? styles.active : ''}`}
              onClick={() => {
                setSelectedFolder(folder.id);
                setSelectedEmail(null);
              }}
            >
              <folder.icon size={16} />
              {folder.name}
            </button>
          ))}
        </div>
        
        {/* User email with account switcher */}
        <div className={styles.userEmailBadge}>
          <User size={14} />
          <span>{connectedAccount?.email}</span>
          <button 
            className={styles.switchAccountBtn}
            onClick={handleSwitchAccount}
            title="Switch Account"
          >
            <RefreshCw size={14} />
          </button>
          <button 
            className={styles.disconnectBtn}
            onClick={handleDisconnect}
            title="Disconnect"
          >
            <LogOut size={14} />
          </button>
        </div>
        
        {/* Email List */}
        <div className={styles.emailList}>
          {isLoading ? (
            <div className={styles.loadingState}>
              <Loader2 size={24} className={styles.spinning} />
              <p>Loading emails...</p>
            </div>
          ) : error ? (
            <div className={styles.errorState}>
              <AlertCircle size={24} />
              <p>{error}</p>
              <button onClick={fetchEmails}>Retry</button>
            </div>
          ) : emails.length === 0 ? (
            <div className={styles.emptyState}>
              <Mail size={32} />
              <p>No emails found</p>
            </div>
          ) : (
            emails.map(email => (
              <div
                key={email.id}
                className={`${styles.emailItem} ${!email.is_read ? styles.unread : ''} ${selectedEmail?.id === email.id ? styles.selected : ''}`}
                onClick={() => fetchEmail(email.id)}
              >
                <div className={styles.emailSender}>
                  <User size={14} />
                  <span>{email.from?.name || email.from?.email || 'Unknown'}</span>
                  {email.has_attachments && <Paperclip size={12} />}
                </div>
                <div className={styles.emailSubject}>{email.subject}</div>
                <div className={styles.emailPreview}>{email.preview}</div>
                <div className={styles.emailMeta}>
                  <Clock size={12} />
                  <span>{formatDate(email.received_at)}</span>
                  {email.is_flagged && <Star size={12} className={styles.flagged} />}
                </div>
              </div>
            ))
          )}
        </div>
        
        {totalCount > 0 && (
          <div className={styles.emailCount}>
            Showing {emails.length} of {totalCount} emails
          </div>
        )}
      </div>
      
      {/* Vertical Resizer */}
      <div 
        className={styles.verticalResizer}
        onMouseDown={handleMouseDown}
      >
        <div className={styles.resizerHandle} />
      </div>
      
      {/* Email Content */}
      <div className={styles.emailContent}>
        {isLoadingEmail ? (
          <div className={styles.loadingState}>
            <Loader2 size={32} className={styles.spinning} />
            <p>Loading email...</p>
          </div>
        ) : selectedEmail ? (
          <>
            {/* Thread Header - Show when there are multiple messages */}
            {conversationMessages.length > 1 && (
              <div className={styles.threadHeader}>
                <div className={styles.threadInfo}>
                  <MessageCircle size={18} />
                  <span>{conversationMessages.length} messages in this conversation</span>
                </div>
                <div className={styles.threadActions}>
                  <button onClick={expandAllMessages} title="Expand all">
                    <Expand size={16} />
                  </button>
                  <button onClick={collapseAllMessages} title="Collapse all">
                    <Minimize2 size={16} />
                  </button>
                </div>
              </div>
            )}
            
            {/* Thread View - Multiple messages */}
            {conversationMessages.length > 1 ? (
              <div className={styles.threadView}>
                {conversationMessages.map((message, index) => {
                  const isExpanded = expandedMessages.has(message.id);
                  const isLatest = index === conversationMessages.length - 1;
                  
                  return (
                    <div 
                      key={message.id} 
                      className={`${styles.threadMessage} ${isExpanded ? styles.expanded : ''} ${isLatest ? styles.latest : ''}`}
                    >
                      {/* Message Header - Always visible */}
                      <div 
                        className={styles.threadMessageHeader}
                        onClick={() => toggleMessageExpand(message.id)}
                      >
                        <div className={styles.threadMessageSender}>
                          <div className={styles.senderAvatar}>
                            {(message.from?.name || message.from?.email || 'U')[0].toUpperCase()}
                          </div>
                          <div className={styles.senderInfo}>
                            <span className={styles.senderName}>
                              {message.from?.name || message.from?.email}
                            </span>
                            <span className={styles.messageDate}>
                              {new Date(message.received_at).toLocaleString()}
                            </span>
                          </div>
                        </div>
                        <div className={styles.threadMessageMeta}>
                          {message.has_attachments && <Paperclip size={14} />}
                          {isExpanded ? <ChevronUp size={18} /> : <ChevronDown size={18} />}
                        </div>
                      </div>
                      
                      {/* Message Preview - When collapsed */}
                      {!isExpanded && (
                        <div className={styles.threadMessagePreview}>
                          {message.preview || message.body?.content?.replace(/<[^>]+>/g, ' ').substring(0, 150)}...
                        </div>
                      )}
                      
                      {/* Message Body - When expanded */}
                      {isExpanded && (
                        <div className={styles.threadMessageBody}>
                          {/* Attachments */}
                          {message.attachments?.length > 0 && (
                            <div className={styles.attachments}>
                              <Paperclip size={14} />
                              <span>{message.attachments.length} attachment(s):</span>
                              <div className={styles.attachmentsList}>
                                {message.attachments.map((att, i) => (
                                  <button
                                    key={i}
                                    className={styles.attachment}
                                    onClick={(e) => {
                                      e.stopPropagation();
                                      downloadAttachment(att);
                                    }}
                                    title={`Download ${att.name}`}
                                  >
                                    {getAttachmentIcon(att.content_type)}
                                    <div className={styles.attachmentInfo}>
                                      <span className={styles.attachmentName}>{att.name}</span>
                                      <span className={styles.attachmentSize}>{formatFileSize(att.size)}</span>
                                    </div>
                                    <Download size={14} className={styles.downloadIcon} />
                                  </button>
                                ))}
                              </div>
                            </div>
                          )}
                          
                          {/* Email Content */}
                          {message.body?.content_type === 'html' ? (
                            <div 
                              className={styles.htmlContent}
                              dangerouslySetInnerHTML={{ __html: message.body?.content }}
                            />
                          ) : (
                            <pre className={styles.textContent}>
                              {message.body?.content}
                            </pre>
                          )}
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            ) : (
              /* Single Email View */
              <>
                <div className={styles.emailHeader}>
                  <div className={styles.emailHeaderTop}>
                    <h2>{selectedEmail.subject}</h2>
                    <div className={styles.emailActions}>
                      <button 
                        className={styles.actionBtn}
                        onClick={() => handleReply()}
                        title="Reply"
                      >
                        <Reply size={18} />
                        <span>Reply</span>
                      </button>
                      <button 
                        className={styles.actionBtn}
                        onClick={() => handleForward()}
                        title="Forward"
                      >
                        <Forward size={18} />
                        <span>Forward</span>
                      </button>
                    </div>
                  </div>
                  <div className={styles.emailInfo}>
                    <div className={styles.fromInfo}>
                      <strong>From:</strong> 
                      {selectedEmail.from?.name} &lt;{selectedEmail.from?.email}&gt;
                    </div>
                    <div className={styles.toInfo}>
                      <strong>To:</strong> 
                      {selectedEmail.to?.map(r => r.email || r.name).join(', ')}
                    </div>
                    <div className={styles.dateInfo}>
                      <Clock size={14} />
                      {new Date(selectedEmail.received_at).toLocaleString()}
                    </div>
                  </div>
                  
                  {selectedEmail.attachments?.length > 0 && (
                    <div className={styles.attachments}>
                      <Paperclip size={14} />
                      <span>{selectedEmail.attachments.length} attachment(s):</span>
                      <div className={styles.attachmentsList}>
                        {selectedEmail.attachments.map((att, i) => (
                          <button
                            key={i}
                            className={styles.attachment}
                            onClick={() => downloadAttachment(att)}
                            title={`Download ${att.name}`}
                          >
                            {getAttachmentIcon(att.content_type)}
                            <div className={styles.attachmentInfo}>
                              <span className={styles.attachmentName}>{att.name}</span>
                              <span className={styles.attachmentSize}>{formatFileSize(att.size)}</span>
                            </div>
                            <Download size={14} className={styles.downloadIcon} />
                          </button>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
                
                <div className={styles.emailBody}>
                  {selectedEmail.body?.content_type === 'html' ? (
                    <div 
                      className={styles.htmlContent}
                      dangerouslySetInnerHTML={{ __html: selectedEmail.body?.content }}
                    />
                  ) : (
                    <pre className={styles.textContent}>
                      {selectedEmail.body?.content}
                    </pre>
                  )}
                </div>
              </>
            )}
            
          </>
        ) : (
          <div className={styles.noEmailSelected}>
            <Mail size={48} />
            <h3>Select an email to read</h3>
            <p>Choose an email from the list to view its content</p>
          </div>
        )}
      </div>
      
      {/* AI Panel Resizer */}
      {selectedEmail && (
        <div 
          className={styles.verticalResizer}
          onMouseDown={handleAiMouseDown}
        >
          <div className={styles.resizerHandle} />
        </div>
      )}
      
      {/* AI Assistant Panel - Right Side */}
      {selectedEmail && (
        <div className={styles.aiPanel} style={{ width: aiPanelWidth, minWidth: aiPanelWidth }}>
          <div className={styles.aiPanelHeader}>
            <Sparkles size={18} />
            <span>AI Assistant</span>
            {chatMessages.length > 0 && (
              <button 
                className={styles.clearChatBtn}
                onClick={clearChat}
                title="Clear chat history"
              >
                <Trash size={14} />
              </button>
            )}
          </div>
          
          {/* Quick Actions - Only show when no messages */}
          {chatMessages.length === 0 && (
            <div className={styles.quickActions}>
              {quickAiActions.map(action => (
                <button
                  key={action.label}
                  className={styles.quickActionBtn}
                  onClick={() => {
                    setAiPrompt(action.prompt);
                    setTimeout(() => {
                      document.getElementById('ai-submit-btn')?.click();
                    }, 100);
                  }}
                  disabled={isAiProcessing}
                >
                  {action.label}
                </button>
              ))}
            </div>
          )}
          
          {/* Chat Messages */}
          <div className={styles.chatContainer} ref={chatContainerRef}>
            {chatMessages.length === 0 && !isAiProcessing ? (
              <div className={styles.aiPlaceholder}>
                <MessageSquare size={32} />
                <p>Ask me anything about this email</p>
                <span>Click a quick action or type your question below</span>
              </div>
            ) : (
              <>
                {chatMessages.map((msg, index) => (
                  <div 
                    key={index} 
                    className={`${styles.chatMessage} ${msg.role === 'user' ? styles.userMessage : styles.assistantMessage}`}
                  >
                    <div className={styles.chatMessageAvatar}>
                      {msg.role === 'user' ? <User size={16} /> : <Sparkles size={16} />}
                    </div>
                    <div className={styles.chatMessageContent}>
                      {msg.role === 'assistant' ? (
                        <ReactMarkdown
                          remarkPlugins={[remarkGfm]}
                          components={{
                            code({ node, inline, className, children, ...props }) {
                              const match = /language-(\w+)/.exec(className || '');
                              return !inline && match ? (
                                <SyntaxHighlighter
                                  style={oneDark}
                                  language={match[1]}
                                  PreTag="div"
                                  customStyle={{
                                    margin: '8px 0',
                                    borderRadius: '6px',
                                    fontSize: '0.8rem',
                                  }}
                                  {...props}
                                >
                                  {String(children).replace(/\n$/, '')}
                                </SyntaxHighlighter>
                              ) : (
                                <code className={styles.inlineCode} {...props}>
                                  {children}
                                </code>
                              );
                            },
                            table({ children }) {
                              return <table className={styles.markdownTable}>{children}</table>;
                            },
                            a({ href, children }) {
                              return <a href={href} target="_blank" rel="noopener noreferrer" className={styles.markdownLink}>{children}</a>;
                            },
                            img({ src, alt }) {
                              return <img src={src} alt={alt} className={styles.markdownImage} />;
                            },
                          }}
                        >
                          {msg.content}
                        </ReactMarkdown>
                      ) : (
                        <span>{msg.content}</span>
                      )}
                    </div>
                  </div>
                ))}
                
                {/* Loading indicator */}
                {isAiProcessing && (
                  <div className={`${styles.chatMessage} ${styles.assistantMessage}`}>
                    <div className={styles.chatMessageAvatar}>
                      <Sparkles size={16} />
                    </div>
                    <div className={styles.chatMessageContent}>
                      <div className={styles.typingIndicator}>
                        <span></span>
                        <span></span>
                        <span></span>
                      </div>
                    </div>
                  </div>
                )}
              </>
            )}
          </div>
          
          {/* AI Chat Input */}
          <form onSubmit={handleAiSubmit} className={styles.aiForm}>
            <input
              type="text"
              value={aiPrompt}
              onChange={(e) => setAiPrompt(e.target.value)}
              placeholder="Ask about this email..."
              disabled={isAiProcessing}
            />
            <button 
              id="ai-submit-btn"
              type="submit" 
              disabled={isAiProcessing || !aiPrompt.trim()}
            >
              {isAiProcessing ? (
                <Loader2 size={16} className={styles.spinning} />
              ) : (
                <Send size={16} />
              )}
            </button>
          </form>
        </div>
      )}
      
      {/* Compose Modal */}
      {showCompose && (
        <div className={styles.composeOverlay} onClick={() => setShowCompose(false)}>
          <div className={styles.composeModal} onClick={e => e.stopPropagation()}>
            <div className={styles.composeHeader}>
              <h3>
                {composeMode === 'new' && <><Edit3 size={18} /> New Email</>}
                {composeMode === 'reply' && <><Reply size={18} /> Reply</>}
                {composeMode === 'forward' && <><Forward size={18} /> Forward</>}
              </h3>
              <button 
                className={styles.composeClose}
                onClick={() => setShowCompose(false)}
              >
                <X size={20} />
              </button>
            </div>
            
            <div className={styles.composeBody}>
              <div className={styles.composeField}>
                <label>From:</label>
                <input 
                  type="text" 
                  value={connectedAccount?.email || ''} 
                  disabled 
                  className={styles.composeInput}
                />
              </div>
              
              <div className={styles.composeField}>
                <label>To:</label>
                <input 
                  type="text" 
                  value={composeTo}
                  onChange={(e) => setComposeTo(e.target.value)}
                  placeholder="recipient@example.com"
                  className={styles.composeInput}
                />
              </div>
              
              <div className={styles.composeField}>
                <label>Cc:</label>
                <input 
                  type="text" 
                  value={composeCc}
                  onChange={(e) => setComposeCc(e.target.value)}
                  placeholder="cc@example.com (optional)"
                  className={styles.composeInput}
                />
              </div>
              
              <div className={styles.composeField}>
                <label>Subject:</label>
                <input 
                  type="text" 
                  value={composeSubject}
                  onChange={(e) => setComposeSubject(e.target.value)}
                  placeholder="Email subject"
                  className={styles.composeInput}
                />
              </div>
              
              <div className={styles.composeField}>
                <textarea 
                  value={composeBody}
                  onChange={(e) => setComposeBody(e.target.value)}
                  placeholder="Write your message..."
                  className={styles.composeTextarea}
                  rows={12}
                />
              </div>
              
              {sendError && (
                <div className={styles.composeError}>
                  <AlertCircle size={14} />
                  {sendError}
                </div>
              )}
            </div>
            
            <div className={styles.composeFooter}>
              <button 
                className={styles.composeCancelBtn}
                onClick={() => setShowCompose(false)}
              >
                Cancel
              </button>
              <button 
                className={styles.composeSendBtn}
                onClick={handleSendEmail}
                disabled={isSending || !composeTo.trim() || !composeSubject.trim()}
              >
                {isSending ? (
                  <>
                    <Loader2 size={16} className={styles.spinning} />
                    Sending...
                  </>
                ) : (
                  <>
                    <Send size={16} />
                    Send
                  </>
                )}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
