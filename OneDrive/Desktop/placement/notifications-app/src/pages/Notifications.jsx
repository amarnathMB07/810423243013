import React, { useState, useEffect } from 'react';
import {
  Container,
  CircularProgress,
  Typography,
  Box,
  Alert,
  Grid,
  Button,
  Paper
} from '@mui/material';
import { fetchNotifications, logout } from '../services/api';
import NotificationCard from '../components/NotificationCard';
import NotificationFilter from '../components/NotificationFilter';

const Notifications = () => {
  const [notifications, setNotifications] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [filteredNotifications, setFilteredNotifications] = useState([]);
  const [searchTerm, setSearchTerm] = useState('');
  const [limit, setLimit] = useState(0);
  const [showPriorityOnly, setShowPriorityOnly] = useState(false);
  const [isLoggedOut, setIsLoggedOut] = useState(false);

  const loadNotifications = async () => {
    try {
      setLoading(true);
      setError(null);
      console.log('Loading notifications...');
      const data = await fetchNotifications();
      console.log('Notifications loaded:', data);
      setNotifications(data);
      setFilteredNotifications(data);
      setIsLoggedOut(false);
    } catch (err) {
      console.error('Failed to load notifications:', err);
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  // Fetch notifications on component mount
  useEffect(() => {
    loadNotifications();
  }, []);

  // Apply filters whenever dependencies change
  useEffect(() => {
    let filtered = [...notifications];

    // Filter by priority
    if (showPriorityOnly) {
      filtered = filtered.filter(n => n.priority);
    }

    // Filter by search term
    if (searchTerm) {
      filtered = filtered.filter(n =>
        n.title.toLowerCase().includes(searchTerm.toLowerCase())
      );
    }

    // Limit results
    if (limit > 0) {
      filtered = filtered.slice(0, limit);
    }

    setFilteredNotifications(filtered);
  }, [searchTerm, limit, showPriorityOnly, notifications]);

  const handleNotificationClick = (id) => {
    setNotifications(notifications.map(n =>
      n.id === id ? { ...n, viewed: true } : n
    ));
  };

  const handleFilterChange = (term) => {
    setSearchTerm(term);
  };

  const handleLimitChange = (newLimit) => {
    setLimit(newLimit);
  };

  const handleShowPriorityOnly = () => {
    setShowPriorityOnly(!showPriorityOnly);
  };

  const handleLogout = () => {
    logout();
    setNotifications([]);
    setFilteredNotifications([]);
    setSearchTerm('');
    setLimit(0);
    setShowPriorityOnly(false);
    setError(null);
    setLoading(false);
    setIsLoggedOut(true);
  };

  const handleLoginAgain = () => {
    setIsLoggedOut(false);
    setError(null);
    setNotifications([]);
    setFilteredNotifications([]);
    loadNotifications();
  };

  return (
    <Container maxWidth="lg" sx={{ py: 4 }}>
      <Box display="flex" justifyContent="space-between" alignItems="center" mb={4}>
        <Typography variant="h3" component="h1" sx={{ fontWeight: 'bold' }}>
          📬 Notifications
        </Typography>
        {!isLoggedOut && (
          <Button
            variant="outlined"
            color="error"
            onClick={handleLogout}
            size="small"
          >
            Logout
          </Button>
        )}
      </Box>

      {error && (
        <Alert severity="error" sx={{ mb: 3 }}>
          {error}
        </Alert>
      )}

      {isLoggedOut ? (
        <Box display="flex" justifyContent="center" alignItems="center" minHeight="400px">
          <Paper
            elevation={3}
            sx={{
              p: 4,
              maxWidth: 420,
              width: '100%',
              textAlign: 'center',
              borderRadius: 3
            }}
          >
            <Typography variant="h5" sx={{ fontWeight: 700, mb: 1 }}>
              You have been logged out
            </Typography>
            <Typography color="textSecondary" sx={{ mb: 3 }}>
              Your saved token was cleared. Click below to register again and load notifications.
            </Typography>
            <Button variant="contained" onClick={handleLoginAgain}>
              Log in again
            </Button>
          </Paper>
        </Box>
      ) : loading ? (
        <Box display="flex" justifyContent="center" alignItems="center" minHeight="400px">
          <Box textAlign="center">
            <CircularProgress sx={{ mb: 2 }} />
            <Typography color="textSecondary">
              Authenticating and loading notifications...
            </Typography>
          </Box>
        </Box>
      ) : (
        <>
          <NotificationFilter
            onFilterChange={handleFilterChange}
            onLimitChange={handleLimitChange}
            onShowPriorityOnly={handleShowPriorityOnly}
            showPriorityOnly={showPriorityOnly}
            limit={limit}
          />

          {filteredNotifications.length === 0 ? (
            <Box display="flex" justifyContent="center" alignItems="center" minHeight="300px">
              <Typography variant="h6" color="textSecondary">
                No notifications found
              </Typography>
            </Box>
          ) : (
            <>
              <Typography variant="body2" color="textSecondary" sx={{ mb: 2 }}>
                Showing {filteredNotifications.length} of {notifications.length} notifications
              </Typography>
              <Grid container spacing={3}>
                {filteredNotifications.map(notification => (
                  <NotificationCard
                    key={notification.id}
                    notification={notification}
                    onNotificationClick={handleNotificationClick}
                  />
                ))}
              </Grid>
            </>
          )}
        </>
      )}
    </Container>
  );
};

export default Notifications;
