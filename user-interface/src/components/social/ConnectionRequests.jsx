import React, { useState, useEffect } from 'react';
import { Check, X, Loader2, User, Clock } from 'lucide-react';
import { API_URL } from '../../utils/constants';
import styles from './styles.module.css';

export function ConnectionRequests({ token, onAccept, onDecline, onClose }) {
  const [requests, setRequests] = useState([]);
  const [loading, setLoading] = useState(true);
  const [processingId, setProcessingId] = useState(null);
  const [error, setError] = useState('');

  // Fetch pending requests
  useEffect(() => {
    fetchRequests();
  }, [token]);

  const fetchRequests = async () => {
    try {
      const response = await fetch(`${API_URL}/api/social/connections/requests`, {
        headers: {
          'Authorization': `Bearer ${token}`,
        },
      });

      if (!response.ok) throw new Error('Failed to fetch requests');

      const data = await response.json();
      setRequests(data.requests || []);
    } catch (err) {
      setError('Failed to load connection requests');
    } finally {
      setLoading(false);
    }
  };

  const handleAccept = async (requestId) => {
    setProcessingId(requestId);
    try {
      // Find the request to get the user info
      const request = requests.find(r => r.id === requestId);
      
      const response = await fetch(
        `${API_URL}/api/social/connections/${requestId}/accept`,
        {
          method: 'POST',
          headers: {
            'Authorization': `Bearer ${token}`,
          },
        }
      );

      if (!response.ok) throw new Error('Failed to accept request');

      const data = await response.json();
      
      // Start a chat with the newly connected user
      const chatResponse = await fetch(
        `${API_URL}/api/social/chats/start/${request.from_user.id}`,
        {
          method: 'POST',
          headers: {
            'Authorization': `Bearer ${token}`,
          },
        }
      );
      
      let newChat = null;
      if (chatResponse.ok) {
        newChat = await chatResponse.json();
      }

      // Remove from list
      setRequests(prev => prev.filter(r => r.id !== requestId));
      
      // Pass the new chat info to parent
      onAccept && onAccept(requestId, newChat, request.from_user);
    } catch (err) {
      setError(err.message);
    } finally {
      setProcessingId(null);
    }
  };

  const handleDecline = async (requestId) => {
    setProcessingId(requestId);
    try {
      const response = await fetch(
        `${API_URL}/api/social/connections/${requestId}/decline`,
        {
          method: 'POST',
          headers: {
            'Authorization': `Bearer ${token}`,
          },
        }
      );

      if (!response.ok) throw new Error('Failed to decline request');

      // Remove from list
      setRequests(prev => prev.filter(r => r.id !== requestId));
      onDecline && onDecline(requestId);
    } catch (err) {
      setError(err.message);
    } finally {
      setProcessingId(null);
    }
  };

  const formatTime = (dateString) => {
    const date = new Date(dateString);
    const now = new Date();
    const diff = now - date;
    
    if (diff < 60000) return 'Just now';
    if (diff < 3600000) return `${Math.floor(diff / 60000)}m ago`;
    if (diff < 86400000) return `${Math.floor(diff / 3600000)}h ago`;
    return date.toLocaleDateString();
  };

  if (loading) {
    return (
      <div className={styles.requestsPanel}>
        <div className={styles.loadingState}>
          <Loader2 size={24} className={styles.spinner} />
          <p>Loading requests...</p>
        </div>
      </div>
    );
  }

  return (
    <div className={styles.requestsPanel}>
      <div className={styles.requestsHeader}>
        <h3>Connection Requests</h3>
        <span className={styles.requestCount}>{requests.length}</span>
        {onClose && (
          <button className={styles.closeBtn} onClick={onClose}>
            <X size={18} />
          </button>
        )}
      </div>

      {error && (
        <div className={styles.errorMessage}>
          {error}
        </div>
      )}

      <div className={styles.requestsList}>
        {requests.length === 0 ? (
          <div className={styles.emptyState}>
            <User size={40} />
            <p>No pending requests</p>
          </div>
        ) : (
          requests.map(request => (
            <div key={request.id} className={styles.requestCard}>
              <div className={styles.requestUser}>
                <div className={styles.userAvatar}>
                  {request.from_user.avatar_url ? (
                    <img src={request.from_user.avatar_url} alt={request.from_user.username} />
                  ) : (
                    <span>{request.from_user.username?.charAt(0).toUpperCase()}</span>
                  )}
                </div>
                <div className={styles.userInfo}>
                  <span className={styles.userName}>
                    {request.from_user.full_name || request.from_user.username}
                  </span>
                  <span className={styles.userUsername}>@{request.from_user.username}</span>
                </div>
              </div>

              {request.message && (
                <p className={styles.requestMessage}>"{request.message}"</p>
              )}

              <div className={styles.requestMeta}>
                <span className={styles.requestTime}>
                  <Clock size={12} />
                  {formatTime(request.created_at)}
                </span>
              </div>

              <div className={styles.requestActions}>
                {processingId === request.id ? (
                  <Loader2 size={20} className={styles.spinner} />
                ) : (
                  <>
                    <button
                      className={`${styles.actionBtn} ${styles.acceptBtn}`}
                      onClick={() => handleAccept(request.id)}
                    >
                      <Check size={16} />
                      Accept
                    </button>
                    <button
                      className={`${styles.actionBtn} ${styles.declineBtn}`}
                      onClick={() => handleDecline(request.id)}
                    >
                      <X size={16} />
                      Decline
                    </button>
                  </>
                )}
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
}

export default ConnectionRequests;
