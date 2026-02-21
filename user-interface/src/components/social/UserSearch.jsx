import React, { useState, useEffect, useCallback, useRef } from 'react';
import { Search, UserPlus, UserCheck, Clock, X, Loader2 } from 'lucide-react';
import { API_URL } from '../../utils/constants';
import styles from './styles.module.css';

export function UserSearch({ token, onClose, onConnect }) {
  const [query, setQuery] = useState('');
  const [results, setResults] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [sendingTo, setSendingTo] = useState(null);
  const inputRef = useRef(null);
  const debounceRef = useRef(null);

  // Focus input on mount
  useEffect(() => {
    inputRef.current?.focus();
  }, []);

  // Debounced search
  const searchUsers = useCallback(async (searchQuery) => {
    if (searchQuery.length < 2) {
      setResults([]);
      return;
    }

    setLoading(true);
    setError('');

    try {
      const response = await fetch(
        `${API_URL}/api/social/users/search?q=${encodeURIComponent(searchQuery)}&limit=20`,
        {
          headers: {
            'Authorization': `Bearer ${token}`,
          },
        }
      );

      if (!response.ok) {
        throw new Error('Search failed');
      }

      const data = await response.json();
      setResults(data.users || []);
    } catch (err) {
      setError('Failed to search users');
      setResults([]);
    } finally {
      setLoading(false);
    }
  }, [token]);

  // Handle input change with debounce
  const handleInputChange = (e) => {
    const value = e.target.value;
    setQuery(value);

    // Clear previous timeout
    if (debounceRef.current) {
      clearTimeout(debounceRef.current);
    }

    // Set new timeout
    debounceRef.current = setTimeout(() => {
      searchUsers(value);
    }, 300);
  };

  // Send connection request
  const handleConnect = async (userId) => {
    setSendingTo(userId);
    try {
      const response = await fetch(`${API_URL}/api/social/connections/request`, {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${token}`,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          target_user_id: userId,
        }),
      });

      if (!response.ok) {
        const data = await response.json();
        throw new Error(data.detail || 'Failed to send request');
      }

      // Update local state
      setResults(prev => prev.map(user => 
        user.id === userId 
          ? { ...user, connection_status: 'pending_sent' }
          : user
      ));

      onConnect && onConnect(userId);
    } catch (err) {
      setError(err.message);
    } finally {
      setSendingTo(null);
    }
  };

  // Get status button based on connection status
  const getStatusButton = (user) => {
    const status = user.connection_status;

    if (sendingTo === user.id) {
      return (
        <button className={`${styles.statusBtn} ${styles.statusBtnLoading}`} disabled>
          <Loader2 size={16} className={styles.spinner} />
        </button>
      );
    }

    switch (status) {
      case 'connected':
        return (
          <button className={`${styles.statusBtn} ${styles.statusBtnConnected}`} disabled>
            <UserCheck size={16} />
            Connected
          </button>
        );
      case 'pending_sent':
        return (
          <button className={`${styles.statusBtn} ${styles.statusBtnPending}`} disabled>
            <Clock size={16} />
            Pending
          </button>
        );
      case 'pending_received':
        return (
          <button className={`${styles.statusBtn} ${styles.statusBtnPending}`} disabled>
            <Clock size={16} />
            Respond
          </button>
        );
      default:
        return (
          <button 
            className={`${styles.statusBtn} ${styles.statusBtnConnect}`}
            onClick={() => handleConnect(user.id)}
          >
            <UserPlus size={16} />
            Connect
          </button>
        );
    }
  };

  return (
    <div className={styles.searchOverlay}>
      <div className={styles.searchModal}>
        <div className={styles.searchHeader}>
          <h2>Find People</h2>
          <button className={styles.closeBtn} onClick={onClose}>
            <X size={20} />
          </button>
        </div>

        <div className={styles.searchInputWrapper}>
          <Search size={20} className={styles.searchIcon} />
          <input
            ref={inputRef}
            type="text"
            placeholder="Search by username or email..."
            value={query}
            onChange={handleInputChange}
            className={styles.searchInput}
          />
          {loading && <Loader2 size={20} className={`${styles.searchIcon} ${styles.spinner}`} />}
        </div>

        {error && (
          <div className={styles.errorMessage}>
            {error}
          </div>
        )}

        <div className={styles.searchResults}>
          {results.length === 0 && query.length >= 2 && !loading ? (
            <div className={styles.noResults}>
              <p>No users found matching "{query}"</p>
            </div>
          ) : (
            results.map(user => (
              <div key={user.id} className={styles.userCard}>
                <div className={styles.userAvatar}>
                  {user.avatar_url ? (
                    <img src={user.avatar_url} alt={user.username} />
                  ) : (
                    <span>{user.username?.charAt(0).toUpperCase()}</span>
                  )}
                </div>
                <div className={styles.userInfo}>
                  <span className={styles.userName}>
                    {user.full_name || user.username}
                  </span>
                  <span className={styles.userUsername}>@{user.username}</span>
                </div>
                {getStatusButton(user)}
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
}

export default UserSearch;
