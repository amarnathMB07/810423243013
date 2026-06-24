import React from 'react';
import {
  Card,
  CardContent,
  Typography,
  Chip,
  Box,
  Grid
} from '@mui/material';

const NotificationCard = ({ notification, onNotificationClick }) => {
  return (
    <Grid item xs={12} sm={6} md={4}>
      <Card
        onClick={() => onNotificationClick(notification.id)}
        sx={{
          cursor: 'pointer',
          transition: 'all 0.3s ease',
          opacity: notification.viewed ? 0.6 : 1,
          '&:hover': {
            boxShadow: 4,
            transform: 'translateY(-4px)'
          },
          backgroundColor: notification.viewed ? '#f5f5f5' : '#fff'
        }}
      >
        <CardContent>
          <Box display="flex" justifyContent="space-between" alignItems="flex-start" mb={2}>
            <Typography variant="h6" sx={{ flex: 1, mr: 1 }}>
              {notification.title}
            </Typography>
            {notification.priority && (
              <Chip
                label="Priority"
                color="error"
                size="small"
                sx={{ flexShrink: 0 }}
              />
            )}
          </Box>

          <Typography variant="body2" color="textSecondary" sx={{ mb: 2 }}>
            {notification.description.substring(0, 100)}...
          </Typography>

          <Box display="flex" gap={1}>
            <Chip
              label={notification.viewed ? 'Viewed' : 'New'}
              variant={notification.viewed ? 'outlined' : 'filled'}
              color={notification.viewed ? 'default' : 'success'}
              size="small"
            />
          </Box>
        </CardContent>
      </Card>
    </Grid>
  );
};

export default NotificationCard;
