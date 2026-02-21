import React, { useState, useEffect } from 'react';
import { Bell, UserPlus, MessageCircle, Check, X, Loader2, Clock, CheckCheck } from 'lucide-react';
import { API_URL } from '../../utils/constants';
import styles from './styles.module.css';

export function NotificationBell({ token, onNotificationClick }) {
  const [notifications, setNotifications] = useState([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [showModal, setShowModal] = useState(false);
  const [loading, setLoading] = useState(false);

  // Fetch notifications on mount
  useEffect(() => {
    fetchUnreadCount();
    // Poll for new notifications every 30 seconds
    const interval = setInterval(fetchUnreadCount, 30000);
    return () => clearInterval(interval);
  }, [token]);

  // Fetch unread count
  const fetchUnreadCount = async () => {
    try {
      const response = await fetch(`${API_URL}/api/social/notifications/unread`, {
        headers: {
          'Authorization': `Bearer ${token}`,
        },
      });

      if (response.ok) {
        const data = await response.json();
        setUnreadCount(data.unread_count || 0);
      }
    } catch (err) {
      console.error('Error fetching unread count:', err);
    }
  };

  // Fetch notifications
  const fetchNotifications = async () => {
    setLoading(true);
    try {
      const response = await fetch(`${API_URL}/api/social/notifications?limit=30`, {
        headers: {
          'Authorization': `Bearer ${token}`,
        },
      });

      if (response.ok) {
        const data = await response.json();
        setNotifications(data.notifications || []);
      }
    } catch (err) {
      console.error('Error fetching notifications:', err);
    } finally {
      setLoading(false);
    }
  };

  // Handle bell click
  const handleBellClick = () => {
    setShowModal(true);
    fetchNotifications();
  };

  // Mark notification as read
  const handleMarkRead = async (e, notificationId) => {
    e.stopPropagation();
    try {
      await fetch(`${API_URL}/api/social/notifications/${notificationId}/read`, {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${token}`,
        },
      });

      setNotifications(prev => prev.map(n => 
        n.id === notificationId ? { ...n, is_read: true } : n
      ));
      setUnreadCount(prev => Math.max(0, prev - 1));
    } catch (err) {
      console.error('Error marking notification as read:', err);
    }
  };

  // Mark all as read
  const handleMarkAllRead = async () => {
    try {
      await fetch(`${API_URL}/api/social/notifications/read-all`, {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${token}`,
        },
      });

      setNotifications(prev => prev.map(n => ({ ...n, is_read: true })));
      setUnreadCount(0);
    } catch (err) {
      console.error('Error marking all as read:', err);
    }
  };

  // Handle notification click
  const handleClick = (notification) => {
    if (!notification.is_read) {
      handleMarkRead({ stopPropagation: () => {} }, notification.id);
    }
    onNotificationClick && onNotificationClick(notification);
  };

  // Get notification icon and color
  const getNotificationStyle = (type) => {
    switch (type) {
      case 'connection_request':
        return { icon: <UserPlus size={18} />, color: 'connection' };
      case 'connection_accepted':
        return { icon: <CheckCheck size={18} />, color: 'accepted' };
      case 'new_message':
        return { icon: <MessageCircle size={18} />, color: 'message' };
      default:
        return { icon: <Bell size={18} />, color: 'default' };
    }
  };

  // Format time
  const formatTime = (dateString) => {
    const date = new Date(dateString);
    const now = new Date();
    const diff = now - date;
    
    if (diff < 60000) return 'Just now';
    if (diff < 3600000) return `${Math.floor(diff / 60000)} min ago`;
    if (diff < 86400000) return `${Math.floor(diff / 3600000)} hours ago`;
    if (diff < 604800000) return `${Math.floor(diff / 86400000)} days ago`;
    return date.toLocaleDateString();
  };

  // Group notifications by date
  const groupedNotifications = () => {
    const today = new Date().toDateString();
    const yesterday = new Date(Date.now() - 86400000).toDateString();
    
    const groups = {
      today: [],
      yesterday: [],
      older: []
    };
    
    notifications.forEach(n => {
      const date = new Date(n.created_at).toDateString();
      if (date === today) groups.today.push(n);
      else if (date === yesterday) groups.yesterday.push(n);
      else groups.older.push(n);
    });
    
    return groups;
  };

  const groups = groupedNotifications();

  return (
    <>
      {/* Bell Button - JARVIS themed */}
      <button 
        className={styles.notificationBellBtn}
        onClick={handleBellClick}
        title="Notifications"
      >
        <Bell size={18} />
        {unreadCount > 0 && (
          <span className={styles.notificationBadge}>
            {unreadCount > 99 ? '99+' : unreadCount}
          </span>
        )}
      </button>

      {/* Notification Modal */}
      {showModal && (
        <div className={styles.notificationModalOverlay} onClick={() => setShowModal(false)}>
          <div className={styles.notificationModal} onClick={(e) => e.stopPropagation()}>
            {/* Modal Header */}
            <div className={styles.notificationModalHeader}>
              <div className={styles.notificationModalTitle}>
                <Bell size={20} />
                <h2>Notifications</h2>
                {unreadCount > 0 && (
                  <span className={styles.notificationModalBadge}>{unreadCount} new</span>
                )}
              </div>
              <div className={styles.notificationModalActions}>
                {unreadCount > 0 && (
                  <button 
                    className={styles.markAllReadBtn}
                    onClick={handleMarkAllRead}
                  >
                    <Check size={14} />
                    Mark all read
                  </button>
                )}
                <button 
                  className={styles.closeModalBtn}
                  onClick={() => setShowModal(false)}
                >
                  <X size={20} />
                </button>
              </div>
            </div>

            {/* Modal Content */}
            <div className={styles.notificationModalContent}>
              {loading ? (
                <div className={styles.notificationLoading}>
                  <Loader2 size={32} className={styles.spinner} />
                  <p>Loading notifications...</p>
                </div>
              ) : notifications.length === 0 ? (
                <div className={styles.notificationEmpty}>
                  <div className={styles.notificationEmptyIcon}>
                    <Bell size={48} />
                  </div>
                  <h3>No notifications yet</h3>
                  <p>When you receive notifications, they'll appear here</p>
                </div>
              ) : (
                <>
                  {/* Today */}
                  {groups.today.length > 0 && (
                    <div className={styles.notificationGroup}>
                      <h3 className={styles.notificationGroupTitle}>Today</h3>
                      {groups.today.map(notification => (
                        <NotificationItem
                          key={notification.id}
                          notification={notification}
                          onClick={handleClick}
                          onMarkRead={handleMarkRead}
                          getStyle={getNotificationStyle}
                          formatTime={formatTime}
                        />
                      ))}
                    </div>
                  )}

                  {/* Yesterday */}
                  {groups.yesterday.length > 0 && (
                    <div className={styles.notificationGroup}>
                      <h3 className={styles.notificationGroupTitle}>Yesterday</h3>
                      {groups.yesterday.map(notification => (
                        <NotificationItem
                          key={notification.id}
                          notification={notification}
                          onClick={handleClick}
                          onMarkRead={handleMarkRead}
                          getStyle={getNotificationStyle}
                          formatTime={formatTime}
                        />
                      ))}
                    </div>
                  )}

                  {/* Older */}
                  {groups.older.length > 0 && (
                    <div className={styles.notificationGroup}>
                      <h3 className={styles.notificationGroupTitle}>Earlier</h3>
                      {groups.older.map(notification => (
                        <NotificationItem
                          key={notification.id}
                          notification={notification}
                          onClick={handleClick}
                          onMarkRead={handleMarkRead}
                          getStyle={getNotificationStyle}
                          formatTime={formatTime}
                        />
                      ))}
                    </div>
                  )}
                </>
              )}
            </div>
          </div>
        </div>
      )}
    </>
  );
}

// Notification Item Component
function NotificationItem({ notification, onClick, onMarkRead, getStyle, formatTime }) {
  const { icon, color } = getStyle(notification.type);
  
  return (
    <div
      className={`${styles.notificationModalItem} ${!notification.is_read ? styles.notificationUnread : ''}`}
      onClick={() => onClick(notification)}
    >
      <div className={`${styles.notificationItemIcon} ${styles[`icon${color.charAt(0).toUpperCase() + color.slice(1)}`]}`}>
        {icon}
      </div>
      <div className={styles.notificationItemContent}>
        <span className={styles.notificationItemTitle}>
          {notification.title}
        </span>
        <span className={styles.notificationItemMessage}>
          {notification.message}
        </span>
        <span className={styles.notificationItemTime}>
          <Clock size={12} />
          {formatTime(notification.created_at)}
        </span>
      </div>
      {!notification.is_read && (
        <button 
          className={styles.notificationItemMarkRead}
          onClick={(e) => onMarkRead(e, notification.id)}
          title="Mark as read"
        >
          <Check size={14} />
        </button>
      )}
    </div>
  );
}

export default NotificationBell;
