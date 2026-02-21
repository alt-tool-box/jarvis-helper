import { useState, useCallback } from 'react';
import { useAuth } from '../contexts/AuthContext';

const API_URL = 'http://localhost:8000';

export function useChats() {
  const { token } = useAuth();
  const [chats, setChats] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const fetchChats = useCallback(async () => {
    if (!token) return;
    
    setLoading(true);
    setError(null);

    try {
      const response = await fetch(`${API_URL}/chats`, {
        headers: {
          'Authorization': `Bearer ${token}`,
        },
      });

      if (!response.ok) {
        throw new Error('Failed to fetch chats');
      }

      const data = await response.json();
      setChats(data);
      return data;
    } catch (err) {
      setError(err.message);
      return [];
    } finally {
      setLoading(false);
    }
  }, [token]);

  const createChat = useCallback(async (title = 'New Chat') => {
    if (!token) return null;

    try {
      const response = await fetch(`${API_URL}/chats`, {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${token}`,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ title }),
      });

      if (!response.ok) {
        throw new Error('Failed to create chat');
      }

      const newChat = await response.json();
      setChats(prev => [newChat, ...prev]);
      return newChat;
    } catch (err) {
      setError(err.message);
      return null;
    }
  }, [token]);

  const getChat = useCallback(async (chatId) => {
    if (!token) return null;

    try {
      const response = await fetch(`${API_URL}/chats/${chatId}`, {
        headers: {
          'Authorization': `Bearer ${token}`,
        },
      });

      if (!response.ok) {
        throw new Error('Failed to fetch chat');
      }

      return await response.json();
    } catch (err) {
      setError(err.message);
      return null;
    }
  }, [token]);

  const updateChatTitle = useCallback(async (chatId, title) => {
    if (!token) return false;

    try {
      const response = await fetch(`${API_URL}/chats/${chatId}/title?title=${encodeURIComponent(title)}`, {
        method: 'PUT',
        headers: {
          'Authorization': `Bearer ${token}`,
        },
      });

      if (!response.ok) {
        throw new Error('Failed to update chat title');
      }

      setChats(prev => prev.map(chat => 
        chat.id === chatId ? { ...chat, title } : chat
      ));
      return true;
    } catch (err) {
      setError(err.message);
      return false;
    }
  }, [token]);

  const deleteChat = useCallback(async (chatId) => {
    if (!token) return false;

    try {
      const response = await fetch(`${API_URL}/chats/${chatId}`, {
        method: 'DELETE',
        headers: {
          'Authorization': `Bearer ${token}`,
        },
      });

      if (!response.ok) {
        throw new Error('Failed to delete chat');
      }

      setChats(prev => prev.filter(chat => chat.id !== chatId));
      return true;
    } catch (err) {
      setError(err.message);
      return false;
    }
  }, [token]);

  const clearChatMessages = useCallback(async (chatId) => {
    if (!token) return false;

    try {
      const response = await fetch(`${API_URL}/chats/${chatId}/messages`, {
        method: 'DELETE',
        headers: {
          'Authorization': `Bearer ${token}`,
        },
      });

      if (!response.ok) {
        throw new Error('Failed to clear chat messages');
      }

      return true;
    } catch (err) {
      setError(err.message);
      return false;
    }
  }, [token]);

  return {
    chats,
    setChats,
    loading,
    error,
    fetchChats,
    createChat,
    getChat,
    updateChatTitle,
    deleteChat,
    clearChatMessages,
  };
}
